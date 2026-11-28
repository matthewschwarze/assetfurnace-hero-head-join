"""Put the AssetFurnace install (and this add-on) on the path, as the add-on's own launcher does.

Run with AssetFurnace's own Python, from the add-on's folder or anywhere: `I2L_ROOT` picks the install when the
add-on is not inside one (see `afroot.py`).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import afroot

afroot.use_install()
os.environ["I3D_NO_USAGE"] = "1"
