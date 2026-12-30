"""Tests for the saved-model checks on small synthetic XML. No IDE needed: python -B -m unittest discover -s tests"""
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_flowcharts as flow  # noqa: E402
import check_presentations as views  # noqa: E402
import check_saved_model as saved  # noqa: E402

PML = "com.anylogic.libraries.processmodeling"
OFF = "<ExcludeFromBuild>true</ExcludeFromBuild>"


def block(name, kind, package=PML, extra=""):
    return (f"<EmbeddedObject><Name>{name}</Name>{extra}<ActiveObjectClass><PackageName>{package}</PackageName>"
            f"<ClassName>{kind}</ClassName></ActiveObjectClass></EmbeddedObject>")


def link(source, target, extra=""):
    ends = "".join(
        f"<{side}EmbeddedObjectReference><ItemName>{end.split('.')[0]}</ItemName></{side}EmbeddedObjectReference>"
        f"<{side}ConnectableItemReference><ItemName>{end.split('.')[1]}</ItemName></{side}ConnectableItemReference>"
        for side, end in (("Source", source), ("Target", target)))
    return f"<Connector>{extra}{ends}</Connector>"


def agent(body, name="Main"):
    return f"<ActiveObjectClass><Name>{name}</Name>{body}</ActiveObjectClass>"


def model(agents, extra=""):
    return (f"<AnyLogicWorkspace><Model><JavaPackageName>demo</JavaPackageName>"
            f"<ActiveObjectClasses>{agents}</ActiveObjectClasses>{extra}</Model></AnyLogicWorkspace>")


def texts(findings):
    return [text for _, text in findings]


FEED, TRUE = link("choose.in", "arrivals.out"), link("choose.outT", "passEnd.in")
FALSE = link("failEnd.in", "choose.outF")
BLOCKS = block("arrivals", "Source") + block("passEnd", "Sink") + block("failEnd", "Sink")


class DuplicateIds(unittest.TestCase):
    def ids(self, body):
        return texts(saved.duplicate_id_findings({"demo.alp": ET.fromstring(f"<Model>{body}</Model>")}))

    def test_names_both_elements(self):
        found = self.ids("<A><Id>417</Id><Name>first</Name></A><B><Id>00417</Id><Name>second</Name></B>")
        self.assertEqual(len(found), 1)
        self.assertIn("first", found[0])
        self.assertIn("second", found[0])

    def test_large_ids_stay_distinct(self):
        self.assertEqual(self.ids("<A><Id>9007199254740992</Id></A><B><Id>9007199254740993</Id></B>"), [])

    def test_zero_and_reference_fields(self):
        self.assertEqual(self.ids("<A><Id>5</Id><PresentationId>5</PresentationId></A><B><Id>0</Id></B><C><Id>0</Id></C>"), [])

    def test_experiments_refer_to_parameters_by_id(self):
        parameter = "<Variable><Id>7</Id><Name>speed</Name></Variable>"
        for experiment in (
            "<ParamVariationExperiment><FreeformParamValue><Id>7</Id></FreeformParamValue>"
            "<RangeVariationParamValue><Id>7</Id></RangeVariationParamValue></ParamVariationExperiment>",
            "<OptimizationExperiment><Parameter><Id>7</Id></Parameter></OptimizationExperiment>",
        ):
            self.assertEqual(self.ids(parameter + experiment), [])

    def test_copied_block_parameters_repeat_nested_ids(self):
        value = "<PredefParamValue><Id>6</Id></PredefParamValue><Value><Id>8</Id><EntityEmbeddedObject><Id>9</Id></EntityEmbeddedObject></Value>"
        self.assertEqual(self.ids(value * 2), [])

    def test_stop_line_descriptor_saved_twice(self):
        descriptor = "<EmbeddedObject><Id>58</Id></EmbeddedObject>"
        self.assertEqual(self.ids(f"<RailStopline>{descriptor * 2}</RailStopline>"), [])
        self.assertEqual(len(self.ids(f"<RailStopline>{descriptor}</RailStopline>" * 2)), 1)


class SelectOutputPorts(unittest.TestCase):
    def ports(self, links, choose=None):
        body = f"<EmbeddedObjects>{BLOCKS}{choose or block('choose', 'SelectOutput')}</EmbeddedObjects>"
        return texts(flow.select_output_findings(ET.fromstring(agent(f"{body}<Connectors>{links}</Connectors>"))))

    def test_either_drawing_direction(self):
        self.assertEqual(self.ports(FEED + TRUE + FALSE), [])
        self.assertEqual(self.ports(FEED + TRUE + link("choose.outF", "failEnd.in")), [])

    def test_three_connectors_with_an_open_branch(self):
        found = self.ports(FEED + TRUE + link("failEnd.in", "choose.outT"))
        self.assertEqual(found, ["Main.choose (SelectOutput) has no connector on outF"])

    def test_excluded_connector_leaves_the_branch_open(self):
        self.assertEqual(len(self.ports(FEED + TRUE + link("failEnd.in", "choose.outF", OFF))), 1)

    def test_excluded_and_other_blocks_are_skipped(self):
        for choose in (block("choose", "SelectOutput", extra=OFF), block("choose", "SelectOutput5"),
                       block("choose", "SelectOutput", "local")):
            self.assertEqual(self.ports(FEED + TRUE, choose), [])

    def test_all_connectors_excluded_counts_as_unwired(self):
        found = self.ports(link("choose.in", "arrivals.out", OFF))
        self.assertEqual(len(found), 1)
        self.assertIn("orphan", found[0])

    def test_unwired_block_is_reported_once_as_orphan(self):
        body = f"<EmbeddedObjects>{block('choose', 'SelectOutput')}</EmbeddedObjects>"
        found = texts(flow.findings(ET.fromstring(model(agent(body)))))
        self.assertEqual(len(found), 1)
        self.assertIn("orphan", found[0])


class Drawings(unittest.TestCase):
    def own(self, claims, drawings, place="Presentation"):
        objects = "".join(f"<EmbeddedObject><Name>{n}</Name><PresentationId>{i}</PresentationId></EmbeddedObject>"
                          for n, i in claims)
        shapes = "".join(f"<EmbeddedObjectPresentation><Id>{i}</Id><Name>{n}</Name></EmbeddedObjectPresentation>"
                         for n, i in drawings)
        body = f"<EmbeddedObjects>{objects}</EmbeddedObjects><{place}><Level><Group>{shapes}</Group></Level></{place}>"
        return texts(views.findings(ET.fromstring(model(agent(body)))))

    def test_renamed_and_grouped_drawing_still_matches(self):
        self.assertEqual(self.own([("unit", 72), ("bare", 0)], [("panel", 72)]), [])

    def test_shapes_section_of_older_files(self):
        self.assertEqual(self.own([("unit", 72)], [("panel", 72)], "Shapes"), [])

    def test_both_sides_of_a_broken_link(self):
        found = self.own([("unit", 72)], [("panel", 73)])
        self.assertEqual(len(found), 2)
        self.assertIn("Main.panel has no linked population", found[0])
        self.assertIn("Main.unit points to a missing drawing 72", found[1])

    def test_shared_drawing_names_both_objects(self):
        self.assertEqual(self.own([("a", 72), ("b", 72)], [("panel", 72)]), ["Main.a, Main.b share drawing 72"])


class SplitModel(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.write("Demo.alpx", "<Model><Id>1</Id><JavaPackageName>demo</JavaPackageName></Model>")
        level = "<Presentation><Level><Name>level</Name><Presentation/></Level></Presentation>"
        self.write("_alp/Agents/Main/AOC.Main.xml", agent("<EmbeddedObjects/>" + level))

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_checks_read_all_files(self):
        self.write("_alp/Agents/Main/EmbeddedObjects.xml", f"<EmbeddedObjects><EmbeddedObject><Id>1</Id><Name>unit</Name>"
                   f"<PresentationId>72</PresentationId></EmbeddedObject>{BLOCKS}{block('choose', 'SelectOutput')}</EmbeddedObjects>")
        self.write("_alp/Agents/Main/Connectors.xml", f"<Connectors>{FEED}{TRUE}</Connectors>")
        self.write("_alp/Agents/Main/Levels/Level.level.xml", "<Presentation/>")
        self.assertEqual([category for category, _ in saved.check(self.path)], ["duplicate id", "flowcharts", "presentation"])
        self.assertEqual(len(saved.check(self.path, ids_only=True)), 1)

    def test_missing_agent_file_is_incomplete(self):
        self.write("_alp/Agents/Station/EmbeddedObjects.xml", "<EmbeddedObjects/>")
        with self.assertRaisesRegex(ValueError, "no AOC file in Station"):
            saved.check(self.path, ids_only=True)

    def test_reference_to_a_lost_agent_is_incomplete(self):
        self.write("_alp/Experiments.xml", '<Experiments><SimulationExperiment ActiveObjectClassId="5"/></Experiments>')
        with self.assertRaisesRegex(ValueError, "no file for agent Id 5"):
            saved.check(self.path, ids_only=True)

    def test_missing_part_is_incomplete_not_clean(self):
        with self.assertRaisesRegex(ValueError, "missing .*EmbeddedObjects.xml"):
            saved.check(self.path)


if __name__ == "__main__":
    unittest.main()
