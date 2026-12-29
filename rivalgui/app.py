"""Gradio application for rivalgui."""

from __future__ import annotations

import functools
from typing import Any

import gradio as gr

from . import canvas
from .adapter import DeviceInfo, RivalcfgClient, Setting


def _error_text(exc: Exception) -> str:
    return f"Error: {exc}"


def _apply_status(client: RivalcfgClient, setting: Setting, value: Any, slot: int | None = None) -> str:
    try:
        out = client.apply(setting.flag, value, slot=slot, kind=setting.kind)
    except Exception as exc:  # pragma: no cover - UI boundary
        return _error_text(exc)
    msg = f"Applied {setting.flag}"
    if slot is not None:
        msg += f" (slot {slot})"
    if out:
        msg += f"\n{out}"
    return msg


def _apply_editor(client: RivalcfgClient, setting: Setting, slot: int | None, value) -> str:
    try:
        data = canvas.editor_value_to_bytes(value)
        if data is None:
            return "No image to upload"
        out = client.apply_file(setting.flag, data, slot=slot)
    except Exception as exc:  # pragma: no cover - UI boundary
        return _error_text(exc)
    msg = f"Uploaded {setting.flag} ({len(data)} bytes)"
    if slot is not None:
        msg += f" (slot {slot})"
    if out:
        msg += f"\n{out}"
    return msg


def _value_for(setting: Setting, values: dict[str, Any]) -> Any:
    field = setting.profile_field
    if field and field in values:
        value = values[field]
        if setting.kind == "canvas" and isinstance(value, str):
            try:
                return canvas.decode_base64_bitmap(value)
            except Exception:
                return canvas.blank_image()
        if setting.kind in ("choice",) and value is not None:
            return str(value)
        if setting.kind == "range" and value is not None:
            try:
                return int(value)
            except (TypeError, ValueError):
                pass
        return value
    if setting.kind == "canvas":
        return canvas.blank_image()
    if setting.kind == "bool":
        return False
    return setting.default


def _make_control(setting: Setting, value: Any):
    if setting.kind == "range":
        lo = setting.minimum if setting.minimum is not None else 0
        hi = setting.maximum if setting.maximum is not None else 100
        val = value if isinstance(value, (int, float)) else (setting.default if isinstance(setting.default, (int, float)) else lo)
        val = max(lo, min(hi, int(val)))
        return gr.Slider(minimum=lo, maximum=hi, value=val, step=1, label=setting.label, info=setting.help)
    if setting.kind == "choice":
        choices = setting.choices or []
        val = str(value) if value is not None else (str(setting.default) if setting.default is not None else None)
        if val not in choices and choices:
            val = str(setting.default) if str(setting.default) in choices else choices[0]
        if len(choices) <= 4:
            return gr.Radio(choices=choices, value=val, label=setting.label, info=setting.help)
        return gr.Dropdown(choices=choices, value=val, label=setting.label, info=setting.help)
    if setting.kind == "color":
        val = value if isinstance(value, str) and value else (setting.default or "#000000")
        return gr.ColorPicker(value=val, label=setting.label, info=setting.help)
    if setting.kind == "bool":
        return gr.Checkbox(value=bool(value), label=setting.label, info=setting.help)
    if setting.kind == "file":
        return gr.File(label=setting.label, file_types=[".bin"], type="filepath")
    if setting.kind == "canvas":
        img = value if hasattr(value, "convert") else canvas.blank_image()
        return gr.ImageEditor(
            value=img,
            type="pil",
            image_mode="L",
            canvas_size=(canvas.WIDTH, canvas.HEIGHT),
            fixed_canvas=True,
            transforms=[],
            layers=False,
            sources=[],
            brush=gr.Brush(colors=["#FFFFFF"], default_color="#FFFFFF", default_size=1, color_mode="fixed"),
            eraser=gr.Eraser(default_size=1),
            label=setting.label,
            height=160,
        )
    lines = 4 if setting.kind in ("buttons", "gradient") or len(str(value or setting.default or "")) > 60 else 1
    val = value if value is not None else setting.default
    text_val = "" if val is None else str(val)
    return gr.Textbox(value=text_val, label=setting.label, info=setting.help, lines=lines)


def build_app(client: RivalcfgClient | None = None):
    client = client or RivalcfgClient()
    try:
        info: DeviceInfo = client.sniff()
    except Exception as exc:
        with gr.Blocks(title="rivalgui") as demo:
            gr.Markdown(f"# rivalgui\n\n{rivalcfg_unavailable(exc)}")
        return demo

    profiles = client.profiles() if info.features.get("print_profile_json") else None
    profile_slots = profiles.get("slots", []) if profiles else []
    profile_slots = [s for s in profile_slots if "values" in s]
    cli_options = profiles.get("cli_options", {}) if profiles else {}
    binary_fields = set(profiles.get("binary_fields", [])) if profiles else set()
    flag_to_field = {flag: field for field, flag in cli_options.items()}
    for setting in info.settings:
        field = flag_to_field.get(setting.flag)
        if field:
            setting.profile_field = field
            if field in binary_fields:
                setting.kind = "canvas"

    global_settings = [s for s in info.settings if not s.profile_field]
    profile_settings = [s for s in info.settings if s.profile_field]
    firmware = client.firmware() if info.features.get("firmware") else None
    initial_slot = profile_slots[0] if profile_slots else None
    initial_values = initial_slot.get("values", {}) if initial_slot else {}

    with gr.Blocks(title="rivalgui") as demo:
        header = f"# rivalgui - {info.name}"
        if firmware:
            header += f"\n{firmware}"
        gr.Markdown(header)
        status = gr.Textbox(label="Last action", interactive=False, lines=3)
        profile_components: list[tuple[Setting, gr.components.Component]] = []
        profile_cache = {"data": profiles}
        slot_dropdown = None

        with gr.Tabs():
            with gr.Tab("Device"):
                if not global_settings:
                    gr.Markdown("No global settings found.")
                for setting in global_settings:
                    control = _make_control(setting, _value_for(setting, {}))
                    if setting.kind == "range":
                        control.release(
                            functools.partial(_apply_status, client, setting),
                            inputs=[control],
                            outputs=[status],
                        )
                    elif setting.kind in ("choice", "color", "bool"):
                        control.input(
                            functools.partial(_apply_status, client, setting),
                            inputs=[control],
                            outputs=[status],
                        )
                    elif setting.kind == "file":
                        control.upload(
                            functools.partial(_apply_status, client, setting),
                            inputs=[control],
                            outputs=[status],
                        )
                    elif setting.kind == "canvas":
                        control.input(
                            functools.partial(_apply_editor, client, setting, None),
                            inputs=[control],
                            outputs=[status],
                        )
                    else:
                        control.submit(
                            functools.partial(_apply_status, client, setting),
                            inputs=[control],
                            outputs=[status],
                        )
                        control.blur(
                            functools.partial(_apply_status, client, setting),
                            inputs=[control],
                            outputs=[status],
                        )
                if info.features.get("reset"):
                    reset_btn = gr.Button("Reset all settings to defaults", variant="stop")
                    reset_btn.click(
                        lambda: _reset_status(client),
                        inputs=[],
                        outputs=[status],
                    )

            if profile_slots:
                with gr.Tab("Profiles"):
                    choices = [(f"{s.get('slot')}: {s.get('name', '?')}", s.get("slot")) for s in profile_slots]
                    slot_dropdown = gr.Dropdown(
                        choices=choices,
                        value=initial_slot.get("slot"),
                        label="Onboard profile slot",
                    )
                    for setting in profile_settings:
                        control = _make_control(setting, _value_for(setting, initial_values))
                        profile_components.append((setting, control))
                    reload_btn = gr.Button("Reload selected slot from device")

        def on_slot_change(slot):
            fresh = client.profiles()
            if fresh:
                profile_cache["data"] = fresh
                entries = [s for s in fresh.get("slots", []) if s.get("slot") == slot and "values" in s]
                values = entries[0].get("values", {}) if entries else {}
                source = fresh
            else:
                values = {}
                source = profile_cache.get("data") or {}
            outputs = []
            for setting, _control in profile_components:
                outputs.append(_value_for(setting, values))
            if values:
                return (*outputs, f"Loaded slot {slot}")
            return (*outputs, f"Unable to read slot {slot}")

        if slot_dropdown is not None:
            slot_outputs = [c for _s, c in profile_components] + [status]
            slot_dropdown.input(on_slot_change, inputs=[slot_dropdown], outputs=slot_outputs)
            reload_btn.click(on_slot_change, inputs=[slot_dropdown], outputs=slot_outputs)

        for setting, control in profile_components:
            if setting.kind == "range":
                fn = functools.partial(_profile_slot_apply, client, setting)
                control.release(fn, inputs=[slot_dropdown, control], outputs=[status])
            elif setting.kind in ("choice", "color", "bool"):
                fn = functools.partial(_profile_slot_apply, client, setting)
                control.input(fn, inputs=[slot_dropdown, control], outputs=[status])
            elif setting.kind == "canvas":
                fn = functools.partial(_profile_slot_editor, client, setting)
                control.input(fn, inputs=[slot_dropdown, control], outputs=[status])
            else:
                fn = functools.partial(_profile_slot_apply, client, setting)
                control.submit(fn, inputs=[slot_dropdown, control], outputs=[status])
                control.blur(fn, inputs=[slot_dropdown, control], outputs=[status])
    return demo


def rivalcfg_unavailable(exc: Exception) -> str:
    return f"Unable to query rivalcfg: {exc}"


def _reset_status(client: RivalcfgClient) -> str:
    try:
        client.reset()
        return "Reset all settings to defaults"
    except Exception as exc:
        return _error_text(exc)


def _profile_slot_apply(client: RivalcfgClient, setting: Setting, slot: int | None, value: Any) -> str:
    return _apply_status(client, setting, value, slot=slot)


def _profile_slot_editor(client: RivalcfgClient, setting: Setting, slot: int | None, value: Any) -> str:
    return _apply_editor(client, setting, slot, value)
