"""Guard welcome-page BeforeSimulationRunCode so it never overwrites AnyLogic Cloud inputs.

A welcome page often declares scenario variables (`int initX = <Main default>;`) and copies them
to `Main` in `BeforeSimulationRunCode` (`root.x = initX;` or `root.set_x(initX);`). Because that
code runs after experiment parameters are assigned to `Main`, unconditional writes overwrite user
inputs in AnyLogic Cloud. `cloud_safe()` wraps each assignment so it executes only when the user
changed the welcome-page control away from its default.

Usage:
    from cloud_safe import cloud_safe
    sim.setBeforeSimulationRunCode(cloud_safe(SIM_CODE, SIM_BEFORE))
"""

import re

DECL = re.compile(r"^\s*(?:int|double|boolean|long)\s+(\w+)\s*=\s*([^;]+);", re.M)
LINE = re.compile(r"^(\s*)(root\.\w+\s*=\s*(\w+)\s*;|root\.set_\w+\(\s*(\w+)\s*\)\s*;)\s*$")
MARK = "// Cloud: only a value moved on the page goes to Main (Cloud inputs are kept)"


def cloud_safe(sim_code: str, sim_before: str) -> str:
    """Wrap welcome-page assignments in default-inequality guards (idempotent)."""
    if MARK in sim_before:
        return sim_before
    defaults = dict(DECL.findall(sim_code))
    out = [MARK]
    for line in sim_before.strip("\n").splitlines():
        m = LINE.match(line)
        var = m and (m.group(3) or m.group(4))
        if var in defaults:
            line = f"{m.group(1)}if ({var} != {defaults[var].strip()}) {m.group(2)}"
        out.append(line)
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    print(__doc__.strip())
