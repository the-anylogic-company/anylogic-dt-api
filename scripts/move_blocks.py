"""Move flowchart blocks and re-route their links. `setX`/`setY` leave connector ends at old coordinates, so every
connector touching a moved block is recorded, deleted, and re-created with `connectTo` after the move.
Ports are read with getSourcePort()/getTargetPort() (getSource() throws on live flowchart connectors).
Connectors with a missing end are deleted as well (they block `connectTo` with "Port ... is already connected").

    from move_blocks import move_blocks
    move_blocks(main, {"stepA": (1050, 900), "stepB": (1110, 1240)})
"""


def _connect_blocks(sa, pa, sb, pb):
    if hasattr(sa, "connectTo"):
        sa.connectTo(pa, sb, pb)
    else:
        from anylogic_design_time_api import BaseFlowchartBlockElement
        BaseFlowchartBlockElement.connectTo(sa, pa, sb, pb)


def _is_agent_port_connector(c):
    """True if either endpoint is a custom block's agent-level Port (never treat as hanging!)."""
    for fn in (c.getSource, c.getTarget):
        try:
            ep = fn()
            if ep is not None and ep.item.typeName() == "Port":
                return True
        except Exception:
            pass
    return False


def _ends(c):
    try:
        s, t = c.getSourcePort(), c.getTargetPort()
        if s and t and s[0] is not None and t[0] is not None:
            return (s[0].getName(), s[1], t[0].getName(), t[1])
    except Exception:
        pass
    return None


def move_blocks(agent, moves, verbose=True):
    names = set(moves)
    links, hanging = [], 0
    for c in list(agent.getChildren()):
        if c.item.typeName() != "Connector":
            continue
        if _is_agent_port_connector(c):
            continue
        e = _ends(c)
        if e is None:
            c.delete(); hanging += 1
        elif e[0] in names or e[2] in names:
            links.append(e); c.delete()
    for n, (x, y) in moves.items():
        b = agent.getLevel(n)
        if b is None:
            raise KeyError(f"{agent.getName()}: no block {n}")
        b.setX(float(x)); b.setY(float(y))
    for a, pa, b, pb in links:
        _connect_blocks(agent.getLevel(a), pa, agent.getLevel(b), pb)
    if verbose:
        print(f"{agent.getName()}: moved {len(moves)} blocks, re-linked {len(links)}, dropped {hanging} hanging")
    return links


if __name__ == "__main__":
    print(__doc__.strip())
