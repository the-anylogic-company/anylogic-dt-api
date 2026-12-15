"""Flag fixed poses on 3D people using a saved AnyLogic model.

Inspects recognized legacy people and figures that expose walk_left/walk_right.
Reports a fixed gait pose expression as a finding. For X/Y expressions with
fixed poses or legacy meshes, asks for visual review. Position expressions can
configure stationary figures, and movement may also be controlled in Java.

Usage: python -B check_people_anim.py <model.alp | model name>
"""
import argparse
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from _env import find_alp

OLD_PEOPLE = re.compile(
    r"(?:person|worker|nurse|doctor|man|woman|policeman|pilot|businessman|child|pedestrian)(?:_\d+)?\.dae",
    re.IGNORECASE,
)
GAIT_POSES = {"walk_left", "walk_right", "run_left", "run_right"}
JAVA_TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/', re.DOTALL)
FIXED_POSE = re.compile(r'(?:return\s+)?"([^"\\]*)"\s*;?')


def findings(root):
    for agent in root.iter("ActiveObjectClass"):
        presentation = agent.find("Presentation")
        if presentation is None:
            continue
        agent_name = agent.findtext("Name", "?")
        parents = {child: parent for parent in presentation.iter() for child in parent}
        for figure in presentation.iter("Figure3D"):
            name = figure.findtext("Name", "?")
            resource = figure.findtext("ResourceReference/ClassName") or figure.findtext("ClassName", "")
            basename = resource.replace("\\", "/").rsplit("/", 1)[-1]
            legacy = OLD_PEOPLE.fullmatch(basename)
            poses = {p.text for p in figure.findall("AnimationPose")}
            if not legacy and not {"walk_left", "walk_right"} <= poses:
                continue

            owner = figure
            positioned_by_code = False
            while owner is not None:
                if any(owner.findtext(axis, "").strip() for axis in ("XCode", "YCode")):
                    positioned_by_code = True
                    break
                owner = parents.get(owner)

            if legacy:
                if positioned_by_code:
                    yield "review", f"{agent_name}.{name}: {basename} is positioned by code; check whether it walks"
                continue

            code = figure.findtext("SelectedAnimationPoseCode", "")
            code = JAVA_TOKEN.sub(lambda token: " " if token.group().startswith("/") else token.group(), code).strip()
            literal = FIXED_POSE.fullmatch(code)
            pose = literal[1] if literal else figure.findtext("SelectedAnimationPose", "").strip()
            if literal and pose in GAIT_POSES:
                yield "finding", f"{agent_name}.{name}: pose expression holds the gait pose {pose!r}"
            elif positioned_by_code and (literal or not code):
                yield "review", f"{agent_name}.{name}: position set by code with saved pose {pose!r}; check whether it walks"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("model", help="saved .alp path or model name")
    arg = parser.parse_args().model
    path = arg if Path(arg).suffix.lower() == ".alp" else find_alp(arg)
    if path is None:
        parser.exit(1, f"Saved AnyLogic model not found: {arg}\n")
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError) as exc:
        parser.exit(1, f"Cannot read saved AnyLogic model {path}: {exc}\n")
    count = 0
    for severity, description in findings(root):
        if severity == "finding":
            print(f"STILL LEGS  {description}")
            count += 1
        else:
            print(f"REVIEW GAIT  {description}")
    print(f"TOTAL: {count} people with static pose findings")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
