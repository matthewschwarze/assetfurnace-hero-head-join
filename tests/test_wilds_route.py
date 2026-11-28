"""The route's own additions: the head's build command."""
from __future__ import annotations

import wilds_route as hero_route


def test_head_command_passes_steps_only_when_asked(tmp_path):
    picture, out = tmp_path / "crop.png", tmp_path / "head_raw.glb"
    plain = hero_route.head_command(picture, out, 7)
    assert plain[-4:] == [picture, out, "--seed", "7"] and "--steps" not in plain
    assert hero_route.head_command(picture, out, 7, steps=20)[-2:] == ["--steps", "20"]

