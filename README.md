# Hero Head Join (AssetFurnace add-on)

The hero head join made for The Wilds: AssetFurnace's hero route (the head is built again from a close crop of the
picture and joined onto the body), with our own join on top:

- **straight neck cut** under the jaw, the new head slid straight back onto the old neck;
- **neck bridge**: both ragged necks cut straight, a skin-coloured strip closes the gap;
- **neck fit**: the new head's neck takes the body's shape where they meet (or only its paint);
- **keep collar**: a stand or fold-down collar stays the body's and the new head loses its copy, with four parts
  that can each be left out for the one character a part spoils (cap, close, patch, liner);
- **skull fit**, **liner** and **head steps**.

It does not work on every character yet. That is why it is an add-on and not a change to AssetFurnace: no one gets it
without installing it.

## Tools

| Tool | What it does | Time |
|---|---|---|
| **Build a hero head** (`head`) | The whole route on a raw Pixal3D build of the picture (its `.svviews` and `.post.bin` beside it). | GPU, 15-25 min |
| **Try join options (quick)** (`rejoin`) | Redo only the join of a finished hero with other options. Takes a run's `hero.glb` (`char face` runs: AssetFurnace's `output/hero/NAME/hero.glb`) or a Build result. Gives the two parts with their own paint, for looking at, not for shipping. The log prints the `char face` line that keeps the options. | CPU, about 30 s |

Every join option is a field. The defaults are the Wilds ones (`tools/char.py` `HERO_OPTIONS`): cut at the neck,
liner 0, skull fit on, neck bridge on. Number fields are text boxes: leave one blank for its default.

From the command line, AssetFurnace wants every field, e.g.:

    tools/lab addon run hero-head-join rejoin --input model=assetfurnace/output/hero/NAME/hero.glb --input "cut=at the neck" \
      --input liner= --input skull_fit=on --input neck_bridge=on --input neck_fit=off --input neck_fit_body= \
      --input neck_fit_depth= --input keep_collar=on --input without_cap=true --input without_close=false \
      --input without_patch=false --input without_liner=false --yes

`tools/char.py face` doesn't go through AssetFurnace's add-on runner. It runs `wilds_route.py` itself, and the
join regression set (`tools/af_joincheck.py`) imports `wilds_hero` itself. Both use this folder, the working copy.
The studio uses the copy installed in AssetFurnace's `addons/hero-head-join`, pinned to a commit.

## Files

- `wilds_hero.py`: AssetFurnace's `image_to_3dlab.hero` with the Wilds join on top. Our `graft` replaces theirs,
  plus the helpers it needs. Everything else is imported from the install, so its fixes reach us.
- `wilds_route.py`: AssetFurnace's `scripts/hero_route.py` with our `main` (the join flags) and `head_command`
  (`--head-steps`).
- `rejoin.py`: the quick join on a finished run folder.
- `addon_run.py`, `ui_options.py`: what AssetFurnace runs (inside Blender), and the fields as route flags.
- `afroot.py`: finds the install (`I2L_ROOT`, the `addons/` folder it sits in, or the venv running it).

## After an edit, or after an AssetFurnace update

1. Run the tests with AssetFurnace's Python (it has no pytest: `uv pip install --target SCRATCH pytest ruff`):
   `I2L_ROOT=<install> PYTHONPATH=SCRATCH <install>/.venv/bin/python -m pytest -q tests`.
   `tests/test_af_hero.py` runs AssetFurnace's own hero tests against our `graft`.
2. `tools/lab joincheck run`: every kept character, same report and pictures.
3. For the studio: commit, then reinstall the pinned copy (`tools/lab addon remove hero-head-join`, then
   `tools/lab addon add --unlisted /home/matt/Documents/ai/animation/addons/hero-head-join@<commit>`).

An AssetFurnace update can break us without a merge conflict, because we use its functions by name. Step 2 is the
check that catches it.

Moved out of AssetFurnace (Matt's fork, branch `main`, nine commits on v0.5.10 and later) on 2026-11-28. On the joincheck set
against plain upstream AssetFurnace, it gave the same reports and the same meshes, to 1e-6, as the old branch.
