"""Redo only the head join of a finished hero run, with other join options: a quick look (CPU, about 30 s).

    python rejoin.py RUN_FOLDER OUT.glb REPORT.json [join flags, as wilds_route.py takes them]

A hero run folder keeps all the join needs: the body (`body.glb`), its throwaway rig (`measure_rig.glb`), the head
(`head_baked.glb`), the two cut-outs and the crop (`graft.json`). This joins them again as the route does at its
graft step and writes the two parts (Body, Head) with their own paint: no single texture, no compression, no
check renders. It is the join to look at, not the file to ship; to keep the options, run the whole route again
(or `tools/lab char face NAME --regraft` with the options this prints) and it does the rest.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import afroot

afroot.use_install()

INPUTS = ("body.glb", "measure_rig.glb", "head_baked.glb", "picture_cutout.png", "head_crop_cutout.png", "graft.json")


def missing(run: Path) -> list[str]:
    return [name for name in INPUTS if not (run / name).is_file()]


def join_parser() -> argparse.ArgumentParser:
    """The route's join flags (see `wilds_route.py`); one this does not know stops the run."""
    p = argparse.ArgumentParser(prog="rejoin", description=__doc__.splitlines()[0])
    p.add_argument("run", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("report", type=Path)
    p.add_argument("--cut-at", default=None)
    p.add_argument("--liner", type=float, default=None)
    p.add_argument("--skull-fit", action="store_true")
    p.add_argument("--neck-bridge", action="store_true")
    p.add_argument("--neck-fit", action="store_true")
    p.add_argument("--neck-fit-body", type=float, default=None)
    p.add_argument("--neck-fit-paint-only", action="store_true")
    p.add_argument("--neck-fit-depth", type=float, default=None)
    p.add_argument("--keep-collar", action="store_true")
    p.add_argument("--keep-collar-without", default="")
    return p


def graft_kwargs(a: argparse.Namespace) -> dict:
    """The parsed flags as `wilds_hero.graft`'s keyword arguments, as `wilds_route.main` hands them over."""
    out = {"skull_fit": a.skull_fit, "neck_bridge": a.neck_bridge, "neck_fit": a.neck_fit, "neck_fit_body": a.neck_fit_body,
               "neck_fit_depth": a.neck_fit_depth, "neck_fit_shape": not a.neck_fit_paint_only, "keep_collar": a.keep_collar,
               "keep_collar_without": tuple(part for part in a.keep_collar_without.split(",") if part),
               "cut_at": a.cut_at if a.cut_at in (None, "neck") else float(a.cut_at)}
    if a.liner is not None:
        out["liner"] = a.liner
    return out


def rejoin(run: Path, out: Path, report_path: Path, kwargs: dict) -> dict:
    import trimesh
    from image_to_3dlab.pixal3d_native import smooth_normals

    import wilds_hero as hero

    body = trimesh.load(run / "body.glb", force="mesh", process=False)
    positions, joints = hero.skinned_vertices((run / "measure_rig.glb").read_bytes())
    bone = hero.regions(body.vertices, positions, joints)
    cut = hero.load_picture(run / "picture_cutout.png")
    crop_pic = hero.load_picture(run / "head_crop_cutout.png")
    crop = tuple(json.loads((run / "graft.json").read_text())["crop"])
    head = trimesh.load(run / "head_baked.glb", force="mesh", process=False)
    part_body, part_head, report = hero.graft(body, head, hero.picture_box(cut), hero.picture_box(crop_pic), crop,
                                              crop_pic.width, bone, (cut.height, cut.width), **kwargs)
    report["notes"] = (hero.fit_notes(report.get("neck_fit")) + hero.bridge_notes(report.get("neck_bridge"))
                       + hero.own_notes(report.get("own_collar")))
    normals = [smooth_normals(part.vertices, part.faces) for part in (part_body, part_head)]
    fit = report.get("neck_fit")
    for seam in hero.fit_seams(fit, (fit or {}).get("head_height", 0.0)):
        normals = hero.seam_normals(list(zip((part_body.vertices, part_head.vertices), normals)), *seam)
    scene = trimesh.Scene()
    for name, part, normal in (("Body", part_body, normals[0]), ("Head", part_head, normals[1])):
        part.vertex_normals = normal
        scene.add_geometry(part, node_name=name)
    out.parent.mkdir(parents=True, exist_ok=True)
    scene.export(out, include_normals=True)
    report_path.write_text(json.dumps({"crop": list(crop), **report}, indent=1, default=str))
    return report


def main(argv: list[str]) -> int:
    a = join_parser().parse_args(argv)
    run = a.run.resolve()
    gone = missing(run)
    if gone:
        print(f"hero-head-join: {run} is not a finished hero run (missing {', '.join(gone)})", flush=True)
        return 2
    report = rejoin(run, a.out, a.report, graft_kwargs(a))
    print(f"hero-head-join: joined again, {a.out.name}; scale to the old head {report.get('scale_to_real_head')}", flush=True)
    for note in report["notes"]:
        print(f"check: {note}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
