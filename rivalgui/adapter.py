"""Adapter between rivalcfg's CLI and the Gradio UI."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from typing import Any


class RivalcfgError(RuntimeError):
    """Raised when the rivalcfg CLI fails."""


NAMED_COLORS = {
    "white": "#ffffff",
    "red": "#ff0000",
    "lime": "#00ff00",
    "blue": "#0000ff",
    "silver": "#c0c0c0",
    "maroon": "#800000",
    "green": "#008000",
    "navy": "#000080",
    "gray": "#808080",
    "yellow": "#ffff00",
    "aqua": "#00ffff",
    "fuchsia": "#ff00ff",
    "black": "#000000",
    "olive": "#808000",
    "teal": "#008080",
    "purple": "#800080",
}

SKIP_FLAGS = {
    "-h",
    "--help",
    "--reset",
    "--firmware-version",
    "--battery-level",
    "--print-profile",
    "--print-profile-json",
    "--profile-slot",
    "--no-save",
    "--update-udev",
    "--print-udev",
    "--print-debug",
    "--version",
    "--list",
}


@dataclass
class Setting:
    flag: str
    label: str
    help: str = ""
    kind: str = "text"  # range, choice, color, text, bool, file, canvas, buttons, gradient
    default: Any = None
    minimum: int | None = None
    maximum: int | None = None
    choices: list[str] | None = None
    length: int | None = None
    short_flags: list[str] = field(default_factory=list)
    profile_field: str | None = None


@dataclass
class DeviceInfo:
    name: str
    settings: list[Setting]
    features: dict[str, bool] = field(default_factory=dict)


def _norm_color(value: str) -> str | None:
    value = value.strip()
    if value.lower() in NAMED_COLORS:
        return NAMED_COLORS[value.lower()]
    if re.fullmatch(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?", value):
        return value.lower()
    if re.fullmatch(r"[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?", value):
        return "#" + value.lower()
    return None


def _trailing_default(help_text: str) -> str | None:
    m = re.search(r"default: ([^)]*)\)\s*$", help_text)
    return m.group(1).strip() if m else None


def _make_label(flag: str) -> str:
    name = flag.lstrip("-").replace("-", " ")
    return name[:1].upper() + name[1:]


def _parse_option_block(spec: str, help_text: str) -> Setting | None:
    tokens = spec.replace(",", " ").split()
    flags = [t for t in tokens if t.startswith("-")]
    non_flags = [t for t in tokens if not t.startswith("-")]
    metavar = non_flags[-1] if non_flags else None
    if not flags:
        return None
    long_flags = [f for f in flags if f.startswith("--")]
    flag = long_flags[0] if long_flags else flags[0]
    if flag in SKIP_FLAGS:
        return None
    short_flags = [f for f in flags if not f.startswith("--")]
    setting = Setting(
        flag=flag,
        label=_make_label(flag),
        help=help_text,
        default=None,
        short_flags=short_flags,
    )

    if "path of a" in help_text and "bytes binary file" in help_text:
        m = re.search(r"path of a (\d+) bytes binary file", help_text)
        setting.length = int(m.group(1)) if m else None
        setting.kind = "canvas" if flag == "--lcd-image" else "file"
        return setting

    if metavar is None:
        setting.kind = "bool"
        return setting

    if "up to " in help_text and "settings" in help_text and "default:" in help_text:
        m = re.search(r"default: '(.*?)'", help_text)
        setting.kind = "text"
        setting.default = m.group(1) if m else _trailing_default(help_text)
        return setting

    if "(values: " in help_text:
        idx = help_text.rfind("(values: ")
        body = help_text[idx + len("(values: ") :]
        if body.endswith(")"):
            body = body[:-1]
        vals, sep, default = body.rpartition(", default: ")
        if sep:
            setting.kind = "choice"
            setting.choices = [v.strip() for v in vals.split(",")]
            setting.default = default.strip()
            return setting

    m = re.search(r"\(from (-?\d+) to (-?\d+), default: (-?\d+)\)\s*$", help_text)
    if m:
        setting.kind = "range"
        setting.minimum = int(m.group(1))
        setting.maximum = int(m.group(2))
        setting.default = int(m.group(3))
        return setting

    if "e.g." in help_text and "#ff0000" in help_text:
        default = _trailing_default(help_text)
        color = _norm_color(default) if default else None
        if color:
            setting.kind = "color"
            setting.default = color
        else:
            setting.kind = "text"
            setting.default = default
        return setting

    if "default: buttons(" in help_text:
        m = re.search(r"\(default: (buttons\(.*\))\)\s*$", help_text)
        setting.kind = "buttons"
        setting.default = m.group(1) if m else _trailing_default(help_text)
        return setting

    if "default: rgbgradient" in help_text:
        setting.kind = "gradient"
        setting.default = _trailing_default(help_text)
        return setting

    default = _trailing_default(help_text)
    if default is not None and default.startswith("'") and default.endswith("'"):
        default = default[1:-1]
    setting.kind = "text"
    setting.default = default
    return setting


def parse_help(help_text: str) -> tuple[str | None, list[Setting], dict[str, bool]]:
    """Parse the output of ``rivalcfg --help``."""
    features = {
        "firmware": "--firmware-version" in help_text,
        "battery": "--battery-level" in help_text,
        "print_profile": "--print-profile" in help_text,
        "print_profile_json": "--print-profile-json" in help_text,
        "reset": "--reset" in help_text,
    }
    lines = help_text.splitlines()
    start = None
    name = None
    for i, line in enumerate(lines):
        m = re.match(r"^(.+?) Options:\s*$", line)
        if m:
            name = m.group(1).strip()
            start = i + 1
            break
    if start is None:
        return None, [], features

    settings: list[Setting] = []
    i = start
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            break
        if not line.startswith("  -"):
            i += 1
            continue
        rest = line.strip()
        m = re.search(r"\s{2,}", rest)
        if m:
            spec = rest[: m.start()].strip()
            help_parts = [rest[m.end() :].strip()]
        else:
            spec = rest
            help_parts = []
        i += 1
        while i < len(lines) and lines[i].startswith("   ") and lines[i].strip():
            help_parts.append(lines[i].strip())
            i += 1
        setting = _parse_option_block(spec, " ".join(p for p in help_parts if p))
        if setting is not None:
            settings.append(setting)
    return name, settings, features


class RivalcfgClient:
    def __init__(self, command: list[str] | None = None, env: dict[str, str] | None = None, timeout: int = 30):
        if command is None:
            command = [os.environ.get("RIVALCFG_BIN", "rivalcfg")]
        self.command = command
        self.env = dict(os.environ if env is None else env)
        self.timeout = timeout

    def _run(self, args: list[str], extra_env: dict[str, str] | None = None) -> str:
        env = self.env.copy()
        if extra_env:
            env.update(extra_env)
        try:
            proc = subprocess.run(
                self.command + args,
                capture_output=True,
                text=True,
                timeout=self.timeout,
                env=env,
            )
        except FileNotFoundError as exc:
            raise RivalcfgError(f"rivalcfg not found: {self.command[0]}") from exc
        except subprocess.TimeoutExpired as exc:
            raise RivalcfgError(f"rivalcfg timed out: {' '.join(args)}") from exc
        if proc.returncode != 0:
            msg = (proc.stderr or proc.stdout).strip() or f"exit status {proc.returncode}"
            raise RivalcfgError(msg)
        return proc.stdout.strip()

    def sniff(self) -> DeviceInfo:
        help_text = self._run(["--help"], {"COLUMNS": "240"})
        name, settings, features = parse_help(help_text)
        if not name:
            raise RivalcfgError("no supported rivalcfg device found")
        return DeviceInfo(name=name, settings=settings, features=features)

    def profiles(self, slot: int | None = None) -> dict[str, Any] | None:
        args = ["--print-profile-json"]
        if slot is not None:
            args = ["--profile-slot", str(slot)] + args
        try:
            out = self._run(args)
            return json.loads(out)
        except (RivalcfgError, json.JSONDecodeError):
            return None

    def firmware(self) -> str | None:
        try:
            return self._run(["--firmware-version"])
        except RivalcfgError:
            return None

    def reset(self) -> str:
        return self._run(["--reset"])

    def apply(self, flag: str, value: Any, slot: int | None = None, kind: str = "text") -> str:
        if kind == "bool":
            if not value:
                return ""
            args = [flag]
        else:
            if value is None:
                return ""
            if kind == "range":
                value = int(round(float(value)))
            args = [flag, str(value)]
        if slot is not None:
            args = ["--profile-slot", str(slot)] + args
        return self._run(args)

    def apply_file(self, flag: str, data: bytes, slot: int | None = None) -> str:
        fd, path = tempfile.mkstemp(prefix="rivalgui-", suffix=".bin")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
            return self.apply(flag, path, slot=slot, kind="file")
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass
