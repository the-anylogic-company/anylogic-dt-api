"""Offline checks for one saved model, .alp or split .alpx. Reads the files only; no IDE or connector needed.

- duplicate Id: two elements declare the same Id, typically after a Git merge of two branches. The model builds and
  runs, but the Design-Time API returns the first element for both, so an edit lands in the wrong one;
- open SelectOutput ports (check_flowcharts.py);
- embedded objects and drawings that lost each other (check_presentations.py).

Resolve a duplicate in the editor (recreate one of the two elements) and check again; never renumber Ids in the file.
Keep an .alpx next to its own complete _alp folder.

Usage: python check_saved_model.py "<path to .alp or .alpx>" [--ids-only]
Exit code: 0 no findings, 1 findings, 2 an unreadable file or a missing agent, block, connector or level file.
"""
import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from check_flowcharts import select_output_findings
from check_presentations import ownership_findings

# Elements whose own <Id> refers to another element or repeats inside a copied block parameter.
NOT_DECLARATIONS = {
    "FreeformParamValue", "RangeVariationParamValue", "GISRegionIds", "PredefParamValue",
    "EntityEmbeddedObject", "InitializationDatabaseTableQuery", "Value", "DefaultValue",
}


def _declarations(node, path, in_experiment=False):
    """(Id, location) of every element that declares its own Id."""
    in_experiment = in_experiment or node.tag.endswith("Experiment")
    refers = node.tag in NOT_DECLARATIONS or (in_experiment and node.tag == "Parameter")
    text = (node.findtext("Id") or "").strip()
    if text.isdecimal() and int(text) and not refers:
        yield int(text), f"{path} {node.findtext('Name') or ''}".rstrip()
    seen = set()
    for child in node:
        if node.tag == "RailStopline" and child.tag == "EmbeddedObject":
            copy = ET.tostring(child).strip()  # the IDE can save a stop line's unnamed descriptor twice
            if copy in seen:
                continue
            seen.add(copy)
        yield from _declarations(child, f"{path}/{child.tag}", in_experiment)


def duplicate_id_findings(documents):
    """documents: {file name: XML root} of one model."""
    first = {}
    for filename, root in documents.items():
        for key, place in _declarations(root, f"{filename}:{root.tag}"):
            if key in first:
                yield "duplicate id", f"Id {key}: {first[key]} and {place}"
            first.setdefault(key, place)


def read_model(path):
    """{relative file name: XML root} for an .alp, or for an .alpx with its _alp folder."""
    path = Path(path)
    files = [path]
    if path.suffix.lower() == ".alpx":
        files += sorted((path.parent / "_alp").rglob("*.xml"))
        if len(files) == 1:
            raise ValueError(f"no XML files in {path.parent / '_alp'}")
        if len(list(path.parent.glob("*.alpx"))) > 1:
            raise ValueError("several .alpx files share one _alp folder")
        for folder in (path.parent / "_alp" / "Agents").iterdir():
            if folder.is_dir() and not list(folder.glob("AOC.*.xml")):
                raise ValueError(f"no AOC file in {folder.name}")
    documents = {}
    for file in files:
        name = file.relative_to(path.parent).as_posix()
        try:
            documents[name] = ET.parse(file).getroot()
        except ET.ParseError as exc:
            raise ValueError(f"{name}: {exc}") from exc
    if documents[path.name].find(".//JavaPackageName") is None:
        raise ValueError(f"{path.name} is not a saved AnyLogic model")
    if len(files) > 1:
        used = {el.get("ActiveObjectClassId") for root in documents.values() for el in root.iter()} - {None}
        lost = used - {root.findtext("Id") for root in documents.values() if root.tag == "ActiveObjectClass"}
        if lost:
            raise ValueError(f"no file for agent Id {', '.join(sorted(lost))}")
    return documents


def agents(documents):
    """ActiveObjectClass elements; for an .alpx, with their blocks, connectors and levels put back in place."""
    result = []
    for name, root in documents.items():
        if root.tag != "ActiveObjectClass":
            result += root.findall(".//ActiveObjectClasses/ActiveObjectClass")
            continue
        folder = name.rpartition("/")[0]
        parts = [(root, tag, f"{folder}/{tag}.xml") for tag in ("EmbeddedObjects", "Connectors")]
        parts += [(level, "Presentation", f"{folder}/Levels/Level.{level.findtext('Name')}.xml")
                  for level in root.findall("Presentation/Level")]
        for parent, tag, file in parts:
            marker = parent.find(tag)
            if file in documents:
                if marker is not None:
                    parent.remove(marker)
                parent.append(documents[file])
            elif marker is not None and not len(marker):
                raise ValueError(f"missing {file}")
        result.append(root)
    if not result:
        raise ValueError("no agents found")
    return result


def check(path, ids_only=False):
    documents = read_model(path)
    found = list(duplicate_id_findings(documents))
    if not ids_only:
        for agent in agents(documents):
            found += select_output_findings(agent)
            found += ownership_findings(agent)
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model")
    parser.add_argument("--ids-only", action="store_true", help="only look for duplicate Ids")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        found = check(args.model, args.ids_only)
    except (OSError, ValueError) as exc:
        print(f"INCOMPLETE: {exc}", file=sys.stderr)
        return 2
    for category, text in found:
        print(f"[{category}] {text}")
    print(f"TOTAL: {len(found)} saved-model findings")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
