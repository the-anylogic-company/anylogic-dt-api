"""Machine-checkable QA gate for an AnyLogic model open in the IDE.
Reads the model through the API and its saved .alp through this script (never edited). Prints one line per finding;
"OK" lines only with -v. What it cannot judge (pictures, 3D, realism, texts) still needs screenshots.
Findings are defects that break a model anywhere. STYLE lines check the recommended presentation conventions of
SKILL.md section 2 (screen grid, welcome page, description, memory, fonts, Cloud readiness, straight links); they do
not count unless --house-style is given; --cloud counts only the Cloud-readiness notes (use it before an upload).
Usage: python rules_check.py "<model name>" [-v] [--house-style] [--cloud]"""
__author__ = "Aleksandr Safronov, simulation engineer"
import math
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _env import add_anylogic_path, find_alp, get_token  # noqa: E402
from check_flowcharts import findings as flowchart_findings  # noqa: E402
from check_people_anim import findings as pose_findings  # noqa: E402
from check_presentations import findings as presentation_findings  # noqa: E402
from check_saved_model import duplicate_id_findings  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print(__doc__.strip())
        return 0
    if len(sys.argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2

    add_anylogic_path()
    from anylogic_design_time_api import Workspace

    name = sys.argv[1]
    verbose = "-v" in sys.argv
    house = "--house-style" in sys.argv
    cloud_gate = "--cloud" in sys.argv
    m = Workspace(get_token()).getModel(name)
    issues = []

    def bad(rule, text):
        issues.append(f"[{rule}] {text}")

    def style(rule, text):
        if house or (cloud_gate and rule == "cloud"):
            bad(rule, text)
        else:
            issues.append(f"   STYLE [{rule}] {text}")

    def ok(text):
        if verbose:
            print("   ok", text)

    # ---- the saved file
    alp = find_alp(name)
    t = ""
    root = None
    if alp:
        try:
            with open(alp, encoding="utf-8") as fh:
                t = fh.read()
            root = ET.fromstring(t)
        except (OSError, UnicodeError, ET.ParseError) as exc:
            bad("saved model", f"Cannot read {alp}: {exc}")
    else:
        bad("saved model", f"No .alp file found for {name!r}")
    print(f"== {name}  ({alp})")

    # Model naming: avoid numbered placeholders
    if re.fullmatch(r"Model\d+", name):
        style("names", f"the model is named by a number ({name}); rename model, package, file, and folder")
    pkg = re.search(r"<JavaPackageName><!\[CDATA\[([^\]]+)", t)
    if pkg and re.search(r"model\d+", pkg.group(1)):
        style("names", f"numbered Java package {pkg.group(1)}")
    for mm in sorted(set(re.findall(r"\bModel\d+\b", t))):
        if mm != name:
            style("names", f"'{mm}' appears in the model's texts or code")

    # Description, memory, fonts
    desc = str(m.getDescription() or "")
    if len(desc) < 80:
        style("description", f"model description is short or empty ({len(desc)} chars; expected >= 80)")
    else:
        ok("description")
    for mem in re.findall(r"<MaximumMemory>(\d+)</MaximumMemory>", t):
        if int(mem) > 1024:
            style("memory", f"an experiment has {mem} MB (> 1024 MB)")
    fonts = set(re.findall(r"<Font>\s*<Name><!\[CDATA\[([^\]]+)\]\]></Name>", t))
    alien = fonts - {"SansSerif", "Serif", "Monospaced", "Dialog", "DialogInput", "monospace"}
    if alien:
        style("fonts", f"fonts other than platform aliases: {sorted(alien)}")
    if re.search(r"<Font>\s*<Name>[^<]*</Name>\s*<Size>\d+</Size>\s*<Style>[23]</Style>", t):
        style("fonts", "italic font used")

    # Experiments: welcome page, view areas
    for e in m.getExperiments():
        en, et = e.getName(), e.item.typeName()
        kids = list(e.getChildren())
        vas = [k for k in kids if k.item.typeName() == "ViewArea"]
        setup = ""
        try:
            setup = e.getInitialSetupCode() or ""
        except Exception:
            pass
        if not vas:
            style("experiments", f"experiment {en} has no view area (opens zoomed in)")
        elif not any(f"{v.getName()}.navigateTo()" in setup for v in vas):
            style("experiments", f"experiment {en}: Initial setup does not navigate to its view area")
        if et == "SimulationExperiment":
            if len([k for k in kids if k.item.typeName() in ("Text", "Slider", "RadioButtons")]) < 4:
                style("welcome", f"Simulation {en} has no welcome page")
            try:
                if e.isBypassInitialScreen():
                    style("welcome", f"Simulation {en}: 'Skip experiment screen' is on")
            except Exception:
                pass

    # Main.StartupCode must navigate to a screen so pressing Run leaves the welcome page
    try:
        st = m.getAgent("Main").getStartupCode() or ""
        sims = [e for e in m.getExperiments() if e.item.typeName() == "SimulationExperiment"]
        navigates = re.search(r"navigateTo|goTo\(|showCamera|show3D|showPlan|mapView", st)
        if sims and "navigateTo" in (sims[0].getInitialSetupCode() or "") and not navigates:
            style("welcome", "Main's On startup navigates to no screen: after Run the window stays on the welcome page")
    except Exception:
        pass

    # Cloud: run configuration, outputs, Cloud-neutral Main checks
    rc = m.getRunConfiguration()
    ins, outs = [i.getName() for i in rc.getInputs()], [o.getName() for o in rc.getOutputs()]
    if not ins:
        style("cloud", "run configuration has no inputs")
    if not outs:
        style("cloud", "run configuration has no outputs")
    try:
        if str(rc.getStopOption()).startswith("Stop at specified time") and abs(float(rc.getFinalTime()) - 100.0) < 1e-6:
            style("cloud", "run configuration stops at the default time 100")
    except Exception:
        pass
    n_out = len(re.findall(r"<Output>", t))
    if n_out == 0:
        style("cloud", "no Output elements in the model")
    if "new DynamicEvent" in t and "super.execute()" not in t:
        bad("cloud", "anonymous 'new DynamicEvent(...)' without super.execute() hangs Engine.stop() in Cloud/sweeps")
    if "setRealTimeMode(true)" in t and "getRealTimeMode()" not in t:
        bad("cloud", "unguarded setRealTimeMode(true) without getRealTimeMode() check can stall headless Cloud runs")
    if re.search(r"new\s+ExcelFile\s*\(", t):
        res_m = re.search(r"<ModelResources>.*?</ModelResources>", t, re.S)
        has_res = bool(res_m and ".xlsx" in res_m.group(0))
        has_fallback = bool(re.search(r"Base64|GZIPInputStream|loadEmbedded", t))
        if not has_res and not has_fallback:
            bad("cloud", "new ExcelFile(...) in code without ModelResources entry or embedded Base64 fallback will fail in Cloud")
    ok(f"cloud inputs {ins} outputs {outs}")

    # No external machine paths, no temporary capture/debug hooks
    for pat, what in (
        (r"[A-Za-z]:\\+Users\\+", "hardcoded Windows user path in model"),
        (r"(?:/Users/|/home/)[A-Za-z0-9._-]+/", "hardcoded Unix user path in model"),
        (r"//[^\n]*\(temporary\)", "temporary capture/debug hook left in model code (marker: // <tool> (temporary))"),
    ):
        if re.search(pat, t):
            bad("leftovers", what)

    # Canvas audit
    r = subprocess.run([sys.executable, "-B", os.path.join(HERE, "audit_canvas.py"), name], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    lines = [x for x in r.stdout.splitlines() if re.search(r"OVERLAP|OUTSIDE|NO VIEW|NO WELCOME|TOTAL", x)]
    total = [x for x in lines if "TOTAL" in x]
    if not total:
        bad("canvas", "audit_canvas.py failed: " + r.stderr.strip()[-200:])
    if total and "0 outside the view areas, 0 overlaps" not in total[0]:
        style("canvas", total[0].strip())
        for x in lines[:12]:
            if "TOTAL" not in x:
                issues.append("      " + x.strip())

    # Straight flowchart links
    r = subprocess.run([sys.executable, "-B", os.path.join(HERE, "straighten_links.py"), name], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    sl = [x for x in r.stdout.splitlines() if x.startswith("SLANTED")]
    if not any(x.startswith("TOTAL") for x in r.stdout.splitlines()):
        bad("flowcharts", "straighten_links.py failed: " + r.stderr.strip()[-200:])
    for x in sl[:12]:
        style("flowcharts", x[8:].strip() + " (straighten_links.straighten)")

    # Duplicate Ids; orphan blocks, open SelectOutput ports, unfed Enters, dead-end Exits, short bridges (saved file)
    if root is not None:
        for category, description in duplicate_id_findings({os.path.basename(alp): root}):
            bad(category, description)
        for category, description in flowchart_findings(root):
            if category == "flowchart review":
                issues.append(f"   REVIEW [flowcharts] {description}")
            else:
                bad(category, description)

    # 3D z-fighting and text-on-plate fit
    r = subprocess.run([sys.executable, "-B", os.path.join(HERE, "check_3d.py"), alp or name], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    lines = r.stdout.splitlines()
    total = [x for x in lines if x.startswith("TOTAL")]
    if not total:
        bad("3d", "check_3d.py failed: " + r.stderr.strip()[-200:])
    elif not total[0].startswith("TOTAL: 0 z-fights, 0 texts"):
        bad("3d", total[0] + " (fix_3d.py, fit_texts.py)")
        for x in [x for x in lines if "Z-FIGHT" in x or "TEXT FIT" in x][:8]:
            issues.append("      " + x.strip())

    # Design-time rotations given in radians instead of degrees
    r = subprocess.run([sys.executable, "-B", os.path.join(HERE, "fix_rotations.py"), alp or name, "--dry"], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    tot = [x for x in r.stdout.splitlines() if x.startswith("TOTAL")]
    if not tot:
        bad("3d", "fix_rotations.py failed: " + r.stderr.strip()[-200:])
    elif not tot[0].startswith("TOTAL: 0 "):
        bad("3d", tot[0] + " (fix_rotations.py)")

    if root is not None:
        for severity, description in pose_findings(root):
            if severity == "finding":
                bad("3d", description)
            else:
                issues.append(f"   REVIEW [3d] {description}")
        try:
            for category, description in presentation_findings(root):
                if category == "block preview review":
                    issues.append(f"   REVIEW [block preview] {description}")
                else:
                    bad(category, description)
        except ValueError as exc:
            bad("block preview", f"Invalid shape or view coordinates: {exc}")

    # MHL ConveyorSpur 3D geometry check (angle in [45, 135] deg and branch end clear outside main edge)
    if root is not None and "<ConveyorSpur>" in t:
        try:
            for _ao in root.iter("ActiveObjectClass"):
                _spurs = {}
                for _c in _ao.iter("Conveyor"):
                    for _sp in _c.iter("ConveyorSpur"):
                        _spurs[_sp.findtext("Id")] = (_c, _sp)
                if not _spurs:
                    continue
                _sr = _ao.find(".//ScaleRuler")
                _ppm = 10.0
                if _sr is not None:
                    _len = float(_sr.findtext("Length") or 100.0)
                    _ml = float(_sr.findtext("ModelLength") or 10.0)
                    _lu = _sr.findtext("LengthUnits") or "METER"
                    _u = {"METER": 1.0, "MILLIMETER": 0.001, "CENTIMETER": 0.01, "FOOT": 0.3048}.get(_lu, 1.0)
                    if _ml > 0:
                        _ppm = _len / (_ml * _u)

                def _w_px(_el):
                    _wv = _el.find("./Width/Value")
                    _wu = _el.find("./Width/Unit")
                    if _wv is None:
                        return 1.0 * _ppm
                    _um = {"METER": 1.0, "MILLIMETER": 0.001, "CENTIMETER": 0.01, "PIXEL": 1.0 / _ppm}.get(
                        _wu.text if _wu is not None else "METER", 1.0
                    )
                    return float(_wv.text) * _um * _ppm

                for _c in _ao.iter("Conveyor"):
                    for _attr in ("SourceId", "TargetId"):
                        _sid = _c.attrib.get(_attr)
                        if not _sid or _sid not in _spurs:
                            continue
                        _pc, _sp = _spurs[_sid]
                        _px, _py = float(_pc.findtext("X")), float(_pc.findtext("Y"))
                        _pw = _w_px(_pc)
                        _bx, _by = float(_c.findtext("X")), float(_c.findtext("Y"))
                        _bw = _w_px(_c)
                        _pts = [(float(p.findtext("X")), float(p.findtext("Y"))) for p in _c.findall("./Points/Point")]
                        _anc = [(_bx + _pts[i][0], _by + _pts[i][1]) for i in range(0, len(_pts), 3)]
                        if len(_anc) < 2:
                            continue
                        if _attr == "SourceId":
                            _p0, _p1 = _anc[0], _anc[1]
                            _dx, _dy = _p1[0] - _p0[0], _p1[1] - _p0[1]
                        else:
                            _p0, _p1 = _anc[-1], _anc[-2]
                            _dx, _dy = _p0[0] - _p1[0], _p0[1] - _p1[1]
                        _ang = math.degrees(math.atan2(_dy, _dx))
                        _ppts = [(float(p.findtext("X")), float(p.findtext("Y"))) for p in _pc.findall("./Points/Point")]
                        _panc = [(_px + _ppts[i][0], _py + _ppts[i][1]) for i in range(0, len(_ppts), 3)]
                        _best_d, _best_ang = 1e9, 0.0
                        for _i in range(len(_panc) - 1):
                            _ax, _ay = _panc[_i]
                            _cx, _cy = _panc[_i + 1]
                            _vx, _vy = _cx - _ax, _cy - _ay
                            _l2 = _vx * _vx + _vy * _vy
                            if _l2 < 1e-6:
                                continue
                            _tt = max(0.0, min(1.0, ((_p0[0] - _ax) * _vx + (_p0[1] - _ay) * _vy) / _l2))
                            _dd = math.hypot(_p0[0] - (_ax + _tt * _vx), _p0[1] - (_ay + _tt * _vy))
                            if _dd < _best_d:
                                _best_d = _dd
                                _best_ang = math.degrees(math.atan2(_vy, _vx))
                        _rel = abs((_ang - _best_ang + 180.0) % 360.0 - 180.0)
                        _edge_gap = _best_d - _pw / 2.0
                        _min_gap = (_bw / 2.0) * abs(math.cos(math.radians(_rel)))
                        if _rel < 44.0 or _rel > 136.0:
                            bad("mhl-spur", f"{_c.findtext('Name')} -> {_sp.findtext('Name')}: angle {_rel:.1f} deg outside [45, 135] deg")
                        if _edge_gap <= _min_gap + 0.5:
                            bad("mhl-spur", f"{_c.findtext('Name')} -> {_sp.findtext('Name')}: edge_gap={_edge_gap/_ppm:.2f}m ({_edge_gap:.1f}px) <= min={_min_gap/_ppm:.2f}m (3D spur breaks)")
        except Exception as _e:
            bad("mhl-spur", f"XML check failed: {_e}")

    for i in issues:
        print(i)
    n_findings = len([i for i in issues if i.startswith("[")])
    print(f"   {n_findings} findings")
    return 1 if n_findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
