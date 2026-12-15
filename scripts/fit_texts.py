"""Fit every static text that check_3d.py finds overflowing its backing shape back inside that shape. Wrappers only.

A text that is narrow enough moves inside with a margin; a wider one gets the largest whole font size that fits
(sizes are whole numbers), keeping its vertical middle, and then moves inside. A 3D sign's back text (a text with the
same words in the twin group "...Back") gets the same size and height. Texts from code are only listed.
Usage: python fit_texts.py "<model name>" [--dry]"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _env import add_anylogic_path, get_token  # noqa: E402
import check_3d as c3  # noqa: E402


def _resolve_owner(model, owner_name):
    if owner_name.startswith("experiment "):
        exp_name = owner_name[len("experiment "):]
        for exp in model.getExperiments():
            if exp.getName() == exp_name:
                return exp
        return None
    return model.getAgent(owner_name)


def _find_child(owner, raw_name):
    if hasattr(owner, "getLevel"):
        return owner.getLevel(raw_name)
    return owner.getChild(raw_name)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print(__doc__.strip())
        return 0
    if len(sys.argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2

    add_anylogic_path()
    from anylogic_design_time_api import Workspace

    name = sys.argv[1]
    dry = "--dry" in sys.argv
    m = Workspace(get_token()).getModel(name)
    if not dry:
        m.saveModel()
    model = c3.Model(c3.find_alp(name))
    c3.textfit(model)
    owners = {}
    for t in model.texts:
        if "back" not in t:
            continue
        if t["code"] or not t["fixable"]:
            print(f"   BY HAND {t['owner']}: {t['name']} {t['s'][:40]!r}")
            continue
        bx0, bx1, by0, by1 = t["back"]
        x0, x1, y0, _ = t["box"]
        size, w, lines = t["size"], t["w"], t["s"].count("\n") + 1
        small = size < 4 or ":" in t["fid"]
        mg = max(0.15 * size, 0.2) if small else max(1.5, 0.2 * size)
        new = size
        if w > bx1 - bx0 - 2 * mg:
            new = math.floor(size * (bx1 - bx0 - 2 * mg) / w)
            if new < 1 or (not small and new < max(7, 0.75 * size)):
                print(
                    f"   BY HAND {t['owner']}: {t['name']} {t['s'][:40]!r}: would need size {new:g} on a "
                    f"{bx1 - bx0:.1f} wide shape"
                )
                continue
        k = new / size
        nw, nh = w * k, size * k * (1.15 * lines - 0.15) if lines > 1 else size * k
        cy = y0 + (size * (1.15 * lines - 0.15) if lines > 1 else size) / 2
        ny0 = cy - nh / 2
        nx0 = {"CENTER": (x0 + x1) / 2 - nw / 2, "RIGHT": x1 - nw}.get(t["align"], x0)
        dx = max(0.0, bx0 + mg - nx0) - max(0.0, nx0 + nw - (bx1 - mg))
        dy = max(0.0, by0 + mg - ny0) - max(0.0, ny0 + nh - (by1 - mg)) if nh <= by1 - by0 - 2 * mg else 0.0
        lx, ly = t["lx"] + dx, t["ly"] + (ny0 - y0) + dy
        print(f"   {t['owner']}.{t['raw']} {t['s'][:30]!r}: size {size:g} -> {new:g}, moved {dx:+.2f}, {ly - t['ly']:+.2f}")
        if dry:
            continue
        if t["owner"] not in owners:
            owners[t["owner"]] = _resolve_owner(m, t["owner"])
        ag = owners[t["owner"]]
        if ag is None:
            print(f"   BY HAND {t['owner']}: owner not found")
            continue
        e = _find_child(ag, t["raw"])
        if e is None:
            print(f"   BY HAND {t['owner']}: element {t['raw']} not found")
            continue
        e.setX(float(lx))
        e.setY(float(ly))
        if new != size:
            fn, _fs, st = e.getFont()
            e.setFont(fn, int(new), st)
        for u in model.texts:
            if u is not t and u["owner"] == t["owner"] and u["s"] == t["s"] and "Back" in u["raw"] and u["fixable"]:
                b = _find_child(ag, u["raw"])
                if b is None:
                    continue
                b.setY(float(u["ly"] + (ly - t["ly"])))
                if new != size:
                    fn, _fs, st = b.getFont()
                    b.setFont(fn, int(new), st)
                print(f"      and its back {u['raw']}")
    if not dry:
        print(m.buildModel())
        m.saveModel()
        print("after:", len(c3.textfit(c3.Model(c3.find_alp(name)))), "texts past their backing")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
