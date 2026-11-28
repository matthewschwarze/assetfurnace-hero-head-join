"""The head cropped alike out of every picture: same model height, centred on the head as each view sees it."""
from __future__ import annotations

import numpy as np
from image_to_3dlab import hero

import head_views as hv


def _figure():
    """A box body with a smaller box head on top, the head pushed forward (+z) and to the figure's left (+x)."""
    rng = np.random.default_rng(0)
    body = rng.uniform([-0.3, 0.0, -0.15], [0.3, 1.5, 0.15], (4000, 3))
    head = rng.uniform([-0.08, 1.5, -0.05], [0.12, 1.8, 0.15], (1000, 3))
    vertices = np.vstack([body, head])
    return vertices, np.r_[np.zeros(len(body), bool), np.ones(len(head), bool)]


def _picture_box(vertices, side, size=1000):
    """Where a picture of SIDE would show the figure: its height fills 900 of SIZE px, centred."""
    turned = hv.view_vertices(vertices, side)
    lo, hi = turned.min(axis=0), turned.max(axis=0)
    scale = 900 / (hi[1] - lo[1])
    w = (hi[0] - lo[0]) * scale
    return (int(500 - w / 2), int(500 + w / 2), 50, 950)


def test_every_view_crops_the_same_height_of_the_model_round_its_head():
    vertices, head = _figure()
    boxes = {side: _picture_box(vertices, side) for side in hv.SIDES}
    sizes = dict.fromkeys(hv.SIDES, (1000, 1000))
    px, py = hero.project(vertices[head], hero.frame(vertices, boxes["front"]))
    front = hero.crop_box(px, py, 1000, 1000)
    crops = hv.view_crops(vertices, head, boxes, sizes, front)
    assert crops["front"] == front
    for side in hv.SIDES:
        x0, y0, x1, _y1 = crops[side]
        assert abs((x1 - x0) - (front[2] - front[0])) <= 1 and abs(y0 - front[1]) <= 1, side
        # centred across on the head as this view sees it
        hx, _ = hero.project(hv.view_vertices(vertices, side)[head],
                             hero.frame(hv.view_vertices(vertices, side), boxes[side]))
        assert abs((x0 + x1) / 2 - (hx.min() + hx.max()) / 2) <= 1, side
    # the head sits to the figure's left (+x): right of centre from the front, left of centre from behind;
    # and it leans forward (+z): right of centre from the right side, left of centre from the left side
    centre = {side: (crops[side][0] + crops[side][2]) / 2 for side in hv.SIDES}
    assert centre["back"] < 500 < centre["front"]
    assert centre["left"] < 500 < centre["right"]


def test_the_head_is_built_from_front_back_or_all_four():
    assert hv.sides_of({"front": 1}) == ("front",)
    assert hv.sides_of({"front": 1, "back": 1}) == ("front", "back")
    assert hv.sides_of({"front": 1, "back": 1, "right": 1}) == ("front", "back")
    assert hv.sides_of({"front": 1, "back": 1, "right": 1, "left": 1}) == hv.SIDES
