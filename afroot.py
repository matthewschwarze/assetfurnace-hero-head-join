"""Find the AssetFurnace install this add-on runs against and put its code on the path.

The add-on's modules import AssetFurnace's own `image_to_3dlab.hero` and `scripts/hero_route.py` and add the Wilds
join on top, so they need the install first on `sys.path`. The install is, in this order: `I2L_ROOT`; the folder this
add-on sits in when it is installed (`<install>/addons/hero-head-join`); the install whose venv runs this Python
(`<install>/.venv/bin/python`).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def is_install(folder: Path | None) -> bool:
    return folder is not None and (folder / "image_to_3dlab").is_dir() and (folder / "scripts").is_dir()


def find_root(env=os.environ, here: Path = HERE, python: Path = Path(sys.executable)) -> Path | None:
    candidates = []
    if env.get("I2L_ROOT"):
        candidates.append(Path(env["I2L_ROOT"]))
    if here.parent.name == "addons":
        candidates.append(here.parent.parent)
    candidates.append(python.parent.parent.parent)      # <install>/.venv/bin/python (no resolve: venv links)
    for candidate in candidates:
        if is_install(candidate):
            return candidate.resolve()
    return None


def use_install(root: Path | None = None) -> Path:
    """Put the install's root, `viewer/` and `scripts/` ahead of anything else on the path; returns the root."""
    root = root or find_root()
    if root is None:
        raise SystemExit("hero-head-join: no AssetFurnace install found; set I2L_ROOT to it")
    for sub in (root / "scripts", root / "viewer", root, HERE):
        if str(sub) in sys.path:
            sys.path.remove(str(sub))
        sys.path.insert(0, str(sub))
    return root
