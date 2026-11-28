# Hero Head Join

An add-on for [AssetFurnace](https://github.com/Bingeljell/image-to-3dlab) that changes how its hero route joins the
new head to the body.

AssetFurnace's hero route builds a character's head again from a close crop of the picture, for a sharper face, and
swaps it onto the body. This add-on keeps that route and replaces the join. That's where the stock route tends to leave
a second pair of ears, flaps of the old neck, a torn collar or a step round the neck. The join gives you:

- **A straight neck cut** under the jaw, with the new head slid straight back onto the old neck.
- **Skull fit**: the new head scaled to the old skull, so a head built a little too big doesn't sit low at the chin.
- **Neck bridge**: both ragged neck edges cut straight, with a skin-coloured strip closing the gap.
- **Neck fit**: the new neck takes the body's shape where they meet, or only its paint.
- **Keep collar**: a stand or fold-down collar stays the body's, and the new head loses its own copy of it. Four parts
  of it (cap, close, patch, liner) can each be left out for a character that one of them spoils.
- **Liner** and **head steps**: keep a shrunk copy of the old head behind the new one (off by default), and choose how
  many build steps the new head gets.

It doesn't work on every character. Ones it has struggled with in testing:

- **Hair at the back of the head** (buns, long hair at the nape): a double bun, a hole at the back, a jagged nape.
  Bald heads join best.
- **High stiff collars**: a second, jagged collar edge inside the real one. Keep collar removes that, but it can
  leave a smeared patch of repainted colour on the collar.
- **Collars close to the skin in colour**: telling cloth from skin is harder, and part of the neck can go with the
  collar.
- **Open fold-down collars and V-necks**: the new neck can come out slimmer than the body's, leaving a line or a
  small gap.
- **Necks that aren't a full ring where they're cut**: no cap goes over the cut, so a dark gap can show from above.
- **Bodies built from four pictures**: the head is still built from the front crop alone, so hair can fall over the
  face and the back of the head can come out with a hole.

Try options on a finished head with the quick tool before you build again.

## Tools

| Tool | What it does | Time |
|---|---|---|
| **Build a hero head** | The whole hero route with this join, on a raw Pixal3D build of the picture (its `.svviews` and `.post.bin` beside it). | GPU, 15-25 min |
| **Try join options (quick)** | Redoes only the join of a finished hero with other options: a hero run's `hero.glb` (AssetFurnace's `output/hero/NAME/hero.glb`) or a Build result. It gives the two parts with their own paint, for looking at rather than shipping, and the log says what to try next. | CPU, about 30 s |

Every option is a field. The defaults are the settings that worked best in testing: cut at the neck, no liner, skull
fit on, neck bridge on. Number fields are text boxes: leave one blank for its default.

From the command line, AssetFurnace needs every field, for example:

    ./lab addon run hero-head-join rejoin --input model=output/hero/NAME/hero.glb --input "cut=at the neck" \
      --input liner= --input skull_fit=on --input neck_bridge=on --input neck_fit=off --input neck_fit_body= \
      --input neck_fit_depth= --input keep_collar=on --input without_cap=true --input without_close=false \
      --input without_patch=false --input without_liner=false --yes

The route also runs on its own, with the same flags as AssetFurnace's `scripts/hero_route.py` plus the join options:
`<install>/.venv/bin/python head_route.py picture.png --out RUN --body BODY.glb ... --keep-collar`.

## Install

    ./lab addon add --unlisted https://github.com/matthewschwarze/assetfurnace-hero-head-join.git@<commit>

It needs AssetFurnace 0.6 or later with Pixal3D, its upscaler and the auto-rig set up (the Setup page). It downloads
nothing.

## How it works

- `head_join.py`: AssetFurnace's `image_to_3dlab.hero`, with its own `graft` (the join) and the helpers that `graft`
  needs. Everything else is imported from your install, so AssetFurnace's fixes reach it.
- `head_route.py`: AssetFurnace's `scripts/hero_route.py`, with its own `main` (the join flags) and `head_command`
  (`--head-steps`).
- `rejoin.py`: the quick join on a finished run folder.
- `addon_run.py`, `ui_options.py`: what AssetFurnace runs (inside Blender), and the fields as route flags.
- `afroot.py`: finds the install (`I2L_ROOT`, the `addons/` folder it sits in, or the venv running it).

## Tests

Run them with AssetFurnace's Python. It has no pytest, so put pytest in a scratch folder first:

    uv pip install --target SCRATCH pytest
    I2L_ROOT=<install> PYTHONPATH=SCRATCH <install>/.venv/bin/python -m pytest -q tests

- `tests/test_af_hero.py` runs AssetFurnace's own hero tests against this join.
- `tests/test_upstream_unchanged.py` fails when AssetFurnace changes one of the two functions copied here (the route's
  `main` and `graft`). Their changes don't reach the copies by themselves, so when it fails, carry the change over.

Licence: Apache-2.0. It builds on AssetFurnace (Apache-2.0); see NOTICE.
