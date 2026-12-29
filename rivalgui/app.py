"""Gradio application for rivalgui."""

from __future__ import annotations

import functools
import os
from pathlib import Path
from typing import Any

import gradio as gr

from . import canvas
from .adapter import DeviceInfo, RivalcfgClient, Setting

DEVICE_TAB = "Device"
PROFILES_TAB = "Profiles"
ACTIVE_PROFILE_FLAG = "--active-profile"


def _error_text(exc: Exception) -> str:
    return f"Error: {exc}"


def _default_slot_path() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "rivalgui" / "default_profile"


def _load_default_slot(valid_slots: set[int], fallback: int) -> int:
    try:
        slot = int(_default_slot_path().read_text().strip())
    except (OSError, ValueError):
        return fallback
    return slot if slot in valid_slots else fallback


def _save_default_slot(slot: int) -> None:
    try:
        path = _default_slot_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(int(slot)))
    except OSError:
        pass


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


def _active_profile_status(client: RivalcfgClient, setting: Setting, slot: int, label: str) -> str:
    try:
        out = client.apply(setting.flag, int(slot), kind=setting.kind or "range")
    except Exception as exc:  # pragma: no cover - UI boundary
        return _error_text(exc)
    msg = f"{label}: slot {int(slot)}"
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

    active_profile_setting = next((s for s in info.settings if s.flag == ACTIVE_PROFILE_FLAG), None)
    if active_profile_setting is not None and not profile_slots:
        active_profile_setting = None
    global_settings = [s for s in info.settings if not s.profile_field and s is not active_profile_setting]
    profile_settings = [s for s in info.settings if s.profile_field]
    firmware = client.firmware() if info.features.get("firmware") else None

    slot_by_index = {int(s["slot"]): s for s in profile_slots}
    profile_choices = [
        (f"{int(s.get('slot'))}: {s.get('name', '?')}", int(s.get("slot")))
        for s in profile_slots
    ]
    fallback_slot = int(profile_slots[0]["slot"]) if profile_slots else 0
    default_slot = (
        _load_default_slot(set(slot_by_index), fallback_slot)
        if active_profile_setting is not None
        else fallback_slot
    )
    initial_slot = slot_by_index.get(default_slot) or (profile_slots[0] if profile_slots else None)
    initial_values = initial_slot.get("values", {}) if initial_slot else {}
    selected_slot = int(initial_slot.get("slot")) if initial_slot else fallback_slot
    app_state = {
        "default_slot": default_slot,
        "selected_slot": selected_slot,
        "last_status": "",
    }

    with gr.Blocks(title="rivalgui") as demo:
        header = f"# rivalgui - {info.name}"
        if firmware:
            header += f"\n{firmware}"
        gr.Markdown(header)
        status = gr.Textbox(label="Last action", interactive=False, lines=3)
        profile_components: list[tuple[Setting, gr.components.Component]] = []
        profile_cache = {"data": profiles}
        slot_dropdown = None
        default_dropdown = None

        with gr.Tabs() as tabs:
            with gr.Tab(DEVICE_TAB):
                if active_profile_setting is not None and profile_slots:
                    default_dropdown = gr.Dropdown(
                        choices=profile_choices,
                        value=default_slot,
                        label="Default active profile",
                        info="Applied on the Device tab and when the page is closed. On the Profiles tab, the selected edit slot is made active for testing.",
                    )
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
                with gr.Tab(PROFILES_TAB):
                    slot_dropdown = gr.Dropdown(
                        choices=profile_choices,
                        value=selected_slot,
                        label="Profile to edit (active on this tab)",
                        info="Selecting a slot loads it and makes it the active profile for testing. Returning to the Device tab or closing the page restores the selected default profile.",
                    )
                    for setting in profile_settings:
                        control = _make_control(setting, _value_for(setting, initial_values))
                        profile_components.append((setting, control))
                    reload_btn = gr.Button("Reload selected slot from device")

        def on_default_profile_change(slot):
            slot = int(slot)
            app_state["default_slot"] = slot
            _save_default_slot(slot)
            if active_profile_setting is not None:
                status_text = _active_profile_status(client, active_profile_setting, slot, "Default active profile")
            else:
                status_text = f"Default profile: slot {slot}"
            app_state["last_status"] = status_text
            return status_text

        def on_slot_change(slot):
            slot = int(slot)
            app_state["selected_slot"] = slot
            messages = []
            if active_profile_setting is not None:
                messages.append(
                    _active_profile_status(client, active_profile_setting, slot, "Active profile (testing)")
                )
            fresh = client.profiles()
            if fresh:
                profile_cache["data"] = fresh
                entries = [
                    s for s in fresh.get("slots", [])
                    if int(s.get("slot")) == slot and "values" in s
                ]
                values = entries[0].get("values", {}) if entries else {}
            else:
                values = {}
            outputs = [_value_for(setting, values) for setting, _control in profile_components]
            if values:
                messages.append(f"Loaded slot {slot}")
            else:
                messages.append(f"Unable to read slot {slot}")
            status_text = "\n".join(m for m in messages if m)
            app_state["last_status"] = status_text
            return (*outputs, status_text)

        def on_tab_select(evt: gr.SelectData):
            if getattr(evt, "selected", True) is False:
                return app_state.get("last_status", "")
            tab = str(getattr(evt, "value", ""))
            if active_profile_setting is None:
                return app_state.get("last_status", "")
            if tab == PROFILES_TAB:
                status_text = _active_profile_status(
                    client, active_profile_setting, int(app_state["selected_slot"]), "Active profile (testing)"
                )
            elif tab == DEVICE_TAB:
                status_text = _active_profile_status(
                    client, active_profile_setting, int(app_state["default_slot"]), "Default active profile"
                )
            else:
                return app_state.get("last_status", "")
            app_state["last_status"] = status_text
            return status_text

        def on_load():
            if active_profile_setting is None:
                return app_state.get("last_status", "")
            status_text = _active_profile_status(
                client, active_profile_setting, int(app_state["default_slot"]), "Default active profile"
            )
            app_state["last_status"] = status_text
            return status_text

        def on_unload():
            if active_profile_setting is None:
                return
            try:
                client.apply(active_profile_setting.flag, int(app_state["default_slot"]), kind=active_profile_setting.kind or "range")
            except Exception:
                pass

        if default_dropdown is not None:
            default_dropdown.input(
                on_default_profile_change,
                inputs=[default_dropdown],
                outputs=[status],
            )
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
        if active_profile_setting is not None:
            tabs.select(on_tab_select, inputs=None, outputs=[status])
            demo.load(on_load, inputs=None, outputs=[status])
            demo.unload(on_unload)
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
    return _apply_status(client, setting, value, slot=int(slot) if slot is not None else None)


def _profile_slot_editor(client: RivalcfgClient, setting: Setting, slot: int | None, value: Any) -> str:
    return _apply_editor(client, setting, int(slot) if slot is not None else None, value)
