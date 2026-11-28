"""The tool's three fields as the route's flags, the pictures read from the body build, and the command AssetFurnace
builds from the manifest."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from image_to_3dlab import addons as ai

import addon_run
import ui_options

HERE = Path(__file__).resolve().parents[1]


def test_auto_is_the_tested_join_with_the_collar_rule():
    flags = ui_options.route_flags("auto", "standard")
    assert flags[:4] == ["--cut-at", "neck", "--liner", "0"]
    assert {"--skull-fit", "--neck-bridge", "--auto-collar"} <= set(flags)
    assert flags[flags.index("--head-faces") + 1] == "25000" and flags[flags.index("--head-steps") + 1] == "12"


def test_presets_and_quality():
    assert "--keep-collar" in ui_options.route_flags("stand collar", "standard")
    assert "--neck-fit" in ui_options.route_flags("bare or open neck", "standard")
    plain = ui_options.route_flags("plain", "high")
    assert "--auto-collar" not in plain and plain[plain.index("--head-steps") + 1] == "20"


def test_advanced_options_win_over_the_preset():
    flags = ui_options.route_flags("stand collar", "standard",
                                   "neck-bridge=off, without=cap+patch, neck_fit_depth=0.2, seed=7, head-views=front")
    assert "--neck-bridge" not in flags and "--keep-collar" in flags
    assert flags[flags.index("--keep-collar-without") + 1] == "cap,patch"
    assert flags[flags.index("--neck-fit-depth") + 1] == "0.2" and flags[flags.index("--seed") + 1] == "7"
    assert flags[flags.index("--head-views") + 1] == "front"
    assert "--neck-fit" in ui_options.route_flags("plain", "standard", "neck-fit")   # a bare name means on


@pytest.mark.parametrize(("text", "message"), [
    ("colour=red", "unknown option"),
    ("neck-fit-depth=deep", "needs a number"),
    ("liner=2", "from 0 to 1"),
    ("seed=1.5", "whole number"),
    ("head-views=side", "one of all, front"),
    ("without=hat", "without takes"),
])
def test_a_bad_advanced_option_is_refused_with_a_readable_message(text, message):
    with pytest.raises(ValueError, match=message):
        ui_options.route_flags("auto", "standard", text)


def test_without_needs_a_kept_collar():
    with pytest.raises(ValueError, match="only applies with keep-collar"):
        ui_options.route_flags("plain", "standard", "without=cap")
    assert "--keep-collar-without" in ui_options.route_flags("auto", "standard", "without=cap")


def _build(tmp_path, sides=("back",)):
    """A raw 3D build as AssetFurnace's Pixal3D route leaves it: model, cameras, dump, record naming its pictures."""
    body = tmp_path / "run" / "body.glb"
    body.parent.mkdir()
    body.write_bytes(b"glb")
    (tmp_path / "run" / "body.svviews").mkdir()
    (tmp_path / "run" / "body.svviews" / "transforms.json").write_text("{}")
    (tmp_path / "run" / "body.post.bin").write_bytes(b"")
    record = {}
    for side, key in (("front", "input"), *((s, f"{s}_input") for s in sides)):
        picture = tmp_path / f"{side}.png"
        picture.write_bytes(b"png")
        record[key] = {"path": str(picture)}
    body.with_suffix(".provenance.json").write_text(json.dumps(record))
    return body


def test_the_pictures_come_from_the_body_build(tmp_path):
    body = _build(tmp_path, ("back", "right", "left"))
    assert sorted(addon_run.body_pictures(body)) == ["back", "front", "left", "right"]


def test_a_front_only_build_is_refused(tmp_path):
    with pytest.raises(ValueError, match="front picture alone"):
        addon_run.body_pictures(_build(tmp_path, ()))


def test_the_manifest_s_command_reaches_the_route(tmp_path):
    manifest = ai.read_manifest(HERE / "addon.json")
    (tool,) = manifest.tools
    body = _build(tmp_path, ("back", "right", "left"))
    raw = {"body": str(body), "preset": "stand collar", "quality": "fast", "advanced": ""}
    argv = ai.build_command(tool, ai.parse_inputs(raw, tool), out_dir=tmp_path / "out", blender="blender")
    a = addon_run.parser().parse_args(argv[argv.index("--") + 1:])
    command, flags = addon_run.route_command(a, Path("python"), tmp_path / "run_out")
    assert command[2].endswith("head_route.py") and command[3] == str(tmp_path / "front.png")
    for side in ("back", "right", "left"):
        assert command[command.index(f"--{side}") + 1] == str(tmp_path / f"{side}.png")
    assert "--keep-collar" in flags and "--seed" in flags and "--body-dump" in command
