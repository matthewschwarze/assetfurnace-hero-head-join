"""The studio's fields as the route's flags, and the two tools' commands as AssetFurnace builds them."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from image_to_3dlab import addons as ai

import addon_run
import rejoin
import ui_options
import wilds_route

HERE = Path(__file__).resolve().parents[1]


def fields(**given):
    return ui_options.parser().parse_args([f"--{k.replace('_', '-')}={v}" for k, v in given.items()])


def test_the_defaults_are_the_wilds_ones():
    # tools/char.py HERO_OPTIONS: --liner 0 --cut-at neck --skull-fit --neck-bridge
    assert ui_options.join_flags(fields()) == ["--cut-at", "neck", "--liner", "0", "--skull-fit", "--neck-bridge"]


def test_neck_fit_and_keep_collar_with_parts_left_out():
    flags = ui_options.join_flags(fields(neck_fit="paint only", neck_fit_depth="0.2", keep_collar="on",
                                         without_cap="true", without_liner="true", without_patch="false"))
    assert flags[-7:] == ["--neck-fit", "--neck-fit-paint-only", "--neck-fit-depth", "0.2", "--keep-collar",
                          "--keep-collar-without", "cap,liner"]


def test_blank_numbers_are_defaults_and_bad_ones_are_refused():
    assert "--neck-fit-body" not in ui_options.join_flags(fields(neck_fit="on", neck_fit_body=" "))
    with pytest.raises(ValueError, match="not a number"):
        ui_options.join_flags(fields(liner="lots"))
    with pytest.raises(ValueError, match="outside"):
        ui_options.join_flags(fields(neck_fit="on", neck_fit_body="2"))
    with pytest.raises(ValueError, match="only apply with Keep collar"):
        ui_options.join_flags(fields(without_cap="true"))


def test_every_join_flag_is_one_the_route_and_the_rejoin_take():
    flags = ui_options.join_flags(fields(neck_fit="paint only", neck_fit_body="0.5", neck_fit_depth="0.2",
                                         keep_collar="on", without_close="true", liner="0.1"))
    rejoin.join_parser().parse_args(["run", "out.glb", "report.json", *flags])
    source = (HERE / "wilds_route.py").read_text()
    for flag in (f for f in flags if f.startswith("--")):
        assert f'"{flag}"' in source, flag
    assert wilds_route.head_command  # the route module imports against the install


def test_char_face_line_drops_its_own_defaults():
    flags = ui_options.join_flags(fields(keep_collar="on", without_cap="true"))
    assert ui_options.char_face_flags(flags) == ["--keep-collar", "--without", "cap"]
    run = Path("/x/output/hero/pc_f04b")
    assert addon_run.char_line(run, flags).endswith("char face pc_f04b --regraft --keep-collar --without cap")
    assert "for looking only" in addon_run.char_line(run, ui_options.join_flags(fields(skull_fit="off")))


def test_run_of_finds_a_route_folder_or_the_note_beside_a_result(tmp_path):
    run = tmp_path / "hero"
    run.mkdir()
    (run / "graft.json").write_text("{}")
    assert addon_run.run_of(run / "hero.glb") == run
    result = tmp_path / "addon" / "r1.glb"
    result.parent.mkdir()
    (result.parent / f"r1.{addon_run.RECORD}").write_text(json.dumps({"run": str(run)}))
    assert addon_run.run_of(result) == run
    with pytest.raises(ValueError, match="not from a hero run"):
        addon_run.run_of(tmp_path / "other.glb")


def test_the_manifest_s_commands_reach_the_runner(tmp_path):
    manifest = ai.read_manifest(HERE / "addon.json")
    tools = {tool.id: tool for tool in manifest.tools}
    body = tmp_path / "body.glb"
    body.write_bytes(b"glb")
    (tmp_path / "body.svviews").mkdir()
    (tmp_path / "body.svviews" / "transforms.json").write_text("{}")
    (tmp_path / "body.post.bin").write_bytes(b"")
    picture = tmp_path / "front.png"
    picture.write_bytes(b"png")
    blank = {i.id: (i.choices[0] if i.choices else "false" if i.type == "toggle" else "") for i in tools["head"].inputs}
    raw = {**blank, "picture": str(picture), "body": str(body), "seed": "7", "keep_collar": "on", "without_cap": "true"}
    argv = ai.build_command(tools["head"], ai.parse_inputs(raw, tools["head"]), out_dir=tmp_path / "out",
                            blender="blender")
    rest = argv[argv.index("--") + 1:]
    assert rest[:2] == ["head", str(tmp_path / "out")]
    a = addon_run.head_parser().parse_args(rest[2:])
    command, join, seed = addon_run.head_command(a, Path("python"), tmp_path / "run")
    assert seed == 7 and command[command.index("--body-dump") + 1] == str(tmp_path / "body.post.bin")
    assert command[command.index("--head-faces") + 1] == "25000" and "--keep-collar-without" in join
