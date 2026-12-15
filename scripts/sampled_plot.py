"""Convert a TimePlot's value series into DataSets sampled by a self-restarting Event.

Cyclic Events created through the Design-Time API keep a recurrence of 1 model time unit
(`setTimeout` sets only the first occurrence). This helper converts each value series into a
hidden `DataSet` `PlainVariable` (`<plot>Data<k>`, `showAtRuntime=False`) filled every `step`
seconds by a self-restarting `Event` (`<plot>Sampler`), and sets `HH_MM` time-axis labels by default.

Usage:
    from sampled_plot import sample_plot
    sample_plot(agent, "peoplePlot", step=60, capacity=400, timer_xy=(x, y))
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _env import add_anylogic_path  # noqa: E402


def sample_plot(agent, plot_name, step=60.0, capacity=400, timer_xy=None, var_xy=None, hh_mm=True):
    add_anylogic_path()
    from anylogic_design_time_api.generated import (
        Event,
        EventTimeoutModeEnum,
        EventTriggerTypeEnum,
        LabelFormatEnum,
        PlainVariable,
        TimeUnits,
    )

    p = agent.getLevel(plot_name)
    series = p.getChildren()
    exprs = []
    for k, e in enumerate(series):
        value = e.getValueExpression() if e.isUseValueExpression() else None
        ds = f"{plot_name}Data{k}"
        v = agent.getLevel(ds) or PlainVariable.create(agent)
        v.setName(ds)
        v.setType("DataSet")
        v.setInitialValue(f"new DataSet({capacity})")
        v.setShowAtRuntime(False)
        v.setDescription(f"Sampled series '{e.getTitle()}' of {plot_name} (time, value), every {step:g} s.")
        if var_xy:
            v.setX(var_xy[0])
            v.setY(var_xy[1] + 22.0 * k)
        exprs.append((ds, value if value else None))
        e.setUseValueExpression(False)
        e.setExpression(ds)
    if hh_mm and hasattr(p, "setLabelFormat"):
        p.setLabelFormat(LabelFormatEnum.HH_MM)
    ev_name = f"{plot_name}Sampler"
    ev = agent.getLevel(ev_name) or Event.create(agent)
    ev.setName(ev_name)
    ev.setTriggerType(EventTriggerTypeEnum.TIMEOUT)
    ev.setMode(EventTimeoutModeEnum.OCCURESONCE)
    ev.setTimeout(float(step), TimeUnits.SECOND)
    old = ev.getAction() or ""
    lines = []
    for ds, value in exprs:
        if value is None:
            line = next((l for l in old.replace("\r\n", "\n").split("\n") if l.startswith(ds + ".add(")), None)
            if line:
                lines.append(line)
        else:
            lines.append(f"{ds}.add(time(), {value});")
    lines.append(f"{ev_name}.restart({float(step)});")
    ev.setAction("\n".join(lines))
    ev.setDescription(f"Samples {plot_name} series into DataSets every {step:g} s.")
    if timer_xy:
        ev.setX(timer_xy[0])
        ev.setY(timer_xy[1])
    return ev


if __name__ == "__main__":
    print(__doc__.strip())
