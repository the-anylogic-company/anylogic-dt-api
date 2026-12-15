"""Editor-canvas audit of an AnyLogic model through the Design-Time API wrappers only.

For every agent type and experiment, reports:
  - elements outside all view areas (or outside the 1200 x 700 frame at (0, 0));
  - overlapping texts and labelled elements (parameters, variables, functions, events, populations, flowchart blocks);
  - experiments without a view area, and Simulation experiments without a welcome page.
Usage: python audit_canvas.py "<model name in the IDE>" [agent type ...]     (read-only)"""
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _env import add_anylogic_path, get_token  # noqa: E402

ICON = {"Parameter", "PlainVariable", "CollectionVariable", "Function", "Event", "DynamicEvent", "EmbeddedObject",
        "TableFunction", "Statechart", "Output", "DatabaseTableQuery"}
SKIP = {"Connector", "ParamValue", "GenericParameterSubstitute", "RecurringEventProperties", "GenericParameter",
        "EmbeddedObjectPresentation", "Level", "Group", "ViewArea", "PlotExpression", "DataItem", "HistogramExpression",
        "ColoredExpression", "MethodArgument", "GISPoint", "GISRoute", "ContainerLink", "Railyard", "Link", "Transition", "EntryPoint",
        "RailwayNetwork", "Network", "RoadNetwork", "ConveyorNetwork", "Port", "Flow",
        # Space markup (drawn as 2D/3D geometry, not as flowchart blocks with text labels above them)
        "RackStorage", "StackerCraneSystem", "Conveyor", "ConveyorSpur", "TransferTable", "Turntable",
        "TurnStation", "CustomStation", "Robot", "Crane", "OverheadCrane", "Lift",
        "Wall", "RectangleWall", "OvalWall", "TargetLine", "Path", "RectangleNode", "PolygonNode",
        "Road", "RoadJunction", "RoadStopline", "BusStop", "ParkingLot", "RailTrack", "RailStopline", "RailroadSwitch",
        "StorageTank", "Pipe", "BulkConveyorBelt", "EscalatorGroup", "Elevator", "Pathway"}
CONTAINERS = {"Level", "Group"}
CHART_AREA_TYPES = {"Plot", "TimePlot", "BarChart", "StackChart", "TimeStackChart", "PieChart",
                    "TimeColorChart", "Histogram", "Histogram2D"}


def val(f, default=None):
    """f() or default; f may be a missing attribute given as (obj, "name")."""
    try:
        if isinstance(f, tuple):
            f = getattr(f[0], f[1])
        return f()
    except Exception:
        return default


def _label_width(s, size=12.5):
    """Conservative editor pixel width for AnyLogic canvas labels (calibrated against IDE screenshots)."""
    scale = size / 12.5
    w = 0.0
    for ch in s:
        if ch.isupper() or ch in "MW@#%":
            w += 9.8 * scale
        elif ch in "ilIj1.,:;|! ":
            w += 5.0 * scale
        else:
            w += 8.0 * scale
    return w


def box(e, t, x, y):
    """(x0, y0, x1, y1, label) of what a person sees in the editor, or None."""
    if t == "Text":
        s = val((e, "getText"), "") or ""
        if not s.strip():
            return None          # an empty text is a runtime label (its text comes from code)
        font = val((e, "getFont"), ("", 10, 0)) or ("", 10, 0)
        size = float(font[1] or 10)
        lines = s.split("\n") or [""]
        w = max(_label_width(l, size) for l in lines)
        h = len(lines) * size * 1.35
        al = str(val((e, "getAlignment"), "") or "")
        x0 = x - w if "RIGHT" in al.upper() else x - w / 2 if "CENTER" in al.upper() else x
        return (x0, y, x0 + w, y + h, "text '" + s[:30].replace("\n", " ") + "'")
    name = val((e, "getName"), "") or ""
    if t in ICON:
        # Check if EmbeddedObject is a flowchart block (custom block) vs population / agent icon
        if t == "EmbeddedObject":
            has_ports = any(c.item.typeName() == "Port" for c in (val((e, "getChildren"), []) or []))
            if has_ports:
                lw = _label_width(name, 12.5)
                return (x - 4, y - 18, max(x + 62.0, x + lw), y + 40, f"{t} {name}")
            # Agent population / embedded agent icon: icon + name + " [..]"
            lw = _label_width(name + " [..]", 12.5)
            return (x - 8, y - 8, x + 16 + lw, y + 12, f"{t} {name}")
        # Parameter / Variable / Function / Event / Output: icon at (x, y) and name to its right
        lw = _label_width(name, 12.5)
        return (x - 8, y - 8, x + 16 + lw, y + 12, f"{t} {name}")
    if t in SKIP:
        return None
    w, h = val((e, "getWidth")), val((e, "getHeight"))
    if isinstance(w, (int, float)) and isinstance(h, (int, float)) and w and h and t not in ("Rectangle", "Image", "Window3D",
                                                                                           "Line", "Polyline", "Oval"):
        # These DT API wrappers return the plot area dimensions. Axis labels and legends use the surrounding margins.
        if t in CHART_AREA_TYPES:
            x_offset = val((e, "getXOffset"))
            y_offset = val((e, "getYOffset"))
            if isinstance(x_offset, (int, float)):
                x += x_offset
            if isinstance(y_offset, (int, float)):
                y += y_offset
        return (x, y, x + w, y + h, f"{t} {name}")
    if t in ("PointNode", "RoadNode", "Attractor"):
        try:                                   # a node whose name is not shown draws no label
            if hasattr(e, "isShowLabel") and not e.isShowLabel():
                return None
        except Exception:
            pass
        lw = _label_width(name, 11.5)
        return (x - lw / 2, y - 18, x + lw / 2, y + 6, f"{t} {name}")
    if t[:1].isupper() and t not in ("Rectangle", "Line", "Polyline", "Oval", "Arc", "Curve", "Image", "Window3D",
                                     "RoundRectangle", "Camera3D", "Light3D", "Object3D"):
        # AnyLogic flowchart block: icon ~40x24 at (x, y) with its name left-aligned above the icon (x-2 .. x+lw)
        lw = _label_width(name, 12.5)
        return (x - 4, y - 18, max(x + 42, x + lw), y + 26, f"{t} {name}")
    return None


def walk(e, ox, oy, out, depth=0, lvl=""):
    for c in val((e, "getChildren"), []) or []:
        t = c.item.typeName()
        if t in ("GISPoint", "GISRoute", "Connector"):
            continue
        x, y = val((c, "getX")), val((c, "getY"))
        if t == "ViewArea":
            out["views"].append((c.getName(), x + ox, y + oy, val((c, "getWidth"), 1200) or 1200, val((c, "getHeight"), 700) or 700))
            continue
        if x is None or y is None:
            continue
        out["items"].append((t, c, x + ox, y + oy, lvl))
        if t in CONTAINERS and depth < 3:
            if t == "Group":
                try:
                    xc = c.getPropertyValue("x Code") or ""
                    yc = c.getPropertyValue("y Code") or ""
                except Exception:
                    xc = yc = ""
                if str(xc).strip() or str(yc).strip():
                    continue                                 # dynamic moving group: static (0,0) does not reflect runtime layout
            walk(c, ox + (x if t == "Group" else 0), oy + (y if t == "Group" else 0), out, depth + 1,
                 c.getName() if t == "Level" else lvl)      # texts of different floors (levels) never meet


def inside(b, views):
    x0, y0, x1, y1 = b[:4]
    for _, vx, vy, vw, vh in views:
        if x0 >= vx - 2 and y0 >= vy - 2 and x1 <= vx + vw + 2 and y1 <= vy + vh + 2:
            return True
    return False


def audit(owner, kind):
    out = {"views": [], "items": []}
    walk(owner, 0.0, 0.0, out)
    views = out["views"] or [("(frame)", 0.0, 0.0, 1200.0, 700.0)]
    boxes = []
    for t, c, x, y, lvl in out["items"]:
        if t in ("Text", "Group"):
            dm = str(val((c, "getDrawMode"), "") or "")
            if dm.endswith("3D") and "2D" not in dm:
                continue                                    # a 3D-only sign does not share the plan with 2D labels
        b = box(c, t, x, y)
        if b:
            boxes.append(b + (lvl,))
    outside = [b for b in boxes if not inside(b, views)]
    over = []
    # Default level (first Level on agent) shares the editor 2D canvas with agent-level logic elements (lvl == "");
    # only distinct multi-floor Levels (e.g. groundLevel vs upperLevel) are separated!
    lvls = [c.getName() for c in (val((owner, "getChildren"), []) or []) if c.item.typeName() == "Level"]
    default_lvl = lvls[0] if lvls else "level"
    def same_plane(la, lb):
        na = "" if la == default_lvl else la
        nb = "" if lb == default_lvl else lb
        return na == nb
    lab = boxes
    for i in range(len(lab)):
        for j in range(i + 1, len(lab)):
            a, b = lab[i], lab[j]
            if not same_plane(a[5], b[5]):
                continue
            ix = min(a[2], b[2]) - max(a[0], b[0])
            iy = min(a[3], b[3]) - max(a[1], b[1])
            if ix > 2 and iy > 2:
                over.append((a, b))
    name = val((owner, "getName"), "?")
    print(f"\n== {kind} {name}: {len(boxes)} labelled elements, view areas: "
          + (", ".join(f"{v[0]}({v[1]:.0f},{v[2]:.0f})" for v in out['views']) or "none (frame 0,0 1200x700 used)"))
    for b in outside[:40]:
        print(f"   OUTSIDE  {b[4]:45s} at ({b[0]:.0f}, {b[1]:.0f})-({b[2]:.0f}, {b[3]:.0f})")
    if len(outside) > 40:
        print(f"   ... and {len(outside) - 40} more outside")
    for a, b in over[:40]:
        print(f"   OVERLAP  {a[4]:40s} ({a[0]:.0f},{a[1]:.0f}) x {b[4]:40s} ({b[0]:.0f},{b[1]:.0f})")
    if len(over) > 40:
        print(f"   ... and {len(over) - 40} more overlaps")
    return out, outside, over


def main():
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print(__doc__.strip())
        return 0
    if len(sys.argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    add_anylogic_path()
    from anylogic_design_time_api import Workspace

    ws = Workspace(get_token())
    model = ws.getModel(sys.argv[1])
    only = set(sys.argv[2:])

    total_out = total_over = 0
    for a in model.getAgents():
        if only and a.getName() not in only:
            continue
        _, o, v = audit(a, "agent type")
        total_out += len(o)
        total_over += len(v)
    for e in model.getExperiments():
        if only and e.getName() not in only:
            continue
        out, o, v = audit(e, "experiment")
        total_out += len(o)
        total_over += len(v)
        if not out["views"]:
            print("   NO VIEW AREA: the window opens zoomed in")
        if e.item.typeName() == "SimulationExperiment" and len(out["items"]) < 5:
            print("   NO WELCOME PAGE: only", [i[1].getName() for i in out["items"]])
    print(f"\nTOTAL: {total_out} outside the view areas, {total_over} overlaps")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
