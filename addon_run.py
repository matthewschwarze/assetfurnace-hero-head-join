"""What AssetFurnace runs for this add-on's two tools (inside Blender, the only interpreter an add-on is handed).

    blender -b --python addon_run.py -- head   OUT --picture P --body RAW.glb [fields...]
    blender -b --python addon_run.py -- rejoin OUT --model HERO.glb [fields...]

`head` runs the whole hero route with the Wilds join (`wilds_route.py`, GPU, about 15-25 min): the head is built
again from a close crop of the picture and joined onto the body. `rejoin` redoes only the join of a finished run
with other options (`rejoin.py`, CPU, about 30 s): the quick way to try options. Both run under AssetFurnace's own
Python (`<install>/.venv`) and leave `{run-stem}.glb` in OUT, where AssetFurnace looks for it.

The join's fields are in `ui_options.py`. Uses only the standard library: Blender's Python has nothing else.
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

HERO_SIZES = (25000, 25000)     # tools/char.py FACE_SIZES["hero"]: body and head triangles of a player character
HEAD_STEPS = 12                 # tools/char.py: the head's build steps since 2026-11-11
RECORD = "hero-head-join.json"      # beside the result: where its run folder is, and the flags it was joined with


def python_of(root: Path) -> Path | None:
    for candidate in (root / ".venv" / "bin" / "python", root / ".venv" / "Scripts" / "python.exe"):
        if candidate.is_file():
            return candidate
    return None


def head_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="hero-head-join head", parents=[ui_options.parser()])
    p.add_argument("--picture", type=Path, required=True)
    p.add_argument("--body", type=Path, required=True)
    p.add_argument("--back", default="")
    p.add_argument("--body-faces", default="")
    p.add_argument("--head-faces", default="")
    p.add_argument("--head-steps", default="")
    p.add_argument("--seed", default="")
    return p


def rejoin_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="hero-head-join rejoin", parents=[ui_options.parser()])
    p.add_argument("--model", type=Path, required=True)
    return p


def whole(text: str, name: str, low: int, high: int, default: int) -> int:
    value = ui_options.number(text, name, low, high)
    if value is None:
        return default
    if float(value) != int(float(value)):
        raise ValueError(f"{name}: {text} is not a whole number")
    return int(float(value))


def body_files(body: Path) -> list[str]:
    """The route's flags for an existing Pixal3D build BODY: its cameras, its dump and its run record beside it."""
    views, dump = body.with_suffix(".svviews"), body.with_suffix(".post.bin")
    if not (views / "transforms.json").is_file():
        raise ValueError(f"{body.name} has no {views.name} beside it: pick the raw Pixal3D build of the picture "
                         "(not a Finished or rigged copy)")
    flags = ["--body", str(body), "--body-views", str(views)]
    if dump.is_file():
        flags += ["--body-dump", str(dump)]
    for record in (body.with_suffix(".provenance.json"), body.with_suffix(".json")):
        if record.is_file():
            flags += ["--body-record", str(record)]
            break
    return flags


def head_command(a: argparse.Namespace, python: Path, run: Path) -> tuple[list[str], list[str], int]:
    """(command, join flags, seed) for the whole route."""
    join = ui_options.join_flags(a)
    seed = whole(a.seed, "seed", 0, 2**31 - 1, random.randrange(1, 2**31 - 1))   # a fresh seed a build (Matt's rule)
    command = [str(python), "-u", str(HERE / "wilds_route.py"), str(a.picture), "--out", str(run), *body_files(a.body),
               "--body-faces", str(whole(a.body_faces, "body triangles", 1000, 200000, HERO_SIZES[0])),
               "--head-faces", str(whole(a.head_faces, "head triangles", 1000, 200000, HERO_SIZES[1])),
               "--head-steps", str(whole(a.head_steps, "head steps", 1, 50, HEAD_STEPS)), "--seed", str(seed)]
    if a.back.strip():
        back = Path(a.back.strip()).expanduser()
        if not back.is_file():
            raise ValueError(f"back picture: {back} is not a file")
        command += ["--back", str(back)]
    return command + join, join, seed


def run_of(model: Path) -> Path:
    """The hero run folder MODEL came from: its own folder (a route's `hero.glb`), or the one this add-on noted
    beside a result of its `head` tool."""
    if (model.parent / "graft.json").is_file():
        return model.parent
    note = model.with_name(f"{model.stem}.{RECORD}")
    if note.is_file():
        return Path(json.loads(note.read_text())["run"])
    raise ValueError(f"{model.name} is not from a hero run: pick a run's hero.glb (e.g. output/hero/NAME/hero.glb) "
                     "or a result of this add-on's Build tool")


def char_line(run: Path, join: list[str]) -> str:
    """The `char face` command that keeps JOIN for the character this run belongs to (`char face` runs land in
    AssetFurnace's output/hero/NAME)."""
    name = run.name if run.parent.name == "hero" else "NAME"
    flags = ui_options.char_face_flags(join)
    line = f"to keep these options: tools/lab char face {name} --regraft {' '.join(flags) or '--plain-join'}"
    defaults = {"--cut-at", "--skull-fit", "--neck-bridge"} - set(join)
    if defaults or join[join.index("--liner") + 1] != "0":
        line += " (char face always cuts at the neck, liner 0, with skull fit and neck bridge: other values here " \
                "are for looking only)"
    return line


def main(argv: list[str]) -> int:
    tool, out, rest = argv[0], Path(argv[1]), argv[2:]
    root = afroot.find_root()
    python = python_of(root) if root else None
    if python is None:
        print("hero-head-join: AssetFurnace's own Python was not found (<install>/.venv); set I2L_ROOT", flush=True)
        return 1
    out.mkdir(parents=True, exist_ok=True)
    result = out / f"{out.name}.glb"
    env = {**os.environ, "I2L_ROOT": str(root), "I3D_NO_USAGE": "1"}
    try:
        if tool == "head":
            a = head_parser().parse_args(rest)
            run = out / "run"
            command, join, seed = head_command(a, python, run)
            print(f"hero-head-join: build seed {seed}; join {' '.join(join)}", flush=True)
            made = run / "hero.glb"
        elif tool == "rejoin":
            a = rejoin_parser().parse_args(rest)
            run = run_of(a.model.resolve())
            join = ui_options.join_flags(a)
            made = out / "rejoin.glb"
            command = [str(python), "-u", str(HERE / "rejoin.py"), str(run), str(made), str(out / "join.json"), *join]
            print(f"hero-head-join: joining {run} again with {' '.join(join)}", flush=True)
        else:
            print(f"hero-head-join: unknown tool {tool!r}", flush=True)
            return 2
    except ValueError as error:
        print(f"hero-head-join: {error}", flush=True)
        return 2
    code = subprocess.run(command, cwd=str(HERE), env=env, check=False).returncode
    if code != 0 or not made.is_file():
        print(f"hero-head-join: {tool} failed (exit {code}); see the log above" + (f" and {run / 'run.log'}"
              if tool == "head" else ""), flush=True)
        return code or 1
    shutil.copyfile(made, result)
    (out / f"{out.name}.{RECORD}").write_text(json.dumps({"tool": tool, "run": str(run), "join": join}, indent=1))
    if tool == "rejoin":
        print(char_line(run, join), flush=True)
    return 0


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    sys.exit(main(args))
