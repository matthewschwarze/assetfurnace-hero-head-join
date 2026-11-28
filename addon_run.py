"""What AssetFurnace runs for this add-on (inside Blender, the only interpreter an add-on is handed).

    blender -b --python addon_run.py -- OUT --model RUN/hero.glb --preset auto [--advanced "..."]

It re-joins a finished hero: MODEL is the `hero.glb` of a hero run (AssetFurnace's own Hero finish, or this add-on's
route), whose folder keeps the body, the head, the throwaway rig and the crop as separate files. The run is copied
into OUT (big model files as hard links, so nothing in the original changes), the join's own outputs are dropped from
the copy, and `head_route.py` runs on it under AssetFurnace's Python: every earlier step finds its file and is
skipped, so only the join and what follows it run (one-piece paint, compressed textures, the check sheet). The
finished model lands in OUT as `{run-stem}.glb`. Uses only the standard library: Blender's Python has nothing else.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import afroot
import ui_options

RECORD = "hero-head-join.json"      # beside the result: the run it came from and the flags it was joined with
NEEDED = ("picture.png", "body_raw.glb", "body.glb", "measure_rig.glb", "head_raw.glb", "head.glb", "head_baked.glb")
REDO = ("hero_skin.glb", "grafted.glb", "joined.glb", "hero.glb", "check_sheet.jpg", "graft.json",
        "hero.provenance.json", "unsure.json")   # the join's own outputs (tools/char.py HERO_REDO)
LINKED = (".glb", ".bin", ".ply", ".png", ".jpg")  # big files shared with the original; text files are copied


def python_of(root: Path) -> Path | None:
    for candidate in (root / ".venv" / "bin" / "python", root / ".venv" / "Scripts" / "python.exe"):
        if candidate.is_file():
            return candidate
    return None


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="hero-head-join")
    p.add_argument("out", type=Path)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--preset", default="auto")
    p.add_argument("--advanced", default="")
    return p


def hero_run(model: Path) -> Path:
    """The hero run folder MODEL belongs to; refuses one that is missing a part the join needs."""
    run = model.resolve().parent
    missing = [name for name in NEEDED if not (run / name).exists()]
    if missing:
        raise ValueError(f"{model.name} is not from a finished hero run (its folder has no {', '.join(missing)}): "
                         "pick the hero.glb of a Hero finish, in AssetFurnace's output/hero/NAME")
    return run


def copy_run(run: Path, to: Path) -> None:
    """RUN copied to TO for a re-join: model files and pictures as hard links (no extra space, and the route never
    writes into them), text files copied (the route appends to its log), the join's own outputs left out."""

    def link_or_copy(source, target):
        if Path(source).suffix.lower() in LINKED:
            try:
                os.link(source, target)
                return target
            except OSError:
                pass
        return shutil.copy2(source, target)

    shutil.copytree(run, to, copy_function=link_or_copy, dirs_exist_ok=True,
                    ignore=lambda folder, names: [n for n in names if Path(folder) == run and (n in REDO or n == "check")])


def route_command(a: argparse.Namespace, python: Path, run: Path) -> tuple[list[str], list[str]]:
    """(command, join flags): the route on the copied run, which skips every step but the join and what follows."""
    flags = ui_options.join_flags(a.preset, a.advanced)
    command = [str(python), "-u", str(HERE / "head_route.py"), str(run / "picture.png"), "--out", str(run),
               "--head-views", "front", *flags]
    return command, flags


def main(argv: list[str]) -> int:
    a = parser().parse_args(argv)
    root = afroot.find_root()
    python = python_of(root) if root else None
    if python is None:
        print("hero-head-join: AssetFurnace's own Python was not found (<install>/.venv); set I2L_ROOT", flush=True)
        return 1
    out = a.out
    out.mkdir(parents=True, exist_ok=True)
    run = out / "run"
    try:
        source = hero_run(a.model)
        command, flags = route_command(a, python, run)
    except ValueError as error:
        print(f"hero-head-join: {error}", flush=True)
        return 2
    copy_run(source, run)
    print(f"hero-head-join: re-joining {source.name} with {' '.join(flags)}", flush=True)
    env = {**os.environ, "I2L_ROOT": str(root), "I3D_NO_USAGE": "1"}
    code = subprocess.run(command, cwd=str(HERE), env=env, check=False).returncode
    made = run / "hero.glb"
    if code != 0 or not made.is_file():
        print(f"hero-head-join: the re-join failed (exit {code}); see the log above and {run / 'run.log'}", flush=True)
        return code or 1
    shutil.copyfile(made, out / f"{out.name}.glb")
    (out / f"{out.name}.{RECORD}").write_text(json.dumps({"from": str(source), "flags": flags}, indent=1))
    return 0


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    sys.exit(main(args))
