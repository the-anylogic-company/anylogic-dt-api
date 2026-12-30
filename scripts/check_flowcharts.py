"""Check saved XML for flowchart leftovers that straight-link and canvas checks do not see.

Findings per agent:
- orphan block: a library flowchart block with no connectors and no reference from any code or parameter
  (typical after a rework deletes the middle of a chain and leaves its Enter, Sink or SelectOutput behind);
- open SelectOutput port: a wired SelectOutput with no connector on in, outT or outF. The model builds and fails on
  the first agent sent to an open branch. Blocks and connectors excluded from the build do not count;
- unfed Enter: an Enter that nothing calls (`<name>.take(...)`) and nothing references;
- dead-end Exit: an Exit with empty `On exit`, so agents leave the flowchart into nowhere;
- short Exit -> Enter bridge: an Exit that hands agents to an Enter placed forward within BRIDGE_MIN_PX;
  a plain connector does that job (Exit -> Enter is for loops back, row wraps and long jumps only).
  When several Exits merge into one Enter, the line is a review item ("flowchart review"), not a finding.

Usage: python check_flowcharts.py "<path to .alp>"   (also called by rules_check.py through findings(root))
"""
import math
import re
import sys
import xml.etree.ElementTree as ET

BRIDGE_MIN_PX = 300
# Library objects that legitimately have no connectors (settings, resources, fleets, networks).
NO_LINK_TYPES = {
    "ResourcePool", "TransporterFleet", "RailSettings", "PedConfiguration", "RoadNetworkDescriptor",
    "RoadNetwork", "MaterialHandlingSettings", "PedAreaDescriptor", "PedFlowStatistics", "AgentLink",
    "FluidSettings", "BatchSettings", "PedSettings", "TransporterControl",
}
LIB_PREFIX = "com.anylogic.libraries."
SELECT_OUTPUT = (LIB_PREFIX + "processmodeling", "SelectOutput")


def _code_texts(root):
    """All code/parameter text of the model, without element names and connector references."""
    skip = {"Name", "ItemName", "PackageName", "ClassName"}
    for el in root.iter():
        if el.tag not in skip and el.text and el.text.strip():
            yield el.text


def _in_build(element):
    return element.findtext("ExcludeFromBuild") != "true"


def select_output_findings(agent):
    """Open ports of each SelectOutput. Either end of a saved connector can hold the output port."""
    owner = agent.findtext("Name", "?")
    ports = {
        eo.findtext("Name"): set()
        for eo in agent.findall("EmbeddedObjects/EmbeddedObject")
        if _in_build(eo)
        and (eo.findtext("ActiveObjectClass/PackageName"), eo.findtext("ActiveObjectClass/ClassName")) == SELECT_OUTPUT
    }
    for con in agent.findall("Connectors/Connector"):
        for side in ("Source", "Target"):
            block = con.find(f"{side}EmbeddedObjectReference")
            if block is None or not _in_build(con) or block.findtext("ClassName", owner) != owner:
                continue
            ports.get(block.findtext("ItemName"), set()).add(con.findtext(f"{side}ConnectableItemReference/ItemName"))
    for name, wired in sorted(ports.items()):
        missing = [port for port in ("in", "outT", "outF") if port not in wired]
        if not wired:
            yield "flowcharts", f"{owner}.{name} (SelectOutput) is an orphan block: no connectors - wire or delete it"
        elif missing:
            yield "flowcharts", f"{owner}.{name} (SelectOutput) has no connector on {', '.join(missing)}"


def findings(root):
    code = "\n".join(_code_texts(root))
    for agent in root.iter("ActiveObjectClass"):
        aname = agent.findtext("Name", "?")
        eos = agent.findall("EmbeddedObjects/EmbeddedObject")
        if not eos:
            continue
        yield from select_output_findings(agent)
        blocks = {}
        for eo in eos:
            cls = eo.find("ActiveObjectClass")
            if cls is None:
                continue
            blocks[eo.findtext("Name")] = (
                cls.findtext("ClassName") or "?", cls.findtext("PackageName") or "", eo,
                float(eo.findtext("X") or 0), float(eo.findtext("Y") or 0),
            )
        degree = {}
        for con in agent.findall("Connectors/Connector"):
            for tag in ("SourceEmbeddedObjectReference", "TargetEmbeddedObjectReference"):
                n = con.findtext(f"{tag}/ItemName") or con.findtext(f".//{tag}//ItemName")
                if n:
                    degree[n] = degree.get(n, 0) + 1

        def refs(name):
            return len(re.findall(r"(?<![\w$])" + re.escape(name) + r"(?![\w$])", code))

        def on_exit_code(eo):
            for p in eo.iter("Parameter"):
                if p.findtext("Name") == "onExit":
                    return (p.findtext("Value/Code") or p.findtext("Value") or "").strip()
            return ""

        feeders = {}   # Enter name -> Exits that hand agents to it
        for name, (typ, pkg, eo, x, y) in blocks.items():
            if typ == "Exit":
                for target in set(re.findall(r"(?<![\w$])(\w+)\s*\.\s*take\s*\(", on_exit_code(eo))):
                    feeders.setdefault(target, []).append(name)

        for name, (typ, pkg, eo, x, y) in sorted(blocks.items()):
            if not pkg.startswith(LIB_PREFIX) or typ in NO_LINK_TYPES:
                continue
            links, used = degree.get(name, 0), refs(name)
            if links == 0 and used == 0 and (pkg, typ) != SELECT_OUTPUT:
                yield "flowcharts", f"{aname}.{name} ({typ}) is an orphan block: no connectors, no code reference - delete it"
            elif typ == "Enter" and used == 0:
                yield "flowcharts", f"{aname}.{name} (Enter) is never fed: nothing calls {name}.take(...)"
            if typ != "Exit":
                continue
            on_exit = on_exit_code(eo)
            if not on_exit:
                yield "flowcharts", f"{aname}.{name} (Exit) has empty On exit: agents leave the flowchart into nowhere"
                continue
            for target in re.findall(r"(?<![\w$])(\w+)\s*\.\s*take\s*\(", on_exit):
                t = blocks.get(target)
                if not t or t[0] != "Enter":
                    continue
                dx, dy = t[3] - x, t[4] - y
                dist = math.hypot(dx, dy)
                if dx >= 0 and dist < BRIDGE_MIN_PX:
                    many = len(feeders.get(target, [])) > 1
                    yield ("flowchart review" if many else "flowcharts"), (
                        f"{aname}.{name} -> {target}: short Exit -> Enter bridge ({dist:.0f} px forward"
                        f"{', one of %d Exits merging into it' % len(feeders[target]) if many else ''}); "
                        f"connect the blocks directly on right angles (straighten_links.route_right_angles)"
                    )


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print(__doc__.strip())
        return 0 if len(sys.argv) >= 2 else 2
    root = ET.parse(sys.argv[1]).getroot()
    found = []
    for category, text in findings(root):
        if category == "flowchart review":
            print(f"   REVIEW [flowcharts] {text}")
        else:
            found.append(text)
            print(f"[{category}] {text}")
    print(f"TOTAL: {len(found)} flowchart findings")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
