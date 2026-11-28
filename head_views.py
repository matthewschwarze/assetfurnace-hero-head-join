"""The head cropped out of every picture a body was built from, at one shared scale.

AssetFurnace's hero route crops the head out of the front picture only, so Pixal3D has to guess the back of the head
(on a bald head it guessed a ridge round the crown). A body built from front + back, or from four pictures, has the
back and the sides drawn too. This crops the same head out of each of them, so the head can be built from the same
views as the body.

Each picture is a view of the same model from another side. In the front picture, screen x is the model's x; seen
from behind it is -x; from the subject's right side (camera at -X looking +X) it is +z, from the left side -z. Up is y
in all of them. So the head's vertices are turned to each view and projected with AssetFurnace's own `frame` and
`project`, fitted to that picture's figure.

The crops must share one scale: the builder scales every picture by the height of its cut-out
(`pixal3d_generate.pad_views`). So every crop covers the same height of the model, the front crop's: the same top
and the same side length in model units, centred across on the head as that view sees it.
"""
from __future__ import annotations

import numpy as np
from image_to_3dlab.hero import frame, project

SIDES = ("front", "back", "right", "left")
# Screen x of each view as (a, b): a * model x + b * model z.
SCREEN_X = {"front": (1.0, 0.0), "back": (-1.0, 0.0), "right": (0.0, 1.0), "left": (0.0, -1.0)}


def view_vertices(vertices: np.ndarray, side: str) -> np.ndarray:
    """VERTICES turned so that column 0 is the screen x of the SIDE view (column 1, up, unchanged)."""
    a, b = SCREEN_X[side]
    turned = np.array(vertices, dtype=float, copy=True)
    turned[:, 0] = a * vertices[:, 0] + b * vertices[:, 2]
    return turned


def view_crops(vertices: np.ndarray, head: np.ndarray, boxes: dict[str, tuple[int, int, int, int]],
               sizes: dict[str, tuple[int, int]], front_crop: tuple[int, int, int, int]) -> dict[str, tuple[int, int, int, int]]:
    """A square crop (x0, y0, x1, y1) of the head in each picture.

    VERTICES are the body's, HEAD a mask of its head's vertices. BOXES are each picture's figure box (x0, x1, y0, y1,
    from `picture_box` of its cut-out), SIZES each picture's (width, height). FRONT_CROP is the route's own front crop,
    which is kept as it is; the others cover the same model height, centred across on the head as each view sees it."""
    centre, per_px, box_centre = frame(vertices, boxes["front"])
    x0, y0, x1, _y1 = front_crop
    side_world = (x1 - x0) * per_px
    top_world = centre[1] - (y0 - box_centre[1]) * per_px       # picture y runs down
    crops = {"front": tuple(int(v) for v in front_crop)}
    for side, box in boxes.items():
        if side == "front":
            continue
        turned = view_vertices(vertices, side)
        fr = frame(turned, box)
        v_centre, v_per_px, v_box_centre = fr
        px, _py = project(turned[head], fr)
        width, height = sizes[side]
        length = min(side_world / v_per_px, width, height)
        top = v_box_centre[1] - (top_world - v_centre[1]) / v_per_px
        left = (px.min() + px.max()) / 2 - length / 2
        left = float(np.clip(left, 0, width - length))
        top = float(np.clip(top, 0, height - length))
        length_px = int(round(length))
        crops[side] = (int(round(left)), int(round(top)), int(round(left)) + length_px, int(round(top)) + length_px)
    return crops


def sides_of(pictures: dict[str, object]) -> tuple[str, ...]:
    """The views the head is built from: front + back, or all four; never the sides without the back (the builder
    refuses that), never one side alone."""
    if "back" not in pictures:
        return ("front",)
    if "right" in pictures and "left" in pictures:
        return SIDES
    return ("front", "back")
