"""Remove 3D z-fights found by check_3d.py in an AnyLogic model open in the IDE.

Wrappers only; the .alp is read by check_3d.py, never edited directly.

For every pair of faces of different colours in one plane:
- a pedestrian wall (RectangleWall) whose outline is the footprint of a 3D box is an obstacle that doubles the box:
  it is drawn in 2D only (it still stops pedestrians);
- a wall plane on a box face: the box face moves 5 cm into the box;
- two tops at one height (a stripe on a platform, a mat on a floor, goods flush with a shelf): the smaller one goes
  5 cm up;
- two side faces flush: the face of the box with more room along that axis moves 5 cm in.
Anything else (rotated shapes, polygons' sides, two walls) is listed for a fix by hand.
The model is saved, checked again and fixed again (up to 4 rounds: a decal on a decal needs two).
Usage: python fix_3d.py "<model name>" [--dry]"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _env import add_anylogic_path, get_token  # noqa: E402
import check_3d as c3  # noqa: E402

STEP_M = 0.05
m = None
dry = False
ShapeDrawModeEnum = None


def plan(model):
    zf = c3.zfight(model)
    acts, manual = {}, []
    for o, a, b, ax, v, ou, ov, i, j, d in zf:
        si, sj = model.solids[i], model.solids[j]
        dd = STEP_M * model.ppm.get(si["owner"], 10.0)
        walls = [s for s in (si, sj) if s["kind"] == "plane"]
        solids = [s for s in (si, sj) if s["kind"] != "plane"]
        if len(walls) == 2:
            rw = [w for w in walls if w["tag"] == "RectangleWall"]
            if rw:                              # an obstacle outline on a building wall: its 3D goes
                acts.setdefault((rw[0]["owner"], rw[0]["raw"]), {})["wall2d"] = True
            else:
                manual.append(f"two walls: {a} x {b} ({ax}={v:g})")
            continue
        if walls:
            w, s = walls[0], solids[0]
            wo = w.get("wall_outline")
            if wo and s["kind"] == "box" and all(abs(p - q) <= max(dd, 0.05) for p, q in zip(wo, s["box"])):
                acts.setdefault((w["owner"], w["raw"]), {})["wall2d"] = True
                continue
            if s["kind"] != "box" or not s["fixable"]:
                if w["tag"] == "RectangleWall" or s["kind"] == "box":   # an obstacle outline on furniture: 2D only
                    acts.setdefault((w["owner"], w["raw"]), {})["wall2d"] = True
                else:
                    manual.append(f"wall on a turned or non-box shape: {a} x {b} ({ax}={v:g})")
                continue
            k = 0 if ax == "x" else 2
            if s["box"][k + 1] - s["box"][k] >= 4 * dd:
                add_shrink(acts, s, ax, d, dd, manual)
            else:                               # a thin board on a wall: it stands 5 cm proud instead
                add_shrink(acts, s, ax, d, -dd, manual)
            continue
        if ax == "z":
            area = lambda s: (s["box"][1] - s["box"][0]) * (s["box"][3] - s["box"][2])
            up = si if area(si) <= area(sj) else sj
            act = acts.setdefault((up["owner"], up["raw"]), {})
            act["dz"] = max(act.get("dz", 0), dd)
            continue
        k = 0 if ax == "x" else 2
        room = lambda s: s["box"][k + 1] - s["box"][k]
        cands = sorted([s for s in (si, sj) if s["kind"] == "box" and s["fixable"] and room(s) >= 4 * dd],
                       key=room, reverse=True)
        if not cands:
            # both thin (a stripe on a trailer side, a post at a fence panel, an upright at a beam): the one with
            # the smaller face in this plane stands 5 cm proud
            fa = lambda s: ((s["box"][1] - s["box"][0]) if ax == "y" else (s["box"][3] - s["box"][2])) * (s["z1"] - s["z0"])
            thin = sorted([s for s in (si, sj) if s["kind"] == "box" and s["fixable"]], key=fa)
            if not thin:
                manual.append(f"no room to move a face: {a} x {b} ({ax}={v:g})")
                continue
            add_shrink(acts, thin[0], ax, d, -dd, manual)
            continue
        add_shrink(acts, cands[0], ax, d, dd, manual)
    return zf, acts, manual


def add_shrink(acts, s, ax, d, dd, manual):
    side = {("x", -1): "x0", ("x", 1): "x1", ("y", -1): "y0", ("y", 1): "y1"}.get((ax, d))
    if side is None:
        manual.append(f"{s['name']}: face {ax}{d}")
        return
    act = acts.setdefault((s["owner"], s["raw"]), {})
    act.setdefault("shrink", {}).setdefault(side, dd)
    act["local"] = s["local"]
    act["rect"] = s.get("rect")
    act["box"] = s["box"]


def rect_box(x, y, w, h, rot, tx, ty, frot):
    """The frame box of a rectangle at (x, y) turned by rot degrees about (x, y), in a frame turned by frot."""
    f = c3.Frame("f", tx, ty, 0, frot)
    pts = []
    for u, v in ((0, 0), (w, 0), (0, h), (w, h)):
        a = math.radians(rot)
        px, py = x + u * math.cos(a) - v * math.sin(a), y + u * math.sin(a) + v * math.cos(a)
        pts.append(f.pt(px, py))
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return min(xs), max(xs), min(ys), max(ys)


def turned_edit(rect, box, sh):
    """Values (x, y, w, h) of a turned rectangle whose frame box moves the asked sides by the asked amounts."""
    x, y, w, h, rot, tx, ty, frot = rect
    want = [box[0] + sh.get("x0", 0), box[1] - sh.get("x1", 0), box[2] + sh.get("y0", 0), box[3] - sh.get("y1", 0)]
    steps = sorted({abs(v) for v in sh.values()} | {0.0})
    best = None
    for dx in [s * k for s in steps for k in (-1, 1)]:
        for dy in [s * k for s in steps for k in (-1, 1)]:
            for dw in [s * k for s in steps for k in (-1, 1)] + [2 * s * k for s in steps for k in (-1, 1)]:
                for dh in [s * k for s in steps for k in (-1, 1)] + [2 * s * k for s in steps for k in (-1, 1)]:
                    b = rect_box(x + dx, y + dy, w + dw, h + dh, rot, tx, ty, frot)
                    err = sum(abs(p - q) for p, q in zip(b, want))
                    if best is None or err < best[0]:
                        best = (err, x + dx, y + dy, w + dw, h + dh)
    return best if best and best[0] < 1e-6 else None


def apply(acts):
    agents = {}
    done = 0
    for (owner, raw), act in acts.items():
        ag = agents.setdefault(owner, m.getAgent(owner))
        e = ag.getLevel(raw)
        if e is None:
            print("   not found:", owner, raw)
            continue
        if act.get("wall2d"):
            print(f"   {owner}.{raw}: wall drawn in 2D only")
            if not dry:
                e.setDrawMode(ShapeDrawModeEnum.SHAPE_DRAW_2D)
            done += 1
        if act.get("shrink") and act.get("local") is None and act.get("rect"):
            sh = act["shrink"]
            r = turned_edit(act["rect"], act["box"], sh)
            if r is None:
                print(f"   BY HAND {owner}.{raw}: turned shape, no simple edit")
            else:
                print(f"   {owner}.{raw} (turned): faces " + ", ".join(f"{k} {'in' if v > 0 else 'out'} {abs(v):.3g}" for k, v in sh.items()))
                if not dry:
                    e.setX(float(r[1])); e.setY(float(r[2])); e.setWidth(float(r[3])); e.setHeight(float(r[4]))
                done += 1
        elif act.get("shrink"):
            x0, x1, y0, y1, _z = act["local"]
            sh = act["shrink"]
            x0 += sh.get("x0", 0); x1 -= sh.get("x1", 0); y0 += sh.get("y0", 0); y1 -= sh.get("y1", 0)
            print(f"   {owner}.{raw}: faces " + ", ".join(f"{k} {'in' if v > 0 else 'out'} {abs(v):.3g}" for k, v in sh.items()))
            if not dry:
                e.setX(float(x0)); e.setWidth(float(x1 - x0)); e.setY(float(y0)); e.setHeight(float(y1 - y0))
            done += 1
        if act.get("dz"):
            print(f"   {owner}.{raw}: up by {act['dz']:.3g}")
            if not dry:
                e.setZ(float(e.getZ()) + act["dz"])
            done += 1
    return done


def main():
    global m, dry, ShapeDrawModeEnum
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
    from anylogic_design_time_api.generated import ShapeDrawModeEnum as _SDME

    ShapeDrawModeEnum = _SDME
    name = sys.argv[1]
    dry = "--dry" in sys.argv
    m = Workspace(get_token()).getModel(name)

    for rnd in range(4):
        if not dry:
            m.saveModel()
        model = c3.Model(c3.find_alp(name))
        zf, acts, manual = plan(model)
        print(f"round {rnd + 1}: {len(zf)} z-fights, {len(acts)} shapes to move, {len(manual)} by hand")
        for x in manual:
            print("   BY HAND", x)
        if not acts:
            break
        apply(acts)
        if dry:
            break
        b = str(m.buildModel())
        if "raised 0 exceptions" not in b:
            print("BUILD:", b[:800])
            break
    if not dry:
        m.saveModel()
        model = c3.Model(c3.find_alp(name))
        print("after:", len(c3.zfight(model)), "z-fights")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
