"""The join's own maths: the straight neck cut, the bridge, the neck fit, the kept collar.

These moved here with the code from AssetFurnace's `tests/test_hero.py` (2026-11-28), unchanged but for the import:
they test `head_join`, which is AssetFurnace's `image_to_3dlab.hero` with this join on top.
"""
from __future__ import annotations

import numpy as np
import pytest
from PIL import Image

import head_join as hero


def test_drop_scraps_keeps_small_pieces_inside_the_neck_and_drops_flaps_outside():
    import trimesh

    from head_join import drop_scraps
    head = trimesh.creation.icosphere(subdivisions=3, radius=0.1)
    head.apply_translation([0, 0.4, 0])
    skin = trimesh.creation.cylinder(radius=0.03, height=0.06)
    skin.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    skin.apply_translation([0, 0.3, 0])
    flap = trimesh.creation.box(extents=[0.02, 0.02, 0.02])
    flap.apply_translation([0, 0.29, 0.08])
    out = drop_scraps(trimesh.util.concatenate([head, skin, flap]), 0.31, np.array([0.0, 0.0]), 0.045)
    assert len(out.faces) == len(head.faces) + len(skin.faces)
    out = drop_scraps(trimesh.util.concatenate([head, skin, flap]), 0.31)
    assert len(out.faces) == len(head.faces)


def test_neck_back_gap_measures_how_far_the_new_neck_stands_in_front_of_the_old_one():
    from head_join import neck_back_gap
    ys = np.linspace(0.30, 0.40, 161)
    old = np.array([[0.0, y, -0.04 if y < 0.35 else -0.03] for y in ys])          # old neck back, then skull
    new = np.array([[0.0, y, -0.025 if y < 0.35 else -0.03] for y in ys])         # new neck 1.5 cm forward
    assert neck_back_gap(new, old, 0.30, np.array([0.0, 0.0]), 0.04, 0.1) == pytest.approx(0.015, abs=1e-3)
    assert neck_back_gap(old, new, 0.30, np.array([0.0, 0.0]), 0.04, 0.1) == 0.0   # never slides forward


def test_clip_below_cuts_crossing_triangles_on_the_plane_and_keeps_the_rest():
    import trimesh

    from head_join import clip_below
    v = np.array([[0, 0, 0], [1, 0, 0], [0, 2, 0], [1, 2, 0]], float)
    f = np.array([[0, 1, 2], [1, 3, 2]])
    uv = v[:, :2] / 2
    m = trimesh.Trimesh(v, f, visual=trimesh.visual.TextureVisuals(uv=uv), process=False)
    out = clip_below(m, v[:, 1] >= 1.0, 1.0)
    assert out.vertices[:, 1].max() == 1.0                       # nothing above the plane, edge on it
    assert np.isclose(out.area, 1.0)                             # exactly the lower half of the 1 x 2 square
    assert np.allclose(out.visual.uv, out.vertices[:, :2] / 2)   # UVs follow the new points
    assert len(out.split(only_watertight=False)) == 1            # still one piece: new points are shared


def test_drop_scraps_treats_texture_seams_as_joined():
    import trimesh

    from head_join import drop_scraps
    head = trimesh.creation.icosphere(subdivisions=3, radius=0.1)
    head.apply_translation([0, 0.4, 0])
    neck = trimesh.creation.cylinder(radius=0.03, height=0.2, sections=100)   # 400 faces: kept whole, not halves
    neck.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))
    neck.apply_translation([0, 0.3, 0.0])
    # the neck's lower half as its own patch (own copies of the seam points), as a glTF export has it
    lower = neck.faces[neck.triangles_center[:, 1] < 0.3]
    upper = neck.faces[neck.triangles_center[:, 1] >= 0.3]
    split = trimesh.util.concatenate([trimesh.Trimesh(neck.vertices, upper, process=False),
                                      trimesh.Trimesh(neck.vertices, lower, process=False)])
    whole = trimesh.util.concatenate([head, split])
    assert len(drop_scraps(whole, 0.25).faces) == len(whole.faces)


def _tube(radius, bottom, top, ragged=None, sections=48, rings=40, seed=0):
    """An open tube round the y axis with UVs; RAGGED (lo, hi) drops half the triangles between those heights."""
    import trimesh
    angle = np.linspace(0, 2 * np.pi, sections, endpoint=False)
    ys = np.linspace(bottom, top, rings + 1)
    v = np.array([[radius * np.sin(a), y, radius * np.cos(a)] for y in ys for a in angle])
    uv = np.array([[a / (2 * np.pi), (y - bottom) / (top - bottom)] for y in ys for a in angle])
    f = []
    for r in range(rings):
        for k in range(sections):
            a, b = r * sections + k, r * sections + (k + 1) % sections
            f += [(a, b, a + sections), (b, b + sections, a + sections)]
    f = np.array(f)
    if ragged:
        mid = v[f][:, :, 1].mean(axis=1)
        torn = (mid > ragged[0]) & (mid < ragged[1]) & (np.random.default_rng(seed).random(len(f)) < 0.5)
        f = f[~torn]
    material = trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new("RGB", (8, 8), (200, 150, 120)))
    return trimesh.Trimesh(v, f, visual=trimesh.visual.TextureVisuals(uv=uv, material=material), process=False)


def _radius(mesh):
    return np.hypot(mesh.vertices[:, 0], mesh.vertices[:, 2])


def test_ring_reach_takes_the_neck_skin_not_a_collar_and_says_where_nothing_is():
    from head_join import ring_reach

    def square(half):
        c = np.array([[-half, -half], [half, -half], [half, half], [-half, half]], float)
        return np.stack([c, np.roll(c, -1, axis=0)], axis=1)

    walls = np.concatenate([square(0.9), square(1.0), square(1.5), square(1.6)])   # neck (two walls), collar
    assert ring_reach(walls, np.array([0.0, np.pi / 2])) == pytest.approx([1.0, 1.0])
    one_side = ring_reach(square(1.0)[:1], np.array([0.0, np.pi]))                  # the segment at z = -1 only
    assert np.isnan(one_side[0]) and one_side[1] == pytest.approx(1.0)
    ends = np.zeros((16, 2, 2))
    ends[4:8, :, 0] = 0.25                                                           # the skin's UVs
    reach, uv = ring_reach(walls, np.array([0.0]), ends)
    assert reach == pytest.approx([1.0]) and uv[0] == pytest.approx([0.25, 0.0])


def test_bridge_neck_cuts_both_ragged_necks_straight_and_closes_the_gap():
    from head_join import bridge_neck, bridge_ring, neck_centre
    body = _tube(0.040, 0.0, 0.32, ragged=(0.30, 0.33))
    head = _tube(0.035, 0.29, 0.50, ragged=(0.28, 0.31), seed=1)
    new_body, new_head, report = bridge_neck(body, head, cut=0.30, ring=0.04, head_height=0.2)
    low, high = report["body_at"], report["head_at"]
    assert 0.29 < low < 0.30 and 0.31 <= high < 0.32 and "skipped" not in report
    assert new_body.vertices[:, 1].max() == pytest.approx(low, abs=1e-4)             # the stump is gone, cut straight
    old = new_head.vertices[:len(new_head.vertices) - 4 * 72]
    assert old[:, 1].min() == pytest.approx(high, abs=1e-4)                          # so is the head's ragged edge
    axis = neck_centre(new_head, 0.2)
    for y in np.linspace(low + 1e-3, high - 1e-3, 5):                                # between them: a whole ring
        ring = bridge_ring(new_head, float(y), axis, 0.064, missing=0.0)
        assert ring is not None and 0.03 < ring.min() and ring.max() < 0.04          # inside both necks
    assert new_head.vertices[:, 1].min() < low                                       # tucked into the body
    assert len(new_head.visual.uv) == len(new_head.vertices)
    assert len(new_head.faces) == len(new_head.faces[(new_head.faces < len(new_head.vertices)).all(axis=1)])


def test_bridge_neck_leaves_a_collar_standing():
    import trimesh

    from head_join import bridge_neck
    neck = _tube(0.040, 0.0, 0.32, ragged=(0.30, 0.33))
    collar = _tube(0.060, 0.20, 0.33)
    body = trimesh.util.concatenate([neck, collar])
    head = _tube(0.035, 0.29, 0.50, ragged=(0.28, 0.31), seed=1)
    new_body, _, report = bridge_neck(body, head, cut=0.30, ring=0.04, head_height=0.2)
    assert "skipped" not in report
    above = new_body.vertices[new_body.vertices[:, 1] > report["body_at"] + 1e-4]
    assert len(above) and np.hypot(above[:, 0], above[:, 2]).min() > 0.055           # only the collar is left up there
    assert above[:, 1].max() == pytest.approx(0.33)


def test_bridge_neck_changes_nothing_when_there_is_no_seam_to_close():
    from head_join import bridge_neck, bridge_notes
    body = _tube(0.040, 0.0, 0.32, ragged=(0.30, 0.33))
    deep = _tube(0.035, 0.25, 0.50)                                                  # the head's neck runs into the body
    same_body, same_head, report = bridge_neck(body, deep, cut=0.30, ring=0.04, head_height=0.2)
    assert same_body is body and same_head is deep and report["expected"] and bridge_notes(report) == []
    torn = _tube(0.040, 0.0, 0.32, ragged=(0.0, 0.33))                               # no whole ring on the body
    head = _tube(0.035, 0.29, 0.50, ragged=(0.28, 0.31), seed=1)
    same_body, same_head, report = bridge_neck(torn, head, cut=0.30, ring=0.04, head_height=0.2)
    assert same_body is torn and same_head is head
    assert bridge_notes(report) == ["the neck seam was not bridged: the body's neck is not a whole ring under the cut"]


def test_bridge_notes_flags_a_tall_bridge_only():
    from head_join import bridge_notes
    assert bridge_notes(None) == [] and bridge_notes({"height_share": 0.05}) == []
    assert "tall" in bridge_notes({"height_share": 0.2})[0]


def _ring_at(mesh, height, axis=(0.0, 0.0)):
    from head_join import fit_angles, ring_reach, ring_segments
    return ring_reach(ring_segments(mesh, height, np.asarray(axis, float))[0], fit_angles())


def test_split_at_puts_a_ring_of_points_on_the_plane_and_keeps_the_shape():
    from head_join import split_at
    tube = _tube(0.04, 0.0, 0.1, rings=3)
    cut = split_at(tube, 0.05)
    on_plane = np.isclose(cut.vertices[:, 1], 0.05)
    assert on_plane.sum() == 96 and len(cut.visual.uv) == len(cut.vertices)   # one new point on every crossing edge
    assert cut.area == pytest.approx(tube.area)
    assert not ((cut.vertices[cut.faces][:, :, 1].max(axis=1) > 0.05 + 1e-9)
                & (cut.vertices[cut.faces][:, :, 1].min(axis=1) < 0.05 - 1e-9)).any()
    assert cut.visual.uv[on_plane][:, 1] == pytest.approx(0.5)
    assert split_at(tube, 0.5) is tube                                       # nothing crosses: nothing changes


def test_tint_paint_changes_only_the_triangles_that_have_a_tint():
    import trimesh

    from head_join import tint_paint
    v = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]], float)
    uv = np.array([[0, 0], [0.4, 0], [0, 0.4], [1, 1]], float)
    material = trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new("RGB", (64, 64), (100, 100, 100)))
    mesh = trimesh.Trimesh(v, [[0, 1, 2]], visual=trimesh.visual.TextureVisuals(uv=uv, material=material), process=False)
    tint = np.zeros((4, 3))
    tint[:3] = [0.2, 0.0, -0.1]
    out = np.asarray(tint_paint(mesh, tint))
    assert tuple(out[60, 3]) == (151, 100, 74)          # inside the triangle (v runs up the picture)
    assert tuple(out[5, 60]) == (100, 100, 100)         # far from it
    assert np.asarray(tint_paint(mesh, np.zeros((4, 3)))).tolist() == np.asarray(material.baseColorTexture).tolist()


def test_fit_neck_gives_a_slim_neck_the_body_s_shape_and_leaves_the_head_above_alone():
    from scipy.spatial import cKDTree

    from head_join import fit_neck, fit_notes
    body = _tube(0.040, 0.10, 0.30)
    head = _tube(0.032, 0.27, 0.50)
    head.vertices = head.vertices + [0.0, 0.0, 0.004]                  # slimmer, and standing further forward
    new_body, new_head, report = fit_neck(body, head, cut=0.30, ring=0.04, head_height=0.2, body_share=0.0)
    assert "skipped" not in report and fit_notes(report) == [] and report["collar_share"] == 0
    low, top = report["body_at"], report["top"]
    assert _ring_at(new_head, low + 1e-4) == pytest.approx(_ring_at(new_body, low - 1e-4), rel=0.02)   # one ring
    assert _ring_at(new_head, low + 1e-4).min() > 0.039
    assert top - report["head_at"] <= 0.12 * 0.2 + 1e-9
    far, _ = cKDTree(head.vertices).query(new_head.vertices[new_head.vertices[:, 1] > top])
    assert far.max() < 1e-12                                           # above the fit nothing moved
    tucked = new_head.vertices[new_head.vertices[:, 1] < low - 1e-6]
    assert len(tucked) and np.hypot(tucked[:, 0], tucked[:, 2]).max() <= 0.040 + 1e-9     # inside the body
    lowest = tucked[np.isclose(tucked[:, 1], tucked[:, 1].min())]
    assert np.hypot(lowest[:, 0], lowest[:, 2]).max() < 0.0396      # about 0.985 of it (BRIDGE_INSET), seen from the body's axis
    assert new_head.vertices[:, 1].min() == pytest.approx(low - 0.015 * 0.2)
    assert len(new_head.faces) < len(head.faces) + 400 and len(new_head.visual.uv) == len(new_head.vertices)


def test_fit_neck_pulls_a_neck_that_ends_too_high_down_onto_the_body():
    from head_join import fit_neck
    body = _tube(0.040, 0.10, 0.30)
    head = _tube(0.036, 0.30, 0.50, ragged=(0.30, 0.315))             # ragged, and whole only well above the body
    _, new_head, report = fit_neck(body, head, cut=0.30, ring=0.04, head_height=0.2, body_share=0.0)
    assert report["moved_down"] > 0.01
    low = report["body_at"]
    ring = _ring_at(new_head, low + 1e-4)
    assert not np.isnan(ring).any() and ring == pytest.approx(0.040, rel=0.02)   # no gap, no step
    assert new_head.vertices[:, 1].min() < low
    heights = np.sort(np.unique(np.round(new_head.vertices[:, 1], 6)))
    assert np.diff(heights).max() < 0.02                               # stretched, not torn


def test_fit_neck_leaves_cloth_and_torn_necks_alone():
    import trimesh

    from head_join import fit_neck, fit_notes
    head = _tube(0.032, 0.27, 0.50)
    collar = _tube(0.040, 0.10, 0.30)
    collar.visual.material = trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new("RGB", (8, 8), (120, 30, 30)))
    same_body, same_head, report = fit_neck(collar, head, cut=0.30, ring=0.04, head_height=0.2)
    assert same_body is collar and same_head is head and "collar" in report["skipped"] and fit_notes(report) == []
    torn = _tube(0.040, 0.10, 0.30, ragged=(0.20, 0.31))
    same_body, same_head, report = fit_neck(torn, head, cut=0.30, ring=0.04, head_height=0.2)
    assert same_body is torn and same_head is head
    assert fit_notes(report) == ["the new neck was not fitted to the body's: the body's neck is not a whole ring under the cut"]
    assert fit_notes(None) == []


def test_fit_neck_takes_the_body_s_skin_colour_at_the_edge_and_fades_it_out():
    import trimesh

    from head_join import fit_neck, sample_texture
    body = _tube(0.040, 0.10, 0.30)
    body.visual.material = trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new("RGB", (8, 8), (180, 135, 110)))
    head = _tube(0.036, 0.27, 0.50)
    head.visual.material = trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new("RGB", (256, 256), (200, 150, 120)))
    _, new_head, report = fit_neck(body, head, cut=0.30, ring=0.04, head_height=0.2, body_share=0.0)
    assert report["paint_matched"] and report["paint_change"] == pytest.approx(20 / 255, abs=0.01)
    picture = new_head.visual.material.baseColorTexture
    assert head.visual.material.baseColorTexture.getpixel((5, 5)) == (200, 150, 120)      # the head handed in keeps its paint
    v, uv = new_head.vertices, new_head.visual.uv
    edge = np.abs(v[:, 1] - report["body_at"]) < 1e-6
    high = v[:, 1] > report["top"] + 0.02
    assert sample_texture(picture, uv[edge]) * 255 == pytest.approx(np.tile([180, 135, 110], (edge.sum(), 1)), abs=3)
    assert sample_texture(picture, uv[high]) * 255 == pytest.approx(np.tile([200, 150, 120], (high.sum(), 1)), abs=1)


def test_stump_room_is_the_free_skin_between_the_edge_and_a_collar():
    import trimesh

    from head_join import fit_angles, stump_room
    bare = _tube(0.040, 0.10, 0.30)
    foot = np.full(len(fit_angles()), 0.040)
    assert stump_room(bare, 0.299, foot, np.zeros(2), 0.2) == pytest.approx(0.12 * 0.2 - 0.015 * 0.2, abs=0.002)
    collared = trimesh.util.concatenate([bare, _tube(0.060, 0.10, 0.285)])
    assert stump_room(collared, 0.299, foot, np.zeros(2), 0.2) == pytest.approx(0.299 - 0.285 - 0.015 * 0.2, abs=0.002)
    shirt = _tube(0.040, 0.10, 0.30, rings=20)                          # same shape, but cloth from 0.29 down
    picture = Image.new("RGB", (8, 200), (200, 150, 120))
    picture.paste((240, 240, 235), (0, 10, 8, 200))
    shirt.visual.material = trimesh.visual.material.PBRMaterial(baseColorTexture=picture)
    assert stump_room(shirt, 0.299, foot, np.zeros(2), 0.2).max() < 0.01


def test_fit_stump_shrinks_the_whole_neck_base_as_one_field_and_leaves_the_rest_alone():
    import trimesh

    from head_join import FIT_DEPTH, fit_angles, fit_stump
    skin, wall, collar, chest = (_tube(r, 0.10, 0.30) for r in (0.040, 0.038, 0.046, 0.100))
    body = trimesh.util.concatenate([skin, wall, collar, chest])
    rays = len(fit_angles())
    new_body, report = fit_stump(body, 0.30, np.full(rays, 0.040), np.full(rays, 0.036), 0.0, np.zeros(2), 0.2)
    assert report["rim"] == pytest.approx(0.036) and report["added_faces"] == 0
    assert len(new_body.vertices) == len(body.vertices) and np.array_equal(new_body.faces, body.faces)
    before, after = _radius(body), _radius(new_body)
    top = np.isclose(body.vertices[:, 1], 0.30)
    for radius in (0.040, 0.038, 0.046):                               # skin, inner wall and collar: one factor
        assert after[top & np.isclose(before, radius)] == pytest.approx(0.9 * radius)
    assert np.array_equal(new_body.vertices[before > 0.09], body.vertices[before > 0.09])          # the chest
    deep = body.vertices[:, 1] <= 0.30 - FIT_DEPTH * 0.2
    assert deep.any() and np.array_equal(new_body.vertices[deep], body.vertices[deep])
    assert report["lowest"] > 0.30 - FIT_DEPTH * 0.2 and report["cloth_move"] == pytest.approx(0.0046, abs=2e-4)
    order = np.argsort(body.vertices[np.isclose(before, 0.040), 1])
    column = after[np.isclose(before, 0.040)][order]
    assert (np.diff(column) <= 1e-12).all()                             # ever slimmer towards the edge, no dent
    assert (after[np.isclose(before, 0.038)] < after[np.isclose(before, 0.040)]).all()             # walls never cross
    same = fit_stump(body, 0.30, np.full(rays, 0.040), np.full(rays, 0.036), 0.0, np.zeros(2), 0.2, depth=0.0)[0]
    assert np.array_equal(same.vertices, body.vertices)


def test_fit_stump_grows_a_painted_strip_up_to_the_target_ring():
    from head_join import fit_angles, fit_stump
    body = _tube(0.040, 0.10, 0.30)
    rays = len(fit_angles())
    new_body, report = fit_stump(body, 0.30, np.full(rays, 0.040), np.full(rays, 0.036), 0.012, np.zeros(2), 0.2)
    assert report["edge"] == pytest.approx(0.312) and report["added_faces"] == 288
    assert _ring_at(new_body, 0.3119) == pytest.approx(0.036, rel=0.01)
    assert not np.isnan(_ring_at(new_body, 0.306)).any()
    assert len(new_body.visual.uv) == len(new_body.vertices)
    strip = new_body.visual.uv[len(new_body.vertices) - 4 * 72 * 2:]
    assert strip[:, 1].min() > 0.9                                      # painted from the skin right under the edge


def test_fit_neck_lets_the_body_grow_up_so_the_head_s_neck_stays_as_it_is():
    from head_join import fit_neck
    body = _tube(0.040, 0.10, 0.30)
    head = _tube(0.036, 0.30, 0.50, ragged=(0.30, 0.315))
    pulled = fit_neck(body, head, cut=0.30, ring=0.04, head_height=0.2, body_share=0.0)[2]
    new_body, new_head, report = fit_neck(body, head, cut=0.30, ring=0.04, head_height=0.2, body_share=1.0)
    assert pulled["moved_down"] > 0.01 and pulled["paint_stretch_front"] > 1.3
    assert report["moved_down"] == pytest.approx(0.0, abs=1e-9) and report["paint_stretch_front"] == pytest.approx(1.0)
    assert report["body"]["grown_up"] == pytest.approx(pulled["moved_down"]) and report["widest_move"] < 0.0005
    for y in np.linspace(report["body_at"] + 1e-4, report["seam_at"] - 1e-4, 5):
        assert not np.isnan(_ring_at(new_body, y)).any()                # the strip closes the gap
    assert _ring_at(new_head, report["seam_at"] + 1e-4) == pytest.approx(0.036, rel=0.02)
    assert _ring_at(new_body, report["seam_at"] - 1e-4) == pytest.approx(0.036, rel=0.02)


def test_seam_normals_gives_two_parts_one_set_of_normals_along_their_seam():
    from image_to_3dlab.pixal3d_native import smooth_normals

    from head_join import fit_seams, seam_normals
    lower, upper = _tube(0.040, 0.20, 0.30, rings=4), _tube(0.040, 0.30, 0.40, rings=4)
    upper.vertices[:, [0, 2]] *= (1 + 4 * (upper.vertices[:, 1] - 0.30))[:, None]      # a cone on a tube: a crease
    parts = [(m.vertices, smooth_normals(m.vertices, m.faces)) for m in (lower, upper)]
    at = [np.isclose(m.vertices[:, 1], 0.30) for m in (lower, upper)]
    assert np.abs(parts[0][1][at[0]] - parts[1][1][at[1]]).max() > 0.1
    new = seam_normals(parts, 0.30, [0.0, 0.0], 0.001)
    assert new[0][at[0]] == pytest.approx(new[1][at[1]], abs=1e-9)
    assert np.linalg.norm(new[0][at[0]], axis=1) == pytest.approx(1.0)
    assert np.array_equal(new[0][~at[0]], parts[0][1][~at[0]]) and np.array_equal(new[1][~at[1]], parts[1][1][~at[1]])
    inward = [(lower.vertices, -parts[0][1]), parts[1]]                 # an inner wall keeps its own normals
    assert np.array_equal(seam_normals(inward, 0.30, [0.0, 0.0], 0.001)[0], -parts[0][1])
    assert fit_seams({"skipped": "x"}, 0.2) == [] and fit_seams(None, 0.2) == []
    assert [s[0] for s in fit_seams({"seam_at": 0.31, "body_at": 0.30, "centre": [0, 0]}, 0.2)] == [0.30, 0.31]


def _half_collared_body():
    """A neck tube whose front half (a quarter turn either side of the front) is painted as red cloth."""
    import trimesh
    body = _tube(0.040, 0.10, 0.30)
    picture = Image.new("RGB", (256, 8), (120, 40, 35))
    picture.paste((200, 150, 120), (64, 0, 192, 8))
    body.visual.material = trimesh.visual.material.PBRMaterial(baseColorTexture=picture)
    return body


def test_fit_neck_fits_the_bare_part_of_a_ring_and_leaves_the_part_under_a_collar_alone():
    from scipy.spatial import cKDTree

    from head_join import fit_neck, fit_seams, ring_angle
    body, head = _half_collared_body(), _tube(0.036, 0.27, 0.50)
    new_body, new_head, report = fit_neck(body, head, cut=0.30, ring=0.04, head_height=0.2)
    assert "skipped" not in report and 0.45 < report["collar_share"] < 0.7
    assert report["cloth_rays"][0] == "." and "c" in report["cloth_rays"] and sum(report["covered"]) > 30
    turn = np.abs(np.degrees(_angles()))
    edge = _ring_at(new_body, report["body_at"] - 1e-4)
    assert edge[turn > 135] == pytest.approx(0.036, rel=0.02)           # the bare part comes in to the head's neck,
    assert edge[turn < 45] == pytest.approx(0.040, rel=0.005)           # the part under the collar stays
    under = np.abs(np.degrees(ring_angle(body.vertices, np.zeros(2)))) < 55
    far, _ = cKDTree(new_body.vertices).query(body.vertices[under])
    assert far.max() == 0                                               # the collar: every point where it was
    kept = np.abs(np.degrees(ring_angle(head.vertices, np.zeros(2)))) < 55
    far, _ = cKDTree(new_head.vertices).query(head.vertices[kept])
    assert far.max() == 0                                               # behind it the head keeps all it had
    bare = np.abs(np.degrees(ring_angle(new_head.vertices, np.zeros(2)))) > 135
    assert new_head.vertices[bare, 1].min() > 0.29                      # on the bare part it is cut and seated
    assert fit_seams(report, 0.2)[0][3] == report["covered"]
    whole = _tube(0.040, 0.10, 0.30)
    whole.visual.material = body.visual.material.copy()
    whole.visual.material.baseColorTexture = Image.new("RGB", (8, 8), (120, 40, 35))
    assert "collar" in fit_neck(whole, head, cut=0.30, ring=0.04, head_height=0.2)[2]["skipped"]


def test_fit_neck_calls_lit_skin_skin_and_only_another_hue_or_a_wide_ring_cloth():
    import trimesh

    from head_join import fit_neck
    head = _tube(0.036, 0.27, 0.50)                                     # skin (200, 150, 120)
    pale = _tube(0.040, 0.10, 0.30)
    pale.visual.material = trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new("RGB", (8, 8), (255, 205, 168)))
    assert fit_neck(pale, head, cut=0.30, ring=0.04, head_height=0.2)[2]["collar_share"] == 0      # brighter, same hue
    loose = _tube(0.046, 0.10, 0.30)
    loose.visual.material = pale.visual.material
    assert "collar" in fit_neck(loose, head, cut=0.30, ring=0.04, head_height=0.2)[2]["skipped"]   # far, and far wider


def test_fit_neck_can_match_the_paint_and_move_nothing():
    import trimesh

    from head_join import fit_neck, sample_texture
    body = _tube(0.040, 0.10, 0.30)
    body.visual.material = trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new("RGB", (8, 8), (180, 135, 110)))
    head = _tube(0.040, 0.27, 0.50)
    head.visual.material = trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new("RGB", (256, 256), (200, 150, 120)))
    same_body, new_head, report = fit_neck(body, head, cut=0.30, ring=0.04, head_height=0.2, shape=False)
    assert same_body is body and report["shape"] is False and report["paint_matched"] and report["moved_points"] == 0
    assert np.array_equal(new_head.vertices, head.vertices) and np.array_equal(new_head.faces, head.faces)
    picture = new_head.visual.material.baseColorTexture
    low = np.abs(head.vertices[:, 1] - 0.2985) < 0.002
    assert sample_texture(picture, head.visual.uv[low]) * 255 == pytest.approx(np.tile([180, 135, 110], (low.sum(), 1)), abs=3)
    high = head.vertices[:, 1] > report["top"] + 0.02
    assert sample_texture(picture, head.visual.uv[high]) * 255 == pytest.approx(np.tile([200, 150, 120], (high.sum(), 1)), abs=1)


def _angles():
    from head_join import fit_angles
    return fit_angles()


def test_neck_centre_goes_past_a_stalk_under_the_head():
    # pc_f01e (2026-11-13): the new head ended in a stalk a third of the neck wide, to one side. The fit and the
    # bridge took the neck's centre line from it and measured both necks from their edge.
    import trimesh

    neck = _tube(0.05, 0.0, 0.2)
    stalk = _tube(0.012, -0.03, 0.0)
    stalk.apply_translation([-0.03, 0.0, 0.0])
    head = trimesh.util.concatenate([neck, stalk])
    off = hero.neck_centre(head, 0.2)
    assert off[0] < -0.02                                    # the old answer: the stalk's own middle
    assert np.allclose(hero.neck_centre(head, 0.2, ring=0.05), [0.0, 0.0], atol=0.004)
    # A head whose lowest band is its neck gives the same centre either way.
    assert np.allclose(hero.neck_centre(neck, 0.2, ring=0.05), hero.neck_centre(neck, 0.2))


def test_cloth_paint_tells_cloth_from_shaded_skin():
    skin = np.array([0.80, 0.55, 0.40])
    paint = np.array([[0.80, 0.55, 0.40],      # skin
                      [0.45, 0.31, 0.23],      # the same skin in shadow, or a beard: darker, same hue
                      [0.17, 0.20, 0.28],      # a navy collar
                      [0.90, 0.90, 0.90]])     # a pale rim
    assert hero.cloth_paint(paint, skin).tolist() == [False, False, True, True]


def test_drop_low_pieces_drops_what_came_free_under_the_rim_only():
    import trimesh

    head = _tube(0.05, 0.0, 0.3)
    low = _tube(0.01, 0.0, 0.04)
    low.apply_translation([0.2, 0.0, 0.0])
    high = _tube(0.01, 0.2, 0.25)
    high.apply_translation([0.2, 0.0, 0.0])
    kept = hero.drop_low_pieces(trimesh.util.concatenate([head, low, high]), 0.1)
    assert len(kept.faces) == len(head.faces) + len(high.faces)
    assert len(hero.drop_low_pieces(head, 0.1).faces) == len(head.faces)


def test_skin_middle_is_the_middle_of_the_neck_not_where_the_graft_looked_from():
    # pc_m03d (2026-11-13): the collar split measured round a point a centimetre to one side of the neck, so one
    # side of the new neck counted as outside the collar and the old skin kept as a liner stood in its opening.
    neck = _tube(0.05, 0.0, 0.02)
    neck.apply_translation([0.011, 0.0, -0.006])
    assert np.allclose(hero.skin_middle(neck.vertices), [0.011, -0.006], atol=0.002)
    assert hero.skin_middle(neck.vertices[:5]) is None


def test_stops_short_only_where_the_new_skin_ends_above_the_cut():
    # The old skin stays as a liner where the new head ends above the cut, and nowhere else.
    rays = np.repeat(np.arange(hero.OWN_RAYS), 6)
    heights = np.tile(np.linspace(0.0, 0.1, 6), hero.OWN_RAYS)
    back = rays < hero.OWN_RAYS // 2
    heights[back] += 0.05                       # behind, the head's copy of the collar went: its skin ends higher
    bare = rays == hero.OWN_RAYS - 1            # one direction with no skin at all
    short = hero.stops_short(heights[~bare], rays[~bare], 0.02)
    assert short[:hero.OWN_RAYS // 2].all()
    assert not short[hero.OWN_RAYS // 2:-1].any()
    assert short[-1]


def test_end_straight_cuts_the_head_along_one_height():
    head = _tube(0.05, -0.04, 0.2)
    cut = hero.end_straight(head, 0.013)
    assert np.isclose(cut.vertices[:, 1].min(), 0.013)
    assert np.isclose(cut.vertices[:, 1].max(), 0.2)
    ring = cut.vertices[np.isclose(cut.vertices[:, 1], 0.013)]
    assert np.allclose(np.hypot(ring[:, 0], ring[:, 2]), 0.05, atol=0.003)      # the shape did not change


def test_tint_paint_toward_a_colour_covers_what_was_painted_there():
    import trimesh

    from head_join import tint_paint
    v = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]], float)
    uv = np.array([[0, 0], [0.4, 0], [0, 0.4], [1, 1]], float)
    material = trimesh.visual.material.PBRMaterial(baseColorTexture=Image.new("RGB", (64, 64), (250, 250, 250)))
    mesh = trimesh.Trimesh(v, [[0, 1, 2]], visual=trimesh.visual.TextureVisuals(uv=uv, material=material), process=False)
    share = np.zeros((4, 3))
    share[:3] = 1.0
    out = np.asarray(tint_paint(mesh, share, toward=np.array([0.6, 0.2, 0.2])))
    assert tuple(out[60, 3]) == (153, 51, 51)           # the colour itself, not the pale paint plus a change
    assert tuple(out[5, 60]) == (250, 250, 250)


def test_close_limits_only_for_cloth_near_the_skin_in_colour():
    from head_join import FIT_CLOTH, FIT_HUE, close_limits, cloth_paint
    skin, rust = np.array([0.51, 0.33, 0.24]), np.array([0.58, 0.27, 0.22])     # pc_f04b
    assert close_limits(skin, np.array([0.17, 0.23, 0.30])) is None             # blue on skin: the usual limits do
    assert close_limits(skin, skin + 0.01) is None                              # bare skin under the cut
    limits = close_limits(skin, rust)
    assert limits is not None and limits[0] < FIT_CLOTH and limits[1] < FIT_HUE
    shaded = skin * 0.8
    paint = np.stack([rust, skin, shaded])
    assert cloth_paint(paint, skin).tolist() == [False, False, False]
    assert cloth_paint(paint, skin, limits).tolist() == [True, False, False]


def test_walled_in_finds_the_patch_shut_in_under_the_top():
    from head_join import walled_in
    # Two strips of loose points: one stays under the top, one runs on up past it.
    heights = np.array([0.0, 0.0, 0.1, 0.1, 0.0, 0.0, 0.5, 0.5, 0.0])
    faces = np.array([[0, 1, 2], [1, 3, 2], [4, 5, 6], [5, 7, 6]])
    loose = np.array([True] * 8 + [False])
    assert walled_in(faces, np.arange(9), loose, heights, 0.3).tolist() == [True] * 4 + [False] * 5


def test_graft_refuses_an_unknown_part_to_leave_out():
    from head_join import OWN_PARTS, graft
    with pytest.raises(ValueError, match="hat"):
        graft(None, None, None, None, None, None, None, None, keep_collar=True, keep_collar_without=("hat",))
    assert set(OWN_PARTS) == {"cap", "close", "liner", "patch"}


def test_own_notes_say_what_to_leave_out_next():
    from head_join import own_notes
    assert own_notes(None) == []
    assert own_notes({"skipped": "the body has no collar above the cut", "expected": True}) == []
    plain = {"close_colours": False, "repainted_points": 0, "cap_faces": 144}
    assert own_notes(plain) == []
    notes = own_notes({"close_colours": True, "repainted_points": 5, "cap_faces": 0})
    assert len(notes) == 3 and '"close"' in notes[0] and '"patch"' in notes[1] and "cap" in notes[2]
    assert own_notes({**plain, "cap_faces": 0, "without": ["cap"]}) == []      # left out on purpose: nothing to say


def test_cap_cut_closes_the_gap_between_a_slim_neck_and_a_wide_one():
    import trimesh

    def tube(radius):
        mesh = trimesh.creation.cylinder(radius=radius, height=0.2, sections=48, cap=False)
        mesh.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))   # its length along y
        mesh.visual = trimesh.visual.TextureVisuals(uv=np.zeros((len(mesh.vertices), 2)))
        return mesh

    body, head = tube(0.05), tube(0.03)
    capped, faces = hero.cap_cut(body, head, 0.0, np.zeros(2), 0.2, 0.002)
    new = capped.vertices[len(head.vertices):]
    assert faces == 2 * hero.BRIDGE_RAYS == len(capped.faces) - len(head.faces)
    assert len(capped.visual.uv) == len(capped.vertices)
    far = np.hypot(new[:, 0], new[:, 2])
    assert far.max() == pytest.approx(hero.BRIDGE_INSET * 0.05, rel=0.02)      # out to the wider neck, just inside it
    assert sorted(set(np.round(new[:, 1], 6))) == [-0.001, 0.001]              # two sheets, a hair apart
    normals = capped.face_normals[len(head.faces):]
    assert (normals[:faces // 2, 1] > 0.99).all() and (normals[faces // 2:, 1] < -0.99).all()
    # no wider than the reach, and nothing where neither neck is
    assert np.hypot(*hero.cap_cut(body, head, 0.0, np.zeros(2), 0.04, 0.002)[0].vertices[len(head.vertices):][:, [0, 2]].T).max() < 0.04
    assert hero.cap_cut(body, head, 0.5, np.zeros(2), 0.2, 0.002)[1] == 0


def _rimmed_tube(rim):
    """A skin-coloured tube 1 high whose back, low and high (either way up the texture is read), is painted RIM."""
    tube = _tube(0.05, 0.0, 1.0, sections=60, rings=50)
    image = Image.new("RGB", (64, 64), (200, 150, 120))
    for x in range(19, 45):          # u 0.3..0.7: the back (u 0 is the front, +z)
        for y in [*range(4), *range(60, 64)]:
            image.putpixel((x, y), rim)
    tube.visual.material.baseColorTexture = image
    return tube


def test_drop_cloth_rim_drops_a_pale_collar_copy_at_the_back_and_keeps_the_front():
    tube = _rimmed_tube((228, 228, 213))      # zz_afstock_bald's cream collar: passes the hue test, not the grey one
    trimmed, report = hero.drop_cloth_rim(tube, 0.0, 1.0)
    assert report["dropped_faces"] > 0 and len(trimmed.faces) < len(tube.faces)
    gone = np.setdiff1d(np.round(tube.triangles_center, 6).view([("", float)] * 3),
                        np.round(trimmed.triangles_center, 6).view([("", float)] * 3))
    centres = np.array(gone.tolist())
    assert (centres[:, 1] < hero.TRIM_BAND).all()                 # only low on the neck
    assert (centres[:, 2] < 0).all()                              # only at the back
    assert np.isclose(trimmed.vertices[:, 1].max(), 1.0)          # the top is untouched


def test_drop_cloth_rim_leaves_plain_skin_alone():
    tube = _rimmed_tube((200, 150, 120))
    trimmed, report = hero.drop_cloth_rim(tube, 0.0, 1.0)
    assert report["dropped_faces"] == 0 and len(trimmed.faces) == len(tube.faces)
