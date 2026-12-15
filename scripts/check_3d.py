"""Two checks of a saved model's geometry that screenshots catch only by luck:

1. Z-FIGHT: two 3D shapes of different colours with a face in the same plane, facing the same way, that overlap
   (a box inside another box sharing its front, a counter flush with a wall, a flat stripe at the same z as a floor).
   Faces that touch back to back (one box standing on another) are fine: they hide each other.
2. TEXT FIT: a text (2D or 3D) that runs past the shape under it (a sign board, a header block, a button-like box).
   Uses Pillow TrueType metrics when installed, falling back to proportional character-width estimates.

Reads the .alp through this script (never edits it). Shapes inside groups are moved into their parent's frame while
the group only shifts and turns by 90 degrees; a group turned about X / Y (an upright sign) is its own frame.
Shapes with position or size code (XCode, ...) are skipped and counted. Shapes with a VisibleCode are marked "(vis)":
two of them may be shown one at a time.
Usage: python check_3d.py "<model name or .alp path>" [-v]"""
import math
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _env import find_alp as _env_find_alp  # noqa: E402

try:
    from PIL import ImageFont
except ImportError:
    ImageFont = None

EPS = 1e-3
FONT_CANDIDATES = {
    ("SansSerif", 0): ("arial.ttf", "Arial.ttf", "LiberationSans-Regular.ttf", "DejaVuSans.ttf"),
    ("SansSerif", 1): ("arialbd.ttf", "Arial Bold.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"),
    ("Dialog", 0): ("arial.ttf", "Arial.ttf", "LiberationSans-Regular.ttf", "DejaVuSans.ttf"),
    ("Dialog", 1): ("arialbd.ttf", "Arial Bold.ttf", "LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf"),
    ("Serif", 0): ("times.ttf", "Times New Roman.ttf", "LiberationSerif-Regular.ttf", "DejaVuSerif.ttf"),
    ("Serif", 1): ("timesbd.ttf", "Times New Roman Bold.ttf", "LiberationSerif-Bold.ttf", "DejaVuSerif-Bold.ttf"),
    ("Monospaced", 0): ("cour.ttf", "Courier New.ttf", "LiberationMono-Regular.ttf", "DejaVuSansMono.ttf"),
    ("Monospaced", 1): ("courbd.ttf", "Courier New Bold.ttf", "LiberationMono-Bold.ttf", "DejaVuSansMono-Bold.ttf"),
    ("monospace", 0): ("cour.ttf", "Courier New.ttf", "LiberationMono-Regular.ttf", "DejaVuSansMono.ttf"),
    ("monospace", 1): ("courbd.ttf", "Courier New Bold.ttf", "LiberationMono-Bold.ttf", "DejaVuSansMono-Bold.ttf"),
    ("DialogInput", 0): ("cour.ttf", "Courier New.ttf", "LiberationMono-Regular.ttf", "DejaVuSansMono.ttf"),
    ("DialogInput", 1): ("courbd.ttf", "Courier New Bold.ttf", "LiberationMono-Bold.ttf", "DejaVuSansMono-Bold.ttf"),
}
FONT_DIRS = (
    r"C:\Windows\Fonts",
    "/Library/Fonts",
    "/System/Library/Fonts/Supplemental",
    "/usr/share/fonts/truetype/liberation",
    "/usr/share/fonts/truetype/dejavu",
    "/usr/share/fonts/TTF",
)
_font_cache = {}


def _approx_text_width(s, name, bold, size):
    mono = name in ("Monospaced", "monospace", "DialogInput")
    mult = 1.07 if bold else 1.0
    best = 0.0
    for line in s.split("\n"):
        if mono:
            w = len(line) * 0.60 * size
        else:
            w = sum(0.72 if c in "MW@%#" else 0.28 if c in "ilIj1.,:;|! '" else 0.66 if c.isupper() else 0.54 for c in line) * size
        best = max(best, w * mult)
    return best


def text_width(s, name, style, size):
    bold = 1 if style in (1, 3) else 0
    key = (name, bold)
    if ImageFont is None:
        return _approx_text_width(s, name, bold, size)
    if key not in _font_cache:
        candidates = FONT_CANDIDATES.get(key, FONT_CANDIDATES[("SansSerif", bold)])
        loaded = None
        for fname in candidates:
            for font_dir in FONT_DIRS:
                fp = os.path.join(font_dir, fname)
                if os.path.isfile(fp):
                    try:
                        loaded = ImageFont.truetype(fp, 100)
                        break
                    except Exception:
                        pass
            if loaded is not None:
                break
        _font_cache[key] = loaded
    font = _font_cache[key]
    if font is None:
        return _approx_text_width(s, name, bold, size)
    return max((font.getlength(line) for line in s.split("\n")), default=0) / 100.0 * size


def find_alp(arg):
    res = _env_find_alp(arg)
    if not res:
        raise SystemExit("no .alp for " + arg)
    return res


def num(node, tag, default=0.0):
    e = node.find(tag)
    if e is None or e.text is None:
        return default
    try:
        return float(e.text)
    except ValueError:
        return default


def txt(node, tag):
    e = node.find(tag)
    return e.text if e is not None and e.text is not None else None


DYN = ("XCode", "YCode", "ZCode", "WidthCode", "HeightCode", "ZHeightCode", "RotationCode", "RadiusCode",
       "RadiusXCode", "RadiusYCode")
SHAPES3D = ("Rectangle", "RoundRectangle", "RoundedRectangle", "Oval", "Polygon", "Polyline", "Curve", "CurveShape")


class Frame:
    """Translation + rotation about z by a multiple of 90 degrees, inside a frame with an id."""

    def __init__(self, fid, tx=0.0, ty=0.0, tz=0.0, rot=0):
        self.fid, self.tx, self.ty, self.tz, self.rot = fid, tx, ty, tz, rot % 360

    def pt(self, x, y):
        r = self.rot
        if r == 90:
            x, y = -y, x
        elif r == 180:
            x, y = -x, -y
        elif r == 270:
            x, y = y, -x
        return x + self.tx, y + self.ty

    def box(self, x0, x1, y0, y1):
        a, b = self.pt(x0, y0), self.pt(x1, y1)
        return min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])


def angle_deg(node, tag):
    """Rotation of a group: degrees in the file; a code is read when it is a plain multiple of PI."""
    code = txt(node, tag + "Code")
    if code:
        c = code.replace(" ", "")
        m = re.fullmatch(r"(-?)(\d*\.?\d*)\*?PI(?:/(\d+))?", c)
        if m:
            k = float(m.group(2) or 1) * (-1 if m.group(1) else 1) / float(m.group(3) or 1)
            return k * 180.0
        if re.fullmatch(r"-?\d+(\.\d+)?", c):
            return math.degrees(float(c))
        return None                     # a real expression: unknown
    return num(node, tag, 0.0)


class Model:
    def __init__(self, path):
        self.path = path
        self.root = ET.parse(path).getroot()
        self.solids, self.texts, self.backs, self.skipped = [], [], [], 0
        self._fid = 0
        self.ppm = {}
        for cls in self.root.iter("ActiveObjectClass"):
            owner = txt(cls, "Name")
            sr = cls.find("ScaleRuler")
            ppm = 10.0
            if sr is not None and num(sr, "ModelLength") > 0 and (txt(sr, "LengthUnits") or "METER") == "METER":
                ppm = num(sr, "Length", 100) / num(sr, "ModelLength")
            self.ppm[owner] = ppm
            pres = cls.find("Presentation")
            if pres is not None:
                self.walk(pres, Frame(self.new_fid(owner)), owner, "")
        for exp in self.root.iter():
            if exp.tag.endswith("Experiment") and exp.find("Presentation") is not None:
                owner = "experiment " + (txt(exp, "Name") or "?")
                self.walk(exp.find("Presentation"), Frame(self.new_fid(owner)), owner, "")

    def new_fid(self, owner):
        self._fid += 1
        return f"{owner}#{self._fid}"

    def walk(self, node, frame, owner, path, gmode=None):
        for c in node:
            t = c.tag
            if t == "Level":
                p = c.find("Presentation")
                if p is not None:
                    lf = Frame(frame.fid, frame.tx, frame.ty, frame.tz + num(c, "Z"), frame.rot)
                    self.walk(p, lf, owner, path + (txt(c, "Name") or "level") + "/", gmode)
            elif t == "Group":
                p = c.find("Presentation")
                if p is None:
                    continue
                name = txt(c, "Name") or "group"
                gx, gy = frame.pt(num(c, "X"), num(c, "Y"))
                rz = angle_deg(c, "Rotation")
                rx, ry = angle_deg(c, "RotationX"), angle_deg(c, "RotationY")
                dyn = any(c.find(k) is not None for k in DYN)
                flat = rx == 0 and ry == 0 and rz is not None and abs(rz / 90 - round(rz / 90)) < 1e-6 and not dyn
                if flat:
                    nf = Frame(frame.fid, gx, gy, frame.tz + num(c, "Z"), frame.rot + int(round(rz)))
                else:                       # upright or freely turned group: its own frame, local coordinates
                    nf = Frame(self.new_fid(owner + ":" + name))
                gm = txt(c, "DrawMode")
                self.walk(p, nf, owner, path + name + "/", "SHAPE_DRAW_2D" if "SHAPE_DRAW_2D" in (gm, gmode) else (gm or gmode))
            elif t in ("RectangleWall", "Wall"):
                self.wall(c, frame, owner, path, gmode)
            elif t in SHAPES3D or t == "Text":
                if txt(c, "EmbeddedIcon") != "true":       # the icon of a block type: never in the 3D scene
                    self.shape(c, frame, owner, path, gmode)
            elif t in ("Presentation",):
                self.walk(c, frame, owner, path, gmode)

    def wall(self, c, frame, owner, path, gmode):
        """A pedestrian wall is drawn in 3D as a thin upright plane along its outline (axis-parallel parts only)."""
        mode = txt(c, "DrawMode") or "SHAPE_DRAW_2D3D"
        if "SHAPE_DRAW_2D" in (mode, gmode) or owner.startswith("experiment") or c.find("VisibleCode") is not None:
            return
        if any(c.find(k) is not None for k in DYN):
            self.skipped += 1
            return
        mat = txt(c, "LineMaterial")
        if mat in (None, "null") and invisible(txt(c, "LineColor")):
            return
        colour = "wall " + (txt(c, "LineColor") or "?") if mat in (None, "null") else "texture " + mat
        x, y, z, zh = num(c, "X"), num(c, "Y"), frame.tz + num(c, "Z"), num(c, "ZHeight", 10)
        wall_outline = None
        if c.tag == "RectangleWall":
            if abs(num(c, "Rotation")) > 1e-9:
                self.skipped += 1
                return
            w, h = num(c, "Width"), num(c, "Height")
            pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
            wall_outline = frame.box(min(x, x + w), max(x, x + w), min(y, y + h), max(y, y + h))
        else:
            ps = c.find("Points")
            if ps is None:
                return
            pts = [(x + num(p, "X"), y + num(p, "Y")) for p in ps.findall("Point")]
        name = f"{path}{txt(c, 'Name') or '?'} (wall)"
        for (ax_, ay_), (bx_, by_) in zip(pts, pts[1:]):
            a, b = frame.pt(ax_, ay_), frame.pt(bx_, by_)
            if abs(a[0] - b[0]) < EPS or abs(a[1] - b[1]) < EPS:
                gx0, gy0 = frame.pt(x, y)
                self.solids.append(dict(owner=owner, fid=frame.fid, name=name, kind="plane",
                                        box=(min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])),
                                        z0=z, z1=z + zh, colour=colour, raw=txt(c, "Name"), tag=c.tag,
                                        fixable=frame.rot % 360 == 0, wall_outline=wall_outline,
                                        vis=False))

    def shape(self, c, frame, owner, path, gmode=None):
        t, name = c.tag, (txt(c, "Name") or "?")
        mode = txt(c, "DrawMode") or "SHAPE_DRAW_2D3D"
        if gmode == "SHAPE_DRAW_2D":
            mode = "SHAPE_DRAW_2D"
        elif gmode == "SHAPE_DRAW_3D" and mode == "SHAPE_DRAW_2D3D":
            mode = "SHAPE_DRAW_3D"
        if any(c.find(k) is not None for k in DYN) or c.find("ReplicationCode") is not None:
            self.skipped += 1
            return
        vis = " (vis)" if c.find("VisibleCode") is not None else ""
        label = f"{path}{name}{vis}"
        if t == "Text":
            s = txt(c, "Text")
            f = c.find("Font")
            code = txt(c, "TextCode")
            if code:                     # a text from code: its string literals, every expression read as "00"
                parts = re.split(r'("(?:[^"\\]|\\.)*")', code)
                lits = [p[1:-1].replace("\\n", "\n") for p in parts if p.startswith('"')]
                if not lits or "format(" in code or "?" in code:
                    return
                s = "00".join(lits) + ("00" if not parts[-1].strip().startswith('"') and parts[-1].strip() else "")
                label += " (code)"
            if s is None or f is None:
                return
            size, style = num(f, "Size", 10), int(num(f, "Style", 0))
            w = text_width(s, txt(f, "Name") or "SansSerif", style, size)
            h = size * (1.15 * (s.count("\n") + 1))
            x, y = num(c, "X"), num(c, "Y")
            al = txt(c, "Alignment") or "LEFT"
            x0 = x - w / 2 if al == "CENTER" else (x - w if al == "RIGHT" else x)
            bx = frame.box(x0, x0 + w, y, y + h)
            self.texts.append(dict(owner=owner, fid=frame.fid, name=label, box=bx, mode=mode, s=s, size=size,
                                   z=frame.tz + num(c, "Z"), raw=name, code=bool(code), style=style,
                                   font=txt(f, "Name") or "SansSerif", align=al, lx=x, ly=y, w=w, h=h,
                                   fixable=frame.rot % 360 == 0))
            return
        fill = txt(c, "FillColor")
        if t in ("Rectangle", "RoundRectangle", "RoundedRectangle"):
            x, y, w, h = num(c, "X"), num(c, "Y"), num(c, "Width"), num(c, "Height")
            rot = num(c, "Rotation")
            if abs(rot) > 1e-9:
                if abs(rot / 90 - round(rot / 90)) > 1e-6 and abs(math.degrees(rot) / 90 - round(math.degrees(rot) / 90)) > 1e-6:
                    self.skipped += 1
                    return
                deg = rot if abs(rot / 90 - round(rot / 90)) < 1e-6 else math.degrees(rot)
                fr = Frame(frame.fid, *frame.pt(x, y), frame.tz, frame.rot + int(round(deg)))
                bx = fr.box(min(0, w), max(0, w), min(0, h), max(0, h))
            else:
                bx = frame.box(min(x, x + w), max(x, x + w), min(y, y + h), max(y, y + h))
            kind = "box"
        elif t == "Oval":
            x, y = num(c, "X"), num(c, "Y")
            rx = num(c, "RadiusX", num(c, "Width", 0) / 2)
            ry = num(c, "RadiusY", num(c, "Height", 0) / 2)
            bx = frame.box(x - rx, x + rx, y - ry, y + ry)
            kind = "disc"
        else:
            pts = c.find("Points")
            if pts is None:
                return
            xs = [num(p, "X") for p in pts.findall("Point")]
            ys = [num(p, "Y") for p in pts.findall("Point")]
            if not xs:
                return
            x, y = num(c, "X"), num(c, "Y")
            bx = frame.box(x + min(xs), x + max(xs), y + min(ys), y + max(ys))
            kind = "prism" if (txt(c, "Closed") or "false") == "true" or t == "Polygon" else "line"
        z = frame.tz + num(c, "Z")
        zh = num(c, "ZHeight")
        if mode != "SHAPE_DRAW_2D" and kind != "line" and fill not in (None, "null") and not invisible(fill)                 and not owner.startswith("experiment"):
            mat = txt(c, "FillMaterial")
            colour = fill if mat in (None, "null") else "texture " + mat
            local = None
            rect = None
            if t in ("Rectangle", "RoundRectangle", "RoundedRectangle"):
                r0 = num(c, "Rotation")
                if abs(r0) < 1e-9:
                    local = (min(x, x + w), max(x, x + w), min(y, y + h), max(y, y + h), num(c, "Z"))
                else:
                    deg = r0 if abs(r0 / 90 - round(r0 / 90)) < 1e-6 else math.degrees(r0)
                    if abs(deg / 90 - round(deg / 90)) < 1e-6:   # turned by 90/180/270: fixed by trying small edits
                        rect = (x, y, w, h, int(round(deg)), frame.tx, frame.ty, frame.rot)
            self.solids.append(dict(owner=owner, fid=frame.fid, name=label, kind=kind, box=bx, z0=z, z1=z + zh,
                                    colour=colour, raw=name, tag=t, local=local, zlocal=num(c, "Z"), rect=rect,
                                    fixable=(local is not None and frame.rot % 360 == 0) or rect is not None,
                                    vis=c.find("VisibleCode") is not None))
        if kind in ("box",) and fill not in (None, "null"):
            self.backs.append(dict(owner=owner, fid=frame.fid, name=label, box=bx, mode=mode, z=z + zh))


def invisible(colour):
    """An ARGB int with alpha 0 (a pedestrian wall kept only as an obstacle) is not drawn."""
    try:
        return (int(colour) & 0xFF000000) == 0
    except (TypeError, ValueError):
        return False


def overlap(a0, a1, b0, b1):
    return min(a1, b1) - max(a0, b0)


def zfight(m):
    """Faces facing the same way (or a wall plane, which faces both ways) within TOL of each other, overlapping."""
    faces = {}
    for i, s in enumerate(m.solids):
        x0, x1, y0, y1 = s["box"]
        z0, z1 = s["z0"], s["z1"]
        fl = []
        if s["kind"] == "plane":
            if abs(x1 - x0) < EPS:
                fl += [("x", x0, d, (y0, y1, z0, z1)) for d in (-1, 1)]
            else:
                fl += [("y", y0, d, (x0, x1, z0, z1)) for d in (-1, 1)]
        elif abs(z1 - z0) < EPS:                   # a flat shape: seen from above (bottoms are never in view)
            fl += [("z", z0, +1, (x0, x1, y0, y1))]
        else:
            fl += [("z", z1, +1, (x0, x1, y0, y1))]
            if s["kind"] == "box":
                fl += [("x", x0, -1, (y0, y1, z0, z1)), ("x", x1, +1, (y0, y1, z0, z1)),
                       ("y", y0, -1, (x0, x1, z0, z1)), ("y", y1, +1, (x0, x1, z0, z1))]
        for ax, v, d, r in fl:
            faces.setdefault((s["fid"], ax, d), []).append((v, i, r))
    found, seen = [], set()
    for (fid, ax, d), lst in faces.items():
        lst.sort(key=lambda q: q[0])
        owner = fid.split("#")[0].split(":")[0]
        tol = max(EPS, 0.03 * m.ppm.get(owner, 10.0))          # 3 cm: closer than that still flickers
        for a in range(len(lst)):
            va, i, ra = lst[a]
            for b in range(a + 1, len(lst)):
                vb, j, rb = lst[b]
                if vb - va > tol:
                    break
                si, sj = m.solids[i], m.solids[j]
                if si["colour"] == sj["colour"] or (min(i, j), max(i, j), ax) in seen:
                    continue
                if si.get("vis") and sj.get("vis"):          # two shapes shown by code: usually one at a time
                    continue
                ou, ov = overlap(ra[0], ra[1], rb[0], rb[1]), overlap(ra[2], ra[3], rb[2], rb[3])
                if ou > 0.05 and ov > 0.05:
                    seen.add((min(i, j), max(i, j), ax))
                    found.append((si["owner"], si["name"], sj["name"], ax, va, ou, ov, i, j, d))
    return found


def textfit(m):
    found = []
    for t in m.texts:
        x0, x1, y0, y1 = t["box"]
        cx, cy = (x0 + x1) / 2, y0 + min(t["size"], y1 - y0) / 2
        best = None
        for b in m.backs:
            if b["fid"] != t["fid"] or b["name"].split("/")[0] != t["name"].split("/")[0]:
                continue                                  # another frame or another floor (level)
            if "(vis)" in t["name"] and "(vis)" in b["name"]:
                continue                                  # both shown by code: usually not at the same time
            if b["box"][3] - b["box"][2] < 0.8 * t["size"]:
                continue                                  # a wall or a line under a label is not its plate
            if (t["mode"] == "SHAPE_DRAW_2D") != (b["mode"] == "SHAPE_DRAW_2D") and "SHAPE_DRAW_2D3D" not in (t["mode"], b["mode"]):
                continue
            bx0, bx1, by0, by1 = b["box"]
            if not (bx0 <= cx <= bx1 and by0 <= cy <= by1):
                continue
            if (bx1 - bx0) * (by1 - by0) < 1e-9:
                continue
            if best is None or (bx1 - bx0) * (by1 - by0) < (best["box"][1] - best["box"][0]) * (best["box"][3] - best["box"][2]):
                best = b
        if best is None:
            continue
        bx0, bx1, by0, by1 = best["box"]
        tol = max(0.5, 0.04 * t["size"])
        over = max(bx0 - x0, x1 - bx1, by0 - (y0 + 0.15 * t["size"]), (y0 + 0.95 * t["size"]) - by1)
        if over > tol:
            t["back"] = best["box"]
            found.append((t["owner"], t["name"], best["name"], repr(t["s"][:50]), round(x1 - x0, 1),
                          round(bx1 - bx0, 1), round(over, 1),
                          "text (%.1f..%.1f, %.1f..%.1f) on (%.1f..%.1f, %.1f..%.1f)" % (x0, x1, y0, y0 + t["size"], bx0, bx1, by0, by1)))
    return found


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print(__doc__.strip())
        return 0
    if len(sys.argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    path = find_alp(sys.argv[1])
    m = Model(path)
    zf, tf = zfight(m), textfit(m)
    print(f"== {os.path.basename(path)}: {len(m.solids)} 3D shapes, {len(m.texts)} texts, {m.skipped} with code skipped")
    for o, a, b, ax, v, ou, ov, *_ in zf:
        print(f"   Z-FIGHT  {o}: {a} x {b}  plane {ax}={v:g}  overlap {ou:.2f} x {ov:.2f}")
    for o, n, b, s, w, bw, over, where in tf:
        print(f"   TEXT FIT {o}: {n} {s} {w} wide, past its backing {b} ({bw} wide) by {over}")
        if "-v" in sys.argv:
            print("            " + where)
    print(f"TOTAL: {len(zf)} z-fights, {len(tf)} texts past their backing")


if __name__ == "__main__":
    raise SystemExit(main())
