# rivalgui

A small local Gradio GUI for [rivalcfg](https://github.com/flozz/rivalcfg). It
sniffs the plugged device's CLI capabilities from `rivalcfg --help`, renders a
typed control for every option, and applies each change immediately through the
rivalcfg CLI.

## Run

```sh
cd /path/to/rivalgui
uv venv .venv
. .venv/bin/activate
uv pip install gradio pillow
python -m rivalgui
```

Then open the local URL shown by Gradio (`http://127.0.0.1:7860` by default).
`rivalgui --port 7861 --no-browser` is available too.

The GUI needs `rivalcfg` on `PATH` (or set `RIVALCFG_BIN` to its full path).
It works with any supported rivalcfg mouse; profile and LCD canvas tabs appear
when the installed rivalcfg supports `--print-profile-json`.

## Active profile

The Device tab has a **Default active profile** selector. Changing it applies
`rivalcfg --active-profile N` and persists the choice in
`~/.local/state/rivalgui/default_profile`.

On the Profiles tab the selected edit slot is set active for testing. Switching
back to the Device tab, refreshing, or closing the page restores the default
profile selected in the Device tab.

## How it works

- `rivalgui/adapter.py` parses `rivalcfg --help` into setting metadata
  (ranges, choices, colors, file inputs, buttons/gradients, boolean flags) and
  runs `rivalcfg` subprocesses for every edit.
- `rivalgui/app.py` builds the Gradio interface, including live applying and
  per-profile-slot editing.
- `rivalgui/canvas.py` encodes/decodes the Sensei 128x32 1-bit LCD bitmap
  (512 bytes, page-major, LSB-first) for the drawing canvas.

The GUI is intentionally separate from rivalcfg: it only talks to it through
the command line.
