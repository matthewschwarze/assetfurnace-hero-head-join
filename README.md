# Hero Head Join

An add-on for [AssetFurnace](https://github.com/Bingeljell/image-to-3dlab) that joins a hero's head onto its body
with a cleaner neck join.

AssetFurnace's Hero finish builds a character's head again from a close crop of the picture, for a sharper face, and
swaps it onto the body. Its join tends to leave a second pair of ears, flaps of the old neck, a torn collar or a step
round the neck. This add-on joins the same head again with its own join:

- a straight cut under the jaw, with the head slid straight back onto the old neck;
- skull fit, so a head built a little too big doesn't sit low at the chin;
- a neck bridge: a skin-coloured strip that closes the gap between the two necks;
- neck fit (the new neck takes the body's shape) and keep collar (a stand collar stays the body's), when the
  neckline needs them.

## Using it

Make a hero with AssetFurnace's own Hero finish first. Then run **Re-join a hero head** (a few minutes, mostly CPU):

| Field | What to pick |
|---|---|
| **Hero model** | The finished hero: its `hero.glb`, in `output/hero/NAME/`. That folder keeps the body, the head and the crop as separate files, which is what makes a re-join possible. |
| **Neck and collar** | **auto** (start here): the tested join, keeping a collar that stands well above the cut. **bare or open neck**: also fits the new neck to the body's. **stand collar**: always keeps the body's collar. **plain**: the tested join, nothing more. |
| **Advanced** | Optional. Leave it empty unless a result needs a nudge (see below). |

The result is a new finished model; the original hero is not changed. Try another preset or advanced option on the
same hero as often as you like.

It doesn't work on every character. Ones it has struggled with in testing:

- **Hair at the back of the head** (buns, long hair at the nape): a double bun, a hole at the back, a jagged nape.
  Bald heads join best.
- **High stiff collars**: a second, jagged collar edge inside the real one. Keep collar removes it, but it can
  leave a smeared patch of repainted colour on the collar.
- **Collars close to the skin in colour**: telling cloth from skin is harder, and part of the neck can go with the
  collar.
- **Open fold-down collars and V-necks**: the new neck can come out slimmer than the body's, leaving a line or a
  small gap.
- **Necks that aren't a full ring where they're cut**: no cap goes over the cut, so a dark gap can show from above.

## Advanced options

Write them in the Advanced box as `name=value`, separated by commas: `neck-fit-depth=0.2, without=cap+patch, seed=7`.
A switch alone (`neck-fit`) means on, `neck-bridge=off` turns one off, and advanced options win over the preset.

| Option | Does |
|---|---|
| `neck-fit`, `neck-fit-paint-only` | Fit the new neck to the body's shape, or only match its paint at the seam. |
| `neck-fit-body=0..1`, `neck-fit-depth=0..1` | How much of the difference the body's neck takes; how far down it changes. |
| `keep-collar`, `without=cap+close+patch+liner` | Keep the body's collar; leave out the parts of it that spoil one character. |
| `trim-cloth` | No collar kept: drop the new head's own copy of the collar round its lower edge at the back and sides (white or pink scraps at the nape). Try it when they show; it can cost a fitted neck its hold (the plain bridge then shows). |
| `neck-bridge=off`, `skull-fit=off`, `liner=0..1` | Turn the bridge or skull fit off; keep a shrunk copy of the old head behind the new one. |

From the command line, AssetFurnace wants every field:

    ./lab addon run hero-head-join join --input model=output/hero/NAME/hero.glb --input preset=auto \
      --input advanced= --yes

## The whole route, from the command line

`head_route.py` is AssetFurnace's hero route with this join built in, for scripts: it builds the head too, so it can
also set the head's size and build steps. It takes the same flags as AssetFurnace's `scripts/hero_route.py` plus the
join options (`--keep-collar`, `--neck-fit`, ...; `head_route.py --help`):

    <install>/.venv/bin/python head_route.py picture.png --out RUN --body BODY.glb --body-views BODY.svviews ...

It can also build the head from all four pictures of a four-view body (`--head-views four --right R --left L`). That's
a test: the head's shape came out right, but the back of the head was painted wrong on the one character tried.

## Install

    ./lab addon add --unlisted https://github.com/matthewschwarze/assetfurnace-hero-head-join.git@<commit>

It needs AssetFurnace 0.6 or later with Pixal3D, its upscaler and the auto-rig set up (the Setup page). It downloads
nothing.

## How it works

- `addon_run.py`: the re-join. It copies the hero's run (big files as hard links), drops the old join's outputs and
  runs `head_route.py` on the copy, which skips every step whose file is there: only the join and what follows it
  run.
- `head_route.py`: AssetFurnace's `scripts/hero_route.py` with its own `main` (the join options, and the test
  four-view head).
- `head_views.py`: the crops for a four-view head (test). Each picture is a view of the same model from another side,
  so the head's vertices are turned to that view and projected the way AssetFurnace crops the front.
- `head_join.py`: AssetFurnace's `image_to_3dlab.hero`, with its own `graft` (the join) and the helpers it needs.
  Everything else is imported from your install, so AssetFurnace's fixes reach it.
- `ui_options.py`: the fields as route flags.
- `afroot.py`: finds the install (`I2L_ROOT`, the `addons/` folder it sits in, or the venv running it).

## Tests

Run them with AssetFurnace's Python. It has no pytest, so put pytest in a scratch folder first:

    uv pip install --target SCRATCH pytest
    I2L_ROOT=<install> PYTHONPATH=SCRATCH <install>/.venv/bin/python -m pytest -q tests

- `tests/test_af_hero.py` runs AssetFurnace's own hero tests against this join.
- `tests/test_upstream_unchanged.py` fails when AssetFurnace changes one of the two functions copied here (the route's
  `main` and `graft`). Their changes don't reach the copies by themselves, so when it fails, carry the change over.

Licence: Apache-2.0. It builds on AssetFurnace (Apache-2.0); see NOTICE.
