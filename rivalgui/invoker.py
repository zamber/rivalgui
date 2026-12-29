"""Invocation layer for the external ``rivalcfg`` command.

The GUI never imports rivalcfg. Everything goes through a small invoker
abstraction so the same client can call rivalcfg either as a CLI executable
or as a Python module (``python -m rivalcfg``).
"""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
from dataclasses import dataclass
from typing import Mapping, Protocol, Sequence


class RivalcfgError(RuntimeError):
    """Raised when invoking rivalcfg fails."""


@dataclass(frozen=True)
class InvocationResult:
    returncode: int
    stdout: str
    stderr: str


class RivalcfgInvoker(Protocol):
    """Spawns rivalcfg with the given arguments and environment."""

    def invoke(
        self,
        args: Sequence[str],
        env: Mapping[str, str],
        timeout: float,
    ) -> InvocationResult: ...

    def describe(self) -> str: ...


@dataclass(frozen=True)
class SubprocessInvoker:
    """Invoke rivalcfg by running an argv prefix in a subprocess."""

    argv_prefix: tuple[str, ...]

    def invoke(
        self,
        args: Sequence[str],
        env: Mapping[str, str],
        timeout: float,
    ) -> InvocationResult:
        argv = [*self.argv_prefix, *args]
        try:
            proc = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                timeout=timeout,
                env=dict(env),
            )
        except FileNotFoundError as exc:
            raise RivalcfgError(
                f"rivalcfg command not found: {self.argv_prefix[0]!r} "
                f"(configure with --rivalcfg-command/--rivalcfg-module or "
                f"RIVALCFG_COMMAND/RIVALCFG_MODULE)"
            ) from exc
        except PermissionError as exc:
            raise RivalcfgError(
                f"rivalcfg command is not executable: {self.argv_prefix[0]!r}"
            ) from exc
        except subprocess.TimeoutExpired as exc:
            raise RivalcfgError(
                f"rivalcfg timed out after {timeout}s: {' '.join(args)}"
            ) from exc
        return InvocationResult(
            returncode=proc.returncode,
            stdout=proc.stdout,
            stderr=proc.stderr,
        )

    def describe(self) -> str:
        return shlex.join(self.argv_prefix)


def command_invoker(command: str | Sequence[str] = "rivalcfg") -> SubprocessInvoker:
    """Build an invoker from a CLI command string or argv sequence."""
    if isinstance(command, str):
        argv = tuple(shlex.split(command))
    else:
        argv = tuple(str(part) for part in command)
    if not argv:
        raise ValueError("rivalcfg command must not be empty")
    return SubprocessInvoker(argv)


def module_invoker(
    module: str = "rivalcfg", python: str | None = None
) -> SubprocessInvoker:
    """Build an invoker for ``python -m <module>``."""
    module = module.strip()
    if not module:
        raise ValueError("rivalcfg module must not be empty")
    return SubprocessInvoker((python or sys.executable, "-m", module))


def build_invoker(
    command: str | Sequence[str] | None = None,
    module: str | None = None,
) -> RivalcfgInvoker:
    """Select how rivalcfg is spawned.

    Precedence: explicit ``module``/``command`` arguments, then
    ``RIVALCFG_MODULE``, then ``RIVALCFG_COMMAND`` (or legacy
    ``RIVALCFG_BIN``), then the ``rivalcfg`` executable on ``PATH``.
    """
    if command is not None and module is not None:
        raise ValueError(
            "specify either a rivalcfg command or a rivalcfg module, not both"
        )
    if module is None and command is None:
        module = os.environ.get("RIVALCFG_MODULE") or None
    if module is not None:
        return module_invoker(module)
    if command is None:
        command = (
            os.environ.get("RIVALCFG_COMMAND")
            or os.environ.get("RIVALCFG_BIN")
            or None
        )
    if command is None:
        command = "rivalcfg"
    return command_invoker(command)
