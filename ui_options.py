"""The tool's fields as the route's flags. No third-party imports: Blender's own Python runs this.

Three fields: a neck and collar preset, a head quality, and one optional text box for everything else. AssetFurnace's
add-on page can't hide fields, so the advanced options live in that one box, as `name=value` pairs or bare names,
separated by commas: `neck-fit-depth=0.2, without=cap+patch, seed=7`.
"""

from __future__ import annotations

BASE = ["--cut-at", "neck", "--liner", "0", "--skull-fit", "--neck-bridge"]   # every preset starts from these
PRESETS = {
    "auto": ["--auto-collar"],
    "bare or open neck": ["--neck-fit"],
    "stand collar": ["--keep-collar"],
    "plain": [],
}
QUALITY = {   # (body triangles, head triangles, head build steps)
    "standard": (25000, 25000, 12),
    "high": (35000, 35000, 20),
    "fast": (16000, 16000, 8),
}
PARTS = ("cap", "close", "patch", "liner")      # head_join.OWN_PARTS: what keep-collar can leave out

# Advanced options: name -> (kind, route flag, limits). "switch" takes on/off (a bare name means on).
ADVANCED = {
    "neck-fit": ("switch", "--neck-fit", None),
    "neck-fit-paint-only": ("switch", "--neck-fit-paint-only", None),
    "neck-fit-body": ("number", "--neck-fit-body", (0.0, 1.0)),
    "neck-fit-depth": ("number", "--neck-fit-depth", (0.0, 1.0)),
    "keep-collar": ("switch", "--keep-collar", None),
    "without": ("parts", "--keep-collar-without", None),
    "neck-bridge": ("switch", "--neck-bridge", None),
    "skull-fit": ("switch", "--skull-fit", None),
    "liner": ("number", "--liner", (0.0, 1.0)),
    "head-views": ("choice", "--head-views", ("all", "front")),
    "body-faces": ("whole", "--body-faces", (1000, 200000)),
    "head-faces": ("whole", "--head-faces", (1000, 200000)),
    "head-steps": ("whole", "--head-steps", (1, 50)),
    "seed": ("whole", "--seed", (0, 2**31 - 1)),
}
ON, OFF = {"on", "yes", "true", "1", ""}, {"off", "no", "false", "0"}


def parse_advanced(text: str) -> list[tuple[str, str]]:
    """TEXT as (name, value) pairs; refuses an unknown name or a bad value with a readable message."""
    pairs = []
    for item in (part.strip() for part in text.replace(";", ",").split(",")):
        if not item:
            continue
        name, _, value = (piece.strip() for piece in item.partition("="))
        name = name.lower().replace("_", "-").replace(" ", "-")
        if name not in ADVANCED:
            raise ValueError(f"advanced: unknown option {name!r} (one of {', '.join(ADVANCED)})")
        kind, _flag, limits = ADVANCED[name]
        value = value.lower()
        if kind == "switch" and value not in ON | OFF:
            raise ValueError(f"advanced: {name} is on or off, not {value!r}")
        if kind in ("number", "whole"):
            try:
                number = float(value)
            except ValueError:
                raise ValueError(f"advanced: {name} needs a number, e.g. {name}={limits[0]}") from None
            if not limits[0] <= number <= limits[1] or (kind == "whole" and number != int(number)):
                raise ValueError(f"advanced: {name} is a {'whole ' if kind == 'whole' else ''}number from "
                                 f"{limits[0]:g} to {limits[1]:g}, not {value}")
            value = str(int(number)) if kind == "whole" else value
        if kind == "choice" and value not in limits:
            raise ValueError(f"advanced: {name} is one of {', '.join(limits)}, not {value!r}")
        if kind == "parts":
            parts = [p for p in value.replace("+", " ").replace("/", " ").split() if p]
            bad = [p for p in parts if p not in PARTS]
            if bad or not parts:
                raise ValueError(f"advanced: without takes {', '.join(PARTS)} (joined with +), not {value!r}")
            value = ",".join(parts)
        pairs.append((name, value))
    return pairs


def route_flags(preset: str, quality: str, advanced: str = "") -> list[str]:
    """The route's flags for the three fields. Advanced options come last and win over the preset."""
    if preset not in PRESETS:
        raise ValueError(f"preset: one of {', '.join(PRESETS)}, not {preset!r}")
    if quality not in QUALITY:
        raise ValueError(f"head quality: one of {', '.join(QUALITY)}, not {quality!r}")
    body, head, steps = QUALITY[quality]
    switches = {flag: True for flag in BASE + PRESETS[preset] if flag.startswith("--") and flag not in ("--cut-at", "--liner")}
    values = {"--cut-at": "neck", "--liner": "0", "--body-faces": str(body), "--head-faces": str(head),
              "--head-steps": str(steps)}
    for name, value in parse_advanced(advanced):
        kind, flag, _limits = ADVANCED[name]
        if kind == "switch":
            switches[flag] = value not in OFF
        else:
            values[flag] = value
    if "--keep-collar-without" in values and not (switches.get("--keep-collar") or switches.get("--auto-collar")):
        raise ValueError("advanced: without only applies with keep-collar (or the auto or stand collar preset)")
    flags = [arg for flag, value in values.items() for arg in (flag, value)]
    return flags + [flag for flag, on in switches.items() if on]
