"""AssetFurnace's two functions this add-on replaces with its own copies: still the versions those copies came from?

`head_route.main` is a copy of AssetFurnace's `hero_route.main` (plus the join flags) and `head_join.graft` a reworked
copy of its `hero.graft`. Everything else is imported, so AssetFurnace's fixes reach the add-on by themselves; these two
do not. When one fails here, AssetFurnace changed it: carry the change into the copy, then update the fingerprint.
"""
from __future__ import annotations

import hashlib
import inspect

import hero_route
from image_to_3dlab import hero

# The versions the copies are based on (AssetFurnace b406e81d, 2026-11-28).
BASED_ON = {
    "hero_route.main": "b154585b9bd96cc24c2d0e96859b9288cdbcba11ae5cee20a87122533f0c165c",
    "hero.graft": "94bd113ece5b7a7b7a825e88433d7eb3f93f78d06346a092922a5755c3f09299",
}


def fingerprint(function) -> str:
    return hashlib.sha256(inspect.getsource(function).encode()).hexdigest()


def test_assetfurnace_s_route_main_is_the_one_head_route_copies():
    assert fingerprint(hero_route.main) == BASED_ON["hero_route.main"], (
        "AssetFurnace changed scripts/hero_route.py main(): carry the change into head_route.py main()")


def test_assetfurnace_s_graft_is_the_one_head_join_reworks():
    assert fingerprint(hero.graft) == BASED_ON["hero.graft"], (
        "AssetFurnace changed image_to_3dlab/hero.py graft(): see what changed and carry it into head_join.py graft()")
