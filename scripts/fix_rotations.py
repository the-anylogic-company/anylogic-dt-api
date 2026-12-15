"""Detect and fix design-time rotations accidentally set in radians instead of degrees:
a group or 3D figure turned by 3.14 degrees instead of 180, 1.57 instead of 90, or 358.43 (-1.57) instead of -90.
Reads the .alp (never edits it), sets the right angle in degrees through the API; elements with Rotation Code are skipped.
Usage: python fix_rotations.py "<model name>" [--dry]     (also: import suspects(path) -> list)"""
import math
import os
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_3d as c3  # noqa: E402

RIGHT = {round(k * math.pi / 2, 4): k * 90 for k in (1, 2, 3, 4)}


def degrees_for(v):
    a = abs(v)
    for rad, deg in RIGHT.items():
        if abs(a - rad) < 2e-3:
            return math.copysign(deg, v)
        if abs((360 - a) - rad) < 2e-3:          # -rad stored as 360 - rad
            return math.copysign(360 - deg, v)
    return None


def suspects(path):
    root = ET.parse(path).getroot()
    out = []

    def walk(node, owner):
        for c in node:
            if c.tag == "ActiveObjectClass":
                walk(c, c.findtext("Name"))
                continue
            if c.tag.endswith("Experiment"):
                walk(c, "experiment " + (c.findtext("Name") or ""))
                continue
            r = c.find("Rotation")
            if r is not None and r.text and c.find("Name") is not None and c.find("RotationCode") is None \
                    and c.tag in ("Group", "Figure3D", "Rectangle", "Text", "Oval", "Polyline", "Image"):
                try:
                    v = float(r.text)
                except ValueError:
                    v = 0.0
                d = degrees_for(v) if abs(v) > 1e-6 else None
                if d is not None:
                    out.append((owner, c.findtext("Name"), c.tag, v, d))
            walk(c, owner)
    walk(root, None)
    return out


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print(__doc__.strip())
        raise SystemExit(0)
    if len(sys.argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        raise SystemExit(2)
    name = sys.argv[1]
    path = c3.find_alp(name)
    found = suspects(path)
    for o, n, t, v, d in found:
        print(f"   {o}.{n} ({t}): {v:g} -> {d:g} degrees")
    if found and "--dry" not in sys.argv:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from _env import add_anylogic_path, get_token
        add_anylogic_path()
        from anylogic_design_time_api import Workspace
        m = Workspace(get_token()).getModel(name)
        for o, n, t, v, d in found:
            if not o:
                continue
            if o.startswith("experiment "):
                exp_name = o[len("experiment "):]
                owner_obj = next((ex for ex in m.getExperiments() if ex.getName() == exp_name), None)
                e = owner_obj.getChild(n) if owner_obj else None
            else:
                e = m.getAgent(o).getLevel(n)
            if e is None:
                print("   not found:", o, n)
                continue
            e.setRotation(float(d))
        print(m.buildModel())
        m.saveModel()
        print("after:", len(suspects(path)), "rotations in radians")
    print(f"TOTAL: {len(found)} rotations in radians")
