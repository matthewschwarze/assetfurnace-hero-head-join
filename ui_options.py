"""The studio's fields for the join, as the route's flags. No third-party imports: Blender's own Python runs this.

AssetFurnace hands every field over as text (toggles as true/false) and refuses an empty number or file field, so
numbers are text fields where blank means the default, and each on/off choice lists its default first. The
defaults are the Wilds ones, what `tools/char.py` passes (`HERO_OPTIONS`): cut at the neck, no old head kept under
the new one, skulls fitted, neck bridge on.
"""

from __future__ import annotations

import argparse

PARTS = ("cap", "close", "patch", "liner")      # wilds_hero.OWN_PARTS: what --keep-collar can leave out
CUTS = {"at the neck": "neck", "whole head": None}
ON_OFF = ("on", "off")
NECK_FITS = ("off", "on", "paint only")


def parser() -> argparse.ArgumentParser:
    """The join's fields, as `addon.json` passes them (`--name value` pairs, value as typed)."""
    p = argparse.ArgumentParser(prog="hero-head-join join", add_help=False)
    p.add_argument("--cut", default="at the neck", choices=tuple(CUTS))
    p.add_argument("--liner", default="")
    p.add_argument("--skull-fit", default="on", choices=ON_OFF)
    p.add_argument("--neck-bridge", default="on", choices=ON_OFF)
    p.add_argument("--neck-fit", default="off", choices=NECK_FITS)
    p.add_argument("--neck-fit-body", default="")
    p.add_argument("--neck-fit-depth", default="")
    p.add_argument("--keep-collar", default="off", choices=ON_OFF)
    for part in PARTS:
        p.add_argument(f"--without-{part}", default="false")
    return p


def number(text: str, name: str, low: float, high: float) -> str | None:
    """TEXT as a number between LOW and HIGH, None when blank; refuses anything else with a readable message."""
    text = text.strip()
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        raise ValueError(f"{name}: {text!r} is not a number (leave it blank for the default)") from None
    if not low <= value <= high:
        raise ValueError(f"{name}: {text} is outside {low:g} to {high:g}")
    return text


def is_on(text: str) -> bool:
    return text.strip().lower() in {"true", "1", "yes", "on"}


def join_flags(a: argparse.Namespace) -> list[str]:
    """The route's join flags for the fields in A (see `parser`)."""
    flags = []
    cut = CUTS[a.cut]
    if cut:
        flags += ["--cut-at", cut]
    flags += ["--liner", number(a.liner, "liner", 0.0, 1.0) or "0"]
    if a.skull_fit == "on":
        flags.append("--skull-fit")
    if a.neck_bridge == "on":
        flags.append("--neck-bridge")
    if a.neck_fit != "off":
        flags.append("--neck-fit")
        if a.neck_fit == "paint only":
            flags.append("--neck-fit-paint-only")
        for field, name in ((a.neck_fit_body, "--neck-fit-body"), (a.neck_fit_depth, "--neck-fit-depth")):
            value = number(field, name.lstrip("-"), 0.0, 1.0)
            if value is not None:
                flags += [name, value]
    without = [part for part in PARTS if is_on(getattr(a, f"without_{part}"))]
    if a.keep_collar == "on":
        flags.append("--keep-collar")
        if without:
            flags += ["--keep-collar-without", ",".join(without)]
    elif without:
        raise ValueError("the keep-collar parts to leave out only apply with Keep collar on")
    return flags


def char_face_flags(flags: list[str]) -> list[str]:
    """FLAGS as `tools/char.py face` takes them: its own defaults dropped, `--without` for the collar's parts."""
    out, skip = [], {"--cut-at": 2, "--liner": 2, "--skull-fit": 1, "--neck-bridge": 1}
    i = 0
    while i < len(flags):
        flag = flags[i]
        if flag in skip and (flag not in ("--cut-at", "--liner") or flags[i + 1] in ("neck", "0")):
            i += skip[flag]
            continue
        if flag == "--keep-collar-without":
            out += ["--without", flags[i + 1]]
            i += 2
            continue
        out.append(flag)
        i += 1
    return out
