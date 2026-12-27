"""Share the last appearance across all Mole tabs."""
import os
from pathlib import Path
import tempfile
from cpu_status import WORKFLOW_ID

MODES = {"inherit": ("Auto", "circle.lefthalf.filled"), "light": ("Light", "sun.max"), "dark": ("Dark", "moon")}


def action(op, mode="inherit"):
    folder = Path(os.environ.get("alfred_workflow_data") or
                  Path.home() / "Library/Application Support/Alfred/Workflow Data" / WORKFLOW_ID)
    path = folder / "appearance"
    try:
        if op == "appearance":
            mode = path.read_text().strip()
        elif mode in MODES:
            folder.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(mode="w", dir=folder, delete=False) as stream:
                stream.write(mode)
            os.replace(stream.name, path)
    except OSError:
        pass  # Native per-window persistence remains available.
    if mode not in MODES:
        mode = "inherit"
    title, symbol = MODES[mode]
    return {"variables": {"theme": mode}, "update": {"ids": {
        "dashboardRoot": {"appearance": mode},
        "theme": {"image": {"type": "symbol", "src": symbol, "size": {"width": 16, "height": 16}},
                  "tooltip": f"Appearance · {title}"}
    }}}


def menu_action(args, window, panels):
    _, wanted, current = args
    if wanted == "escape" and current == "none":
        return {"functions": {"ids": {window: "close"}}}
    active = wanted if wanted in panels and wanted != current else "none"
    ids = {name: {"hidden": name != active} for name in panels}
    ids["menuBackdrop"] = {"hidden": active == "none"}
    return {"variables": {"menuOpen": active}, "update": {"ids": ids, "relayout": True}}
