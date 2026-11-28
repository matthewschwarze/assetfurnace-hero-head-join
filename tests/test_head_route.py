"""The route's own additions: the head's build command."""
from __future__ import annotations

import head_route as hero_route


def test_head_command_passes_steps_only_when_asked(tmp_path):
    picture, out = tmp_path / "crop.png", tmp_path / "head_raw.glb"
    plain = hero_route.head_command(picture, out, 7)
    assert plain[-4:] == [picture, out, "--seed", "7"] and "--steps" not in plain
    assert hero_route.head_command(picture, out, 7, steps=20)[-2:] == ["--steps", "20"]



def test_head_command_builds_from_the_other_crops_too(tmp_path):
    picture, out = tmp_path / "crop.png", tmp_path / "head_raw.glb"
    two = hero_route.head_command(picture, out, 7, views={"back": tmp_path / "b.png"})
    assert two[two.index("--back") + 1] == tmp_path / "b.png" and "--right" not in two and "--pixel-match" not in two
    four = hero_route.head_command(picture, out, 7, views={s: tmp_path / f"{s}.png" for s in ("back", "right", "left")})
    assert "--right" in four and "--left" in four and "--pixel-match" in four
    assert four[four.index("--sides-paint") + 1] == "safe"
