# rivalgui tickets

- [x] **RG-1 - Project scaffold.** Standalone Python project (`rivalgui`), Gradio UI, entry point `rivalgui` / `python -m rivalgui`, runs locally on 127.0.0.1.
- [x] **RG-2 - Capability sniffing.** Ask `rivalcfg --help` for the plugged device and parse every option into setting metadata: ranges, choices, colors, file uploads, buttons/gradients, boolean flags, defaults and help text. Works for any rivalcfg device, not only the Sensei.
- [x] **RG-3 - Typed controls.** Render each setting with a suitable Gradio widget: slider for ranges, dropdown/radio for choices, color picker for RGB colors, number/text input for free-form values, file upload for binary files, checkbox for flag-only options.
- [x] **RG-4 - Live apply.** Every change is sent to the mouse immediately by invoking `rivalcfg <option> <value>` as a subprocess. Errors and command results are shown in the status panel.
- [x] **RG-5 - Onboard profile management.** When `rivalcfg --print-profile-json` is available, show profile slots with their names, select the slot to edit, load its current values, and write edits back through `rivalcfg --profile-slot N ...`. Reload button re-reads the selected slot.
- [x] **RG-6 - LCD 1-bit canvas.** Decode the 128x32 1bpp LCD image from the selected profile into a drawing canvas (page-major, LSB-first, 512 bytes), edit it with brush/eraser, and upload the encoded bitmap live with `--lcd-image`.
- [x] **RG-7 - Device actions.** Firmware version in the header, reset-to-defaults action, and graceful handling of no-device / CLI failure.
- [x] **RG-9 - Active profile selection.** The Device tab is the only active-profile control: its dropdown selects and persists the active profile (via rivalcfg `--active-profile`) and applies it on load/change. The Profiles tab selector only chooses the slot to edit and marks the active one as `(active)`; it never switches the active profile.
- [x] **RG-8 - Packaging, docs and tests.** `pyproject.toml`, README, unit tests for help parsing, profile JSON handling and bitmap round-trips plus a live/dry smoke check.
