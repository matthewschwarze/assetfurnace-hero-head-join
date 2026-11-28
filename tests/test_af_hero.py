"""AssetFurnace's own hero tests, run against `head_join`: our `graft` replaces theirs, so it must pass them too.

The tests are loaded from the install's `tests/test_hero.py` and given `head_join` as their `hero`; any test that
imports from `image_to_3dlab.hero` itself still gets AssetFurnace's (the same objects, but for `graft`).
"""
from __future__ import annotations

import importlib.util

import afroot
import head_join

_spec = importlib.util.spec_from_file_location("af_test_hero", afroot.find_root() / "tests" / "test_hero.py")
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
_module.hero = head_join

globals().update({name: value for name, value in vars(_module).items() if name.startswith("test_")})
