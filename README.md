# rivalgui

A small local [Gradio](https://www.gradio.app/) front-end for
[rivalcfg](https://github.com/flozz/rivalcfg). It discovers the connected
mouse through rivalcfg's CLI, renders every supported setting as an
appropriate control, and applies changes live while you adjust them.

## Features

- **Device-aware UI.** Sniffs the connected device with `rivalcfg --help` and
  builds sliders for ranges, dropdowns for choices, a color picker for RGB
  colors, file uploads for binary settings, and text controls for free-form
  options. Works with any mouse supported by rivalcfg.
- **Live updates.** Every control change runs the matching rivalcfg command
  immediately, so the mouse reacts while you test settings.
- **Onboard profiles.** When rivalcfg supports `--print-profile-json`, a
  Profiles tab loads each slot's values and writes edits through
  `--profile-slot N`. The Device tab has the single active-profile selector;
  the active slot is marked in the Profiles selector.
- **LCD canvas.** The Sensei's 128x32 1-bit LCD image is decoded into a drawing
  canvas and uploaded live with `--lcd-image`.
- **Configurable rivalcfg invocation.** rivalcfg can be called as a CLI
  executable or as a Python module. The GUI only talks to rivalcfg through
  this invocation layer.

## Requirements

- Python 3.10 or newer.
- rivalcfg installed and able to access the mouse.
- No Python import of rivalcfg is required when using the default CLI command.

## Install

From a checkout:

```sh
python -m venv .venv
. .venv/bin/activate
pip install .
```

For development (editable install plus test dependencies):

```sh
pip install -e ".[dev]"
```

## Run

```sh
rivalgui
```

or:

```sh
python -m rivalgui
```

The UI listens on `http://127.0.0.1:7860` and opens the browser by default.
Useful options:

```sh
rivalgui --port 7861 --no-browser
rivalgui --host 0.0.0.0 --port 8080 --no-browser
```

`rivalgui --help` shows all options.

## Configuring how rivalcfg is invoked

rivalgui never imports rivalcfg directly. `rivalgui/invoker.py` builds a
subprocess invoker, so the source of rivalcfg can be a CLI command or a module
invocation.

Default: run `rivalcfg` from `PATH`.

```sh
rivalgui --rivalcfg-command /opt/rivalcfg/bin/rivalcfg
rivalgui --rivalcfg-command "python3 -m rivalcfg"
rivalgui --rivalcfg-command "/opt/venv/bin/rivalcfg --no-save"
```

Invoke as a Python module using the same interpreter as rivalgui:

```sh
rivalgui --rivalcfg-module rivalcfg
```

This runs `sys.executable -m rivalcfg`; rivalcfg must be importable by that
interpreter. If rivalcfg lives in another environment, use
`--rivalcfg-command "path/to/python -m rivalcfg"` or point directly at its
executable.

Environment variables are also supported for launchers and service files:

| Variable | Meaning |
| --- | --- |
| `RIVALCFG_COMMAND` | Command string used to invoke rivalcfg (split shell-style) |
| `RIVALCFG_BIN` | Legacy fallback command string |
| `RIVALCFG_MODULE` | Python module name for `python -m <module>` |

Precedence: `--rivalcfg-module` / `--rivalcfg-command` on the command line,
then `RIVALCFG_MODULE`, then `RIVALCFG_COMMAND` / `RIVALCFG_BIN`, then
`rivalcfg`.

## Using the interface

### Device tab

All global settings discovered from `rivalcfg --help` are shown with typed
controls. Every edit runs rivalcfg immediately and reports the result in the
**Last action** panel.

The **Default active profile** dropdown selects which onboard profile the
mouse uses. Changing it applies `rivalcfg --active-profile N` and stores the
choice in `~/.local/state/rivalgui/default_profile` (or under
`$XDG_STATE_HOME`). The saved choice is applied when the page loads. This is
the only control that changes the active profile.

### Profiles tab

Appears when rivalcfg supports `--print-profile-json`. Choose a slot in the
**Profile to edit** dropdown to load its settings; edits are written to that
slot with `rivalcfg --profile-slot N ...`. The currently active profile
(selected on the Device tab) is marked `(active)` in the selector. The
**Reload selected slot from device** button re-reads the chosen slot.

### LCD image

For devices with a bitmap LCD (`--lcd-image`), the Profiles tab shows a 1-bit
drawing canvas. The Sensei format is 128x32 pixels, 512 bytes, page-major with
LSB-first bit order; drawing changes are encoded and uploaded live.

### Other devices

Profiles and the LCD canvas appear only when rivalcfg advertises the related
options (`--print-profile-json`); the Device tab's active-profile dropdown
requires `--active-profile`. Generic settings on all other supported mice are
still discovered and exposed automatically.

## How it works

- `rivalgui/invoker.py` — spawns rivalcfg as CLI command or `python -m`
  module, maps launch errors to readable messages, and lets the rest of the
  app stay independent of the process mechanism.
- `rivalgui/adapter.py` — parses `rivalcfg --help` output into settings and
  features, reads `--print-profile-json`, and maps UI edits to rivalcfg
  arguments.
- `rivalgui/app.py` — builds the Gradio interface, active-profile selection,
  profile editing and live status reporting.
- `rivalgui/canvas.py` — encodes and decodes the Sensei 128x32 1-bit LCD
  bitmap.
- `rivalgui/__main__.py` — CLI entry point and launch options.

The project intentionally stays small and talks to rivalcfg only through its
CLI/module interface.

## Development

Run the test suite:

```sh
python -m unittest discover -s test -v
```

The tests cover help parsing, profile handling, bitmap round-trips, and the
command/module invocation layer.

## License

MIT. See `LICENSE`.
