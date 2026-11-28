"""Build a hero character with this add-on's head join: AssetFurnace's hero route, a different join.

    python head_route.py picture.png --out RUN --body BODY.glb --body-views BODY.svviews ... [join options]

Same steps, files and flags as AssetFurnace's `scripts/hero_route.py` (see its docstring), with these on top:
`--liner`, `--skull-fit`, `--neck-bridge`, `--neck-fit` (+ `--neck-fit-body`, `--neck-fit-depth`,
`--neck-fit-paint-only`), `--keep-collar` (+ `--keep-collar-without`) and `--head-steps`. Only `main` (the flags and
the graft call) and `head_command` live here; the rest is AssetFurnace's module, used as it is.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path

import afroot

afroot.use_install()

# AssetFurnace's scripts/hero_route.py (on the path since the line above) as it is: all of it for whoever imports
# this module in its place (`tools/af_wig.py` uses `Run`, `head_cleanup`, ...), and by name the parts `main` uses.
from hero_route import *
from hero_route import (
    BLENDER,
    BODY_FACES,
    GENERATE,
    HEAD_FACES,
    LICENCES,
    NO_DUMP,
    NO_DUMP_BUILD,
    PYTHON,
    REPO,
    SEED,
    UPSCALE,
    Run,
    body_problem,
    compress_command,
    finish,
    finish_head,
    measure_rig,
    missing_parts,
    needed_parts,
    run_record_path,
    stage,
)


def head_command(picture: Path, out: Path, seed: int, steps: int | None = None,
                 views: dict[str, Path] | None = None) -> list:
    """The command that builds the head on its own from its crop. STEPS None leaves the engine's default
    (its fast setting); the face is the point of a hero, and more steps bring it closer to the picture
    for a few minutes more. VIEWS are the other crops ("back", and "right" with "left"): the head is then
    built from them too, as the body was. From four, Pixel Match stays on (a four-view build turns it off by
    default, and the face came out grey) and the sides paint only what a drawn side can't get wrong."""
    views = views or {}
    extra = [arg for side in ("back", "right", "left") if side in views for arg in (f"--{side}", views[side])]
    if "right" in views:
        extra += ["--pixel-match", "--sides-paint", "safe"]
    return [PYTHON, "-u", GENERATE, picture, out, "--seed", str(seed),
            *(["--steps", str(steps)] if steps else []), *extra]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("picture", type=Path)
    parser.add_argument("--back", type=Path, default=None, help="a back view of the same picture")
    parser.add_argument("--right", type=Path, default=None,
                        help="the subject's right side, with --left and --back (a four-view body)")
    parser.add_argument("--left", type=Path, default=None, help="the subject's left side, with --right")
    parser.add_argument("--head-views", choices=("front", "four", "all"), default="front",
                        help="front (default): the head is built from the front crop alone, as AssetFurnace's route. "
                             "four (in test): a four-view body's head from all four pictures, cropped alike; the "
                             "shape came out right, the paint did not (a smeared back of the head on zz_join_bald, a "
                             "doubled nose and mouth on zz_goddess4v, 2026-11-28). all: from front + back too (they say nothing about depth: the head came "
                             "out stretched, a test only)")
    parser.add_argument("--auto-collar", action="store_true",
                        help="join again with --keep-collar when the body's collar stands well above the cut "
                             "(a tenth of the head's height or more)")
    parser.add_argument("--out", type=Path, default=None, help="run folder (default output/hero/<picture>)")
    parser.add_argument("--body-faces", type=int, default=BODY_FACES)
    parser.add_argument("--head-faces", type=int, default=HEAD_FACES)
    parser.add_argument("--match-paint", action="store_true",
                        help="also move the head's paint to the body's level (metal and roughness always are)")
    parser.add_argument("--cut-at", default=None,
                        help="swap only the head above this height (model units), or 'neck' to find it; "
                             "default swaps the whole head region")
    parser.add_argument("--liner", type=float, default=None,
                        help="keep the back of the old head under the new one, shrunk this much; 0 drops it "
                             "(no second pair of ears, but any gap the new head leaves shows)")
    parser.add_argument("--skull-fit", action="store_true",
                        help="after the line-up, fit the skulls with scale: a head built a few percent too big "
                             "otherwise sits low and forward at the chin")
    parser.add_argument("--neck-bridge", action="store_true",
                        help="with --cut-at neck on a bare neck or tight collar: cut both necks straight and "
                             "close the seam between them with a strip of triangles (an open neckline shows it)")
    parser.add_argument("--neck-fit", action="store_true",
                        help="with --cut-at neck on a bare neck or tight collar: give the new head's neck the "
                             "body's shape where they meet (no step round the neck). Only the neck under the jaw "
                             "changes shape. With --neck-bridge too, the bridge is used only when the fit cannot be")
    parser.add_argument("--neck-fit-body", type=float, default=None,
                        help="with --neck-fit: the share (0 to 1) of the difference the body's neck stump takes, "
                             "leaning and growing towards the head; the head's neck moves for the rest "
                             "(default: hero.FIT_BODY)")
    parser.add_argument("--neck-fit-paint-only", action="store_true",
                        help="with --neck-fit: move nothing; only bring the head's neck paint to the body's at the "
                             "seam and share the light across it (for two necks that already agree in shape)")
    parser.add_argument("--neck-fit-depth", type=float, default=None,
                        help="with --neck-fit: how far under the cut the base of the body's neck (collar included) "
                             "changes shape, as a share of the head's height (default: hero.FIT_DEPTH)")
    parser.add_argument("--keep-collar", action="store_true",
                        help="with --cut-at neck where the cut under the jaw sits inside a stand collar: the body "
                             "keeps all of its collar and the new head loses its own copy of it (told apart by "
                             "paint: cloth against the face's skin)")
    parser.add_argument("--keep-collar-without", default="",
                        help="with --keep-collar: leave parts of it out, comma-separated, for the one model a part "
                             "spoils: cap (the cap over the cut between the necks), close (narrower limits for a "
                             "collar close to the skin in colour), patch (skin-coloured paint on the collar kept "
                             "and repainted), liner (the old nape kept behind the collar)")
    parser.add_argument("--trim-cloth", action="store_true",
                        help="with --cut-at neck under the jaw (no collar kept): the new head loses the copy of the "
                             "collar round its lower edge (cloth-coloured paint just over the cut, white or pink "
                             "scraps at the nape); the neck bridge or fit closes what opens")
    parser.add_argument("--head-steps", type=int, default=None,
                        help="sampling steps for the head's own build (1 to 50; default: the engine's fast "
                             "setting). More steps follow the picture's face more closely and take longer")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--body", type=Path, default=None,
                        help="an existing Pixal3D model of the picture, used as the body instead of building one")
    parser.add_argument("--body-views", type=Path, default=None, help="that model's cameras (its .svviews folder)")
    parser.add_argument("--body-dump", type=Path, default=None, help="that model's clean-up dump (.post.bin)")
    parser.add_argument("--body-record", type=Path, default=None, help="that model's run record, for provenance")
    parser.add_argument("--texture-size", type=int, default=2048,
                        help="the game budget: longest side of every texture (colour, "
                             "metallic-roughness, normal) in the final squeeze")
    parser.add_argument(
        "--drop-surface-maps", action="store_true",
        help="leave the joined model flat and matte: no normal or metallic-roughness map",
    )
    parser.add_argument("--result", type=Path, default=None, help="also copy the finished GLB here")
    args = parser.parse_args()

    missing = missing_parts(needed_parts())
    if missing:
        print("[hero] cannot start, not installed: " + "; ".join(missing)
              + ". Install them from the Setup page (nothing was downloaded).", file=sys.stderr)
        return 2
    import pixal3d_generate

    if not pixal3d_generate.dump_supported():
        print(f"[hero] {NO_DUMP_BUILD}", file=sys.stderr)
        return 2
    problem = pixal3d_generate.steps_problem(args.head_steps)     # now, not after the body is built
    if problem:
        print(f"[hero] --head-steps: {problem}", file=sys.stderr)
        return 2
    problem = body_problem(args.body, args.body_views, args.body_dump)
    if problem:
        print(f"[hero] {problem}", file=sys.stderr)
        return 2

    import numpy as np
    import trimesh
    from image_to_3dlab import matte
    from image_to_3dlab.pixal3d_native import smooth_normals
    from image_to_3dlab.provenance import (
        set_glb_generator,
        sha256_file,
        write_provenance,
    )
    from PIL import Image

    import head_join as hero

    out = (args.out or REPO / "output" / "hero" / args.picture.stem[:60]).resolve()
    run = Run(out)
    run.say(f"hero route: {args.picture} -> {out}")
    picture = out / "picture.png"
    if not picture.exists():
        shutil.copy(args.picture, picture)
    back = None
    if args.back:
        back = out / "back.png"
        if not back.exists():
            shutil.copy(args.back, back)
    if (args.right is None) != (args.left is None) or (args.right is not None and args.back is None):
        print("[hero] side pictures come as a pair, --right and --left, and with --back", file=sys.stderr)
        return 2
    others = {"back": back} if back else {}
    for side in ("right", "left"):
        if getattr(args, side):
            others[side] = out / f"{side}.png"
            if not others[side].exists():
                shutil.copy(getattr(args, side), others[side])
    if args.head_views == "front" or (args.head_views == "four" and "right" not in others):
        # Front + back alone say nothing about depth: a head built from them came out half as long again front to
        # back (zz_join_bald, 2026-11-28). Only the sides pin the depth down, so without them the head is built from
        # the front crop, as AssetFurnace's route does.
        others = {}
    cutout = out / "picture_cutout.png"
    if run.step("cut-out", cutout):
        image, used = matte.cut_out(Image.open(picture).convert("RGB"))
        image.save(cutout)
        run.say(f"cut out with {used}")

    # 1. body
    body_raw = out / "body_raw.glb"
    stage(run, "body", "Building the body" if not args.body else "Finishing the body")
    if args.body and not body_raw.exists():
        # The studio's own 3D model of this picture: no second Pixal3D run for the body.
        shutil.copytree(args.body_views, body_raw.with_suffix(".svviews"), dirs_exist_ok=True)
        if args.body_dump and args.body_dump.is_file():
            shutil.copy(args.body_dump, body_raw.with_suffix(".post.bin"))
        if args.body_record and args.body_record.is_file():
            # Keep the name it came with: a new run's record is .provenance.json, an old one's .json.
            suffix = ".provenance.json" if args.body_record.name.endswith(".provenance.json") else ".json"
            shutil.copy(args.body_record, body_raw.with_suffix(suffix))
        shutil.copy(args.body, body_raw)
        run.say(f"body: using {args.body}")
    if run.step("body: Pixal3D", body_raw):
        run.run([PYTHON, "-u", GENERATE, picture, body_raw, "--seed", str(args.seed),
                 *(["--back", back] if back else [])])
    body = out / "body.glb"
    if run.step(f"body: Finish {args.body_faces} + Pixel Match", body):
        dump = body_raw.with_suffix(".post.bin")
        if not dump.is_file():
            raise SystemExit(f"[hero] {NO_DUMP}")
        finish(run, body_raw, picture, body_raw.with_suffix(".svviews"), body, args.body_faces, dump)

    # 2. measure
    stage(run, "measure", "Finding the head")
    rig = out / "measure_rig.glb"
    if run.step("measure: throwaway rig", rig):
        measure_rig(run, body, rig)

    # 3. crop
    stage(run, "crop", "Cropping and upscaling the head")
    body_mesh = trimesh.load(body, force="mesh", process=False)
    positions, joints = hero.skinned_vertices(rig.read_bytes())
    bone = hero.regions(body_mesh.vertices, positions, joints)
    picked = hero.head_bones(bone, body_mesh.vertices[:, 1])
    cut = hero.load_picture(cutout)
    full_box = hero.picture_box(cut)
    px, py = hero.project(body_mesh.vertices[np.isin(bone, picked)], hero.frame(body_mesh.vertices, full_box))
    crop = hero.crop_box(px, py, cut.width, cut.height)
    run.say(f"head bones {picked}, crop box {crop} ({crop[2] - crop[0]} px)")
    if crop[2] - crop[0] < 48:
        run.flag(f"the head is only {crop[2] - crop[0]} px wide in the picture: the crop holds little detail")
    crop_raw, crop_up = out / "head_crop_raw.png", out / "head_crop.png"
    if run.step("crop + Real-ESRGAN", crop_up):
        Image.open(picture).convert("RGB").crop(crop).save(crop_raw)
        run.run([PYTHON, UPSCALE, crop_raw, crop_up, "--size", "1024"])
    crop_cutout = out / "head_crop_cutout.png"
    if run.step("crop cut-out", crop_cutout):
        matte.cut_out(Image.open(crop_up).convert("RGB"))[0].save(crop_cutout)
    head_picture, head_cutout, head_crop = crop_up, crop_cutout, crop
    head_views = {}
    if others and not (out / "head_raw.glb").exists():   # a head already built (a re-join) needs no more crops
        import head_views as hv

        boxes, sizes = {"front": full_box}, {}
        for side, path in others.items():
            side_cut = out / f"{side}_cutout.png"
            if run.step(f"cut-out ({side})", side_cut):
                matte.cut_out(Image.open(path).convert("RGB"))[0].save(side_cut)
            side_pic = hero.load_picture(side_cut)
            boxes[side], sizes[side] = hero.picture_box(side_pic), (side_pic.width, side_pic.height)
        crops = hv.view_crops(body_mesh.vertices, np.isin(bone, picked), boxes, sizes, crop)
        for side, path in others.items():
            side_up = out / f"head_crop_{side}.png"
            if run.step(f"crop + Real-ESRGAN ({side})", side_up):
                side_raw = out / f"head_crop_{side}_raw.png"
                Image.open(path).convert("RGB").crop(crops[side]).save(side_raw)
                run.run([PYTHON, UPSCALE, side_raw, side_up, "--size", "1024"])
            head_views[side] = side_up
        run.say(f"head from {1 + len(head_views)} pictures, crops {crops}")

    # 4. head
    stage(run, "head", "Building the head on its own (the long step)")
    head_raw = out / "head_raw.glb"
    if run.step("head: Pixal3D on the crop", head_raw):
        run.run(head_command(head_picture, head_raw, args.seed, args.head_steps, head_views))
    head = out / "head.glb"
    finish_head(run, head_raw, head_picture, out / "head_clean.glb", head, args.head_faces)

    head_baked = out / "head_baked.glb"
    if run.step("head: bake normal map from the raw head", head_baked):
        # The body's Finish bakes one; a head without would light differently next to it.
        # Finish skips the bake for a kept mesh, so run its bake step directly.
        import retopo_repaint

        weights = head.with_suffix(".steps") / "3_photo_weights.png"
        fade = (retopo_repaint.normal_fade_mask(weights, 2048, out / "head_photo_fade.png")
                if weights.is_file() else None)
        if not run.run(retopo_repaint.bake_command(head_raw, head, head_baked, 2048,
                                                   retopo_repaint.find_blender(), fade), required=False):
            # The bake refuses when the raw and cleaned heads do not line up within 5%; a hero
            # without a head bump map is still a hero, so carry on and say so.
            shutil.copy(head, head_baked)
            run.flag("the head's bump-map bake refused (see run.log); the head has no bump map")

    # 5. graft
    stage(run, "graft", "Putting the new head on the body")
    grafted = out / "grafted.glb"
    if run.step("graft", grafted):
        head_mesh = trimesh.load(head_baked, force="mesh", process=False)
        crop_pic = hero.load_picture(head_cutout)
        def join(keep_collar: bool):
            return hero.graft(
                body_mesh, head_mesh, full_box, hero.picture_box(crop_pic), head_crop, crop_pic.width,
                bone, (cut.height, cut.width), liner=hero.LINER_SHRINK if args.liner is None else args.liner,
                skull_fit=args.skull_fit, neck_bridge=args.neck_bridge, neck_fit=args.neck_fit,
                neck_fit_body=args.neck_fit_body, neck_fit_depth=args.neck_fit_depth,
                neck_fit_shape=not args.neck_fit_paint_only,
                keep_collar=keep_collar, trim_cloth=args.trim_cloth,
                keep_collar_without=tuple(part for part in args.keep_collar_without.split(",") if part),
                cut_at=args.cut_at if args.cut_at in (None, "neck") else float(args.cut_at))

        part_body, part_head, report = join(args.keep_collar)
        if args.auto_collar and not args.keep_collar and hero.collar_stands(report):
            run.say("auto: the body's collar stands above the cut, joined again keeping it")
            part_body, part_head, report = join(True)
            report["auto_collar"] = True
        run.say(f"graft {report}")
        for note in (hero.fit_notes(report.get("neck_fit")) + hero.bridge_notes(report.get("neck_bridge"))
                     + hero.own_notes(report.get("own_collar"))):
            run.flag(note)
        # One piece: the head's paint and material always follow the body's own head.
        real = np.flatnonzero(np.isin(bone, picked))
        reach = 0.02 * float(np.ptp(body_mesh.vertices[real, 1]))
        head_idx, body_idx = hero.paired_points(part_head.vertices, body_mesh.vertices[real], reach)
        run.say(f"colour pairs: {len(head_idx)} head points matched to the body's own head")
        head_uv, body_uv = part_head.visual.uv[head_idx], body_mesh.visual.uv[real][body_idx]
        head_mat, body_mat = part_head.visual.material, body_mesh.visual.material
        slots = [("metallicRoughnessTexture", (1, 2))]
        if args.match_paint:
            slots.insert(0, ("baseColorTexture", (0, 1, 2)))
        for slot, channels in slots:
            head_tex, body_tex = getattr(head_mat, slot, None), getattr(body_mat, slot, None)
            if head_tex is None or body_tex is None:
                run.flag(f"no {slot} on the head or body: not matched")
                continue
            matched, how = hero.match_to_body(head_tex, hero.sample_texture(head_tex, head_uv),
                                              hero.sample_texture(body_tex, body_uv), channels)
            setattr(head_mat, slot, matched)
            run.say(f"head {slot} matched to body {how}")
            if how["big_change"]:
                run.flag(f"the head's {slot} was far from the body's ({how}); matched, worth a glance")
        if getattr(head_mat, "metallicRoughnessTexture", None) is not None:
            head_mat.metallicFactor = head_mat.roughnessFactor = 1.0
        if not 0.85 < report["scale_to_real_head"] < 1.15:
            run.flag(f"the new head needed scaling by {report['scale_to_real_head']} to fit: check the fit")
        scene = trimesh.Scene()
        # Without normals a glTF renders every triangle flat.
        normals = [smooth_normals(part.vertices, part.faces) for part in (part_body, part_head)]
        fit = report.get("neck_fit")
        for seam in hero.fit_seams(fit, (fit or {}).get("head_height", 0.0)):
            # Where a fitted neck's two edges meet, the parts share their normals so light does not break there.
            normals = hero.seam_normals(list(zip((part_body.vertices, part_head.vertices), normals)), *seam)
        for name, part, normal in (("Body", part_body, normals[0]), ("Head", part_head, normals[1])):
            part.vertex_normals = normal
            scene.add_geometry(part, node_name=name)
        scene.export(grafted, include_normals=True)
        (out / "graft.json").write_text(json.dumps({"crop": crop, **report}, indent=2))

    # 6. join
    stage(run, "join", "Joining head and body into one model")
    import autorig_api

    joined, final = out / "joined.glb", out / "hero.glb"
    if run.step("join", joined):
        run.run([autorig_api.venv_python(), BLENDER, "join", grafted, joined])
    if run.step("compress textures", final):
        run.run(compress_command(joined, final, args.texture_size, args.drop_surface_maps))

    # 7. check
    stage(run, "check", "Rendering the check sheet")
    check = out / "check"
    if run.step("check sheet", check / "head_front.png"):
        run.run([autorig_api.venv_python(), BLENDER, "check", final, check])
        shots = [Image.open(check / f"{name}.png").convert("RGB") for name in
                 ("head_front", "head_three_quarter", "head_side", "head_back", "body_front", "body_three_quarter")]
        sheet = Image.new("RGB", (sum(s.width for s in shots), shots[0].height))
        x = 0
        for shot in shots:
            sheet.paste(shot, (x, 0))
            x += shot.width
        sheet.save(out / "check_sheet.jpg", quality=90)

    sub_runs, sub_run_paths = [], []
    for model in (body_raw, head_raw):
        record_path = run_record_path(model)
        if record_path is not None:
            sub_runs.append(json.loads(record_path.read_text()))
            sub_run_paths.append(str(record_path))
        else:
            run.flag(f"{model.name} has no run record: its licence is not in the provenance")
            sub_runs.append({})
    set_glb_generator(final)
    record = {
        "schema_version": 1, "route": "hero", "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "input": {"picture": str(args.picture), "sha256": sha256_file(picture),
                  "back": str(args.back) if args.back else None},
        "output": {"path": str(final), "sha256": sha256_file(final)},
        "license": sub_runs[0].get("license"),
        "components": [c for s in sub_runs for c in s.get("components", [])] + LICENCES,
        "unsure": run.unsure,
        "parameters": {"body_faces": args.body_faces, "head_faces": args.head_faces, "seed": args.seed,
                       "head_views": ["front", *head_views], "auto_collar": args.auto_collar,
                       "head_steps": args.head_steps, "neck_bridge": args.neck_bridge, "neck_fit": args.neck_fit, "neck_fit_body": args.neck_fit_body, "neck_fit_depth": args.neck_fit_depth, "neck_fit_paint_only": args.neck_fit_paint_only, "keep_collar": args.keep_collar, "keep_collar_without": args.keep_collar_without, "trim_cloth": args.trim_cloth,
                       "crop": list(crop), "head_bones": picked},
        "sub_runs": sub_run_paths,
    }
    write_provenance(final.with_suffix(".provenance.json"), record)
    if args.result:
        args.result.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(final, args.result)
        write_provenance(
            args.result.with_suffix(".provenance.json"),
            {**record, "output": {"path": str(args.result), "sha256": sha256_file(args.result)}})
    run.say(f"done: {final} ({final.stat().st_size / 1e6:.1f} MB); check sheet {out / 'check_sheet.jpg'}")
    for note in run.unsure:
        run.say(f"  to check: {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
