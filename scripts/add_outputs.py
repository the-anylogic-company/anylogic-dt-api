"""Create Output elements on Main for the AnyLogic Cloud RunConfiguration.

Usage: python add_outputs.py config.json
config.json: {"model": "My Model", "pos": [x, y], "step": 28, "outputs": [[name, java_expr, description], ...]}.
Because the Design-Time API has no generated Output class yet, Output elements are created through ElementManager."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _env import add_anylogic_path, get_token  # noqa: E402


def main():
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print(__doc__.strip())
        return 0
    if len(sys.argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2

    add_anylogic_path()
    from anylogic_design_time_api import Workspace
    from anylogic_design_time_api.BaseWorkspaceElement import BaseWorkspaceElement
    from anylogic_design_time_api.generated import ShapeDrawModeEnum, Text

    with open(sys.argv[1], encoding="utf-8") as fh:
        cfg = json.load(fh)
    model_name = cfg["model"]
    pos = tuple(cfg["pos"])
    step = cfg.get("step", 28.0)
    outputs = [tuple(o) for o in cfg["outputs"]]

    ws = Workspace(get_token())
    model = ws.getModel(model_name)
    main_agent = model.getAgent("Main")
    lv = main_agent.getLevels()[0]

    x, y0 = pos
    head = main_agent.getLevel("cloudOutputsHeading")
    if head is None:
        head = Text.create(lv)
        head.setName("cloudOutputsHeading")
    ref = [c for c in lv.getChildren() if c.item.typeName() == "Text" and c.getText() == "Parameters"]
    head.setX(x)
    head.setY(y0)
    head.setText("Outputs (AnyLogic Cloud)")
    head.setDrawMode(ShapeDrawModeEnum.SHAPE_DRAW_2D)
    if ref:
        f = ref[0].getFont()
        head.setFont(f[0], f[1], f[2])
        head.setColor(ref[0].getColor())
    for k, (name, value, desc) in enumerate(outputs):
        e = main_agent.getLevel(name)
        if e is not None and e.item.typeName() != "Output":
            raise SystemExit(f"{name}: the name is taken by a {e.item.typeName()}; choose another output name")
        if e is None:
            e = BaseWorkspaceElement(ws, ws.workspace.getElementManager().createElement(main_agent.item, "Output"))
            e.setName(name)
        e.setPropertyValue("Value", e.getCodeValue(value))
        e.setPropertyValue("Type", "double")
        e.setPropertyValue("x", x + 5.0)
        e.setPropertyValue("y", y0 + 26.0 + step * k)
        e.setPropertyValue("Description", desc)
        print(name, e.getPropertyValue("Value"))
    rc = model.getRunConfiguration()
    rc.setOutputs([main_agent.getLevel(n) for n, *_ in outputs])
    print("RC outputs", [o.getName() for o in rc.getOutputs()])
    print(model.buildModel())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
