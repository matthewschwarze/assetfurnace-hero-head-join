"""What AssetFurnace runs for this add-on (inside Blender, the only interpreter an add-on is handed).

    blender -b --python addon_run.py -- OUT --body RAW.glb --preset auto --quality standard [--advanced "..."]

It reads the pictures the body was built from out of the body's own record (front + back, or all four), runs
`head_route.py` under AssetFurnace's Python (GPU, about 15-25 min) and leaves `{run-stem}.glb` in OUT, where
AssetFurnace looks for it. The head is built from the same pictures as the body, cropped alike, and joined with
this add-on's join. Uses only the standard library: Blender's Python has nothing else.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import afroot
import ui_options

RECORD = "hero-head-join.json"      # beside the result: its run folder and the flags it was built with


def python_of(root: Path) -> Path | None:
    for candidate in (root / ".venv" / "bin" / "python", root / ".venv" / "Scripts" / "python.exe"):
        if candidate.is_file():
            return candidate
    return None


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="hero-head-join")
    p.add_argument("out", type=Path)
    p.add_argument("--body", type=Path, required=True)
    p.add_argument("--preset", default="auto")
    p.add_argument("--quality", default="standard")
    p.add_argument("--advanced", default="")
    return p


def body_pictures(body: Path) -> dict[str, Path]:
    """The pictures BODY was built from, by side, from its record: front, and back, right, left when it has them."""
    for record_path in (body.with_suffix(".provenance.json"), body.with_suffix(".json")):
        if record_path.is_file():
            break
    else:
        raise ValueError(f"{body.name} has no record beside it ({body.stem}.provenance.json): pick the raw 3D "
                         "build AssetFurnace made from the pictures")
    record = json.loads(record_path.read_text(encoding="utf-8"))
    keys = {"front": "input", "back": "back_input", "right": "right_input", "left": "left_input"}
    pictures = {}
    for side, key in keys.items():
        entry = record.get(key)
        if isinstance(entry, dict) and entry.get("path"):
            path = Path(entry["path"])
            if not path.is_file():
                raise ValueError(f"the {side} picture this body was built from is gone: {path}")
            pictures[side] = path
    if "front" not in pictures:
        raise ValueError(f"{record_path.name} names no front picture: pick a raw 3D build made from pictures")
    if "back" not in pictures:
        raise ValueError(f"{body.name} was built from the front picture alone: build it from front + back (or four "
                         "pictures) first, so the head can be built from them too")
    return pictures


def body_files(body: Path) -> list[str]:
    """The route's flags for the body build: the model, its cameras, its clean-up dump and its record."""
    views, dump = body.with_suffix(".svviews"), body.with_suffix(".post.bin")
    if not (views / "transforms.json").is_file():
        raise ValueError(f"{body.name} has no {views.name} beside it: pick the raw 3D build (not a Finished or "
                         "rigged copy)")
    flags = ["--body", str(body), "--body-views", str(views)]
    if dump.is_file():
        flags += ["--body-dump", str(dump)]
    for record in (body.with_suffix(".provenance.json"), body.with_suffix(".json")):
        if record.is_file():
            flags += ["--body-record", str(record)]
            break
    return flags


def route_command(a: argparse.Namespace, python: Path, run: Path) -> tuple[list[str], list[str]]:
    """(command, the preset's and advanced flags) for the whole route."""
    flags = ui_options.route_flags(a.preset, a.quality, a.advanced)
    if "--seed" not in flags:
        flags += ["--seed", str(random.randrange(1, 2**31 - 1))]        # a fresh seed for every build
    pictures = body_pictures(a.body)
    sides = [arg for side in ("back", "right", "left") if side in pictures for arg in (f"--{side}", str(pictures[side]))]
    command = [str(python), "-u", str(HERE / "head_route.py"), str(pictures["front"]), "--out", str(run),
               *body_files(a.body), *sides, *flags]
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
        command, flags = route_command(a, python, run)
    except ValueError as error:
        print(f"hero-head-join: {error}", flush=True)
        return 2
    print(f"hero-head-join: {' '.join(flags)}", flush=True)
    env = {**os.environ, "I2L_ROOT": str(root), "I3D_NO_USAGE": "1"}
    code = subprocess.run(command, cwd=str(HERE), env=env, check=False).returncode
    made = run / "hero.glb"
    if code != 0 or not made.is_file():
        print(f"hero-head-join: the build failed (exit {code}); see the log above and {run / 'run.log'}", flush=True)
        return code or 1
    shutil.copyfile(made, out / f"{out.name}.glb")
    (out / f"{out.name}.{RECORD}").write_text(json.dumps({"run": str(run), "flags": flags}, indent=1))
    return 0


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    sys.exit(main(args))
