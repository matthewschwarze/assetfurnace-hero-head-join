"""The tool's three fields as the route's flags, the pictures read from the body build, and the command AssetFurnace
builds from the manifest."""
from __future__ import annotations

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
    ("head-views=side", "one of front, four, all"),
    ("without=hat", "without takes"),
])
def test_a_bad_advanced_option_is_refused_with_a_readable_message(text, message):
    with pytest.raises(ValueError, match=message):
        ui_options.route_flags("auto", "standard", text)


def test_without_needs_a_kept_collar():
    with pytest.raises(ValueError, match="only applies with keep-collar"):
        ui_options.route_flags("plain", "standard", "without=cap")
    assert "--keep-collar-without" in ui_options.route_flags("auto", "standard", "without=cap")


def test_a_re_join_takes_join_options_only():
    flags = ui_options.join_flags("auto", "neck-fit-depth=0.2, without=cap")
    assert "--auto-collar" in flags and "--head-faces" not in flags and "--head-steps" not in flags
    with pytest.raises(ValueError, match="unknown option 'head-faces'"):
        ui_options.join_flags("auto", "head-faces=30000")


def _hero_run(tmp_path):
    """A finished hero run as the Hero finish leaves it: every part as its own file, plus the join's outputs."""
    run = tmp_path / "output" / "hero" / "zz"
    run.mkdir(parents=True)
    for name in (*addon_run.NEEDED, *addon_run.REDO, "run.log", "head_crop.png"):
        (run / name).write_bytes(name.encode())
    (run / "check").mkdir()
    (run / "check" / "head_front.png").write_bytes(b"old")
    return run


def test_the_run_is_copied_without_the_join_s_outputs_and_the_original_stays_as_it_was(tmp_path):
    run = _hero_run(tmp_path)
    copy = tmp_path / "out" / "run"
    addon_run.copy_run(run, copy)
    assert all((copy / name).is_file() for name in addon_run.NEEDED)
    assert not any((copy / name).exists() for name in addon_run.REDO) and not (copy / "check").exists()
    (copy / "run.log").write_text("appended by the route")                 # text: a copy of its own
    assert (run / "run.log").read_bytes() == b"run.log"
    assert (copy / "body.glb").stat().st_ino == (run / "body.glb").stat().st_ino   # big files: hard links


def test_a_model_from_anywhere_but_a_hero_run_is_refused(tmp_path):
    stray = tmp_path / "stray.glb"
    stray.write_bytes(b"glb")
    with pytest.raises(ValueError, match="not from a finished hero run"):
        addon_run.hero_run(stray)


def test_the_manifest_s_command_reaches_the_route(tmp_path):
    manifest = ai.read_manifest(HERE / "addon.json")
    (tool,) = manifest.tools
    run = _hero_run(tmp_path)
    raw = {"model": str(run / "hero.glb"), "preset": "stand collar", "advanced": ""}
    argv = ai.build_command(tool, ai.parse_inputs(raw, tool), out_dir=tmp_path / "out", blender="blender")
    a = addon_run.parser().parse_args(argv[argv.index("--") + 1:])
    assert addon_run.hero_run(a.model) == run
    command, flags = addon_run.route_command(a, Path("python"), tmp_path / "out" / "run")
    assert command[2].endswith("head_route.py") and command[3] == str(tmp_path / "out" / "run" / "picture.png")
    assert command[command.index("--head-views") + 1] == "front" and "--keep-collar" in flags
