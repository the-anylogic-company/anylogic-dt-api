"""Straighten slanted flowchart links by aligning connected blocks along their port axes.

Blocks of different kinds carry their ports at different heights (a custom block's `in` port sits lower than a
Queue's), so blocks placed on one row by corner x/y produce slanted links. This helper walks each chain from source
blocks and shifts downstream blocks via `move_blocks` so 2-point links share y (horizontal) or x (vertical).

    from straighten_links import straighten
    straighten(main)            # before build(); returns the moves
Usage: python straighten_links.py "<model>" [agent ...]   (read-only, prints slanted links)"""
import os
import sys

from move_blocks import move_blocks, _is_agent_port_connector, _connect_blocks

TOL = 0.5          # px: a link is straight when its ends differ by less than this across its direction
MAX_SHIFT = 60.0   # px: a bigger offset is a layout choice (another row), not a misplaced block


def _links(agent):
    out = []
    for c in agent.getChildren():
        if c.item.typeName() != "Connector":
            continue
        try:
            s, t = c.getSourcePort(), c.getTargetPort()
            pts = list(c.getPointList())
        except Exception:
            continue
        if not (s and t and s[0] is not None and t[0] is not None) or len(pts) < 6:
            continue
        out.append((s[0].getName(), t[0].getName(), (pts[0], pts[1]), (pts[-3], pts[-2]), len(pts) // 3, s[1]))
    return out


def slanted(agent):
    """Links with a segment that is neither horizontal nor vertical (off by more than TOL)."""
    bad = []
    for c in agent.getChildren():
        if c.item.typeName() != "Connector":
            continue
        try:
            s, t = c.getSourcePort(), c.getTargetPort()
            pts = list(c.getPointList())
        except Exception:
            continue
        if not (s and t and s[0] is not None and t[0] is not None):
            continue
        for k in range(0, len(pts) - 3, 3):
            dx, dy = pts[k + 3] - pts[k], pts[k + 4] - pts[k + 1]
            if min(abs(dx), abs(dy)) > TOL:
                bad.append((s[0].getName(), t[0].getName(), round(dx, 1), round(dy, 1)))
                break
    return bad


def refresh_links(agent):
    """Re-create every flowchart link from its real block ports before checking geometry (a block moved by setX keeps
    stale stored connector points, while runtime draws from the real port)."""
    ends = []
    for c in list(agent.getChildren()):
        if c.item.typeName() != "Connector":
            continue
        if _is_agent_port_connector(c):
            continue
        try:
            s, t = c.getSourcePort(), c.getTargetPort()
        except Exception:
            continue
        if not (s and t and s[0] is not None and t[0] is not None):
            continue
        if "Port" in (s[0].item.typeName(), t[0].item.typeName()):
            continue
        ends.append((s[0].getName(), s[1], t[0].getName(), t[1])); c.delete()
    for a, pa, b, pb in ends:
        _connect_blocks(agent.getLevel(a), pa, agent.getLevel(b), pb)
    return len(ends)


def straighten(agent, verbose=True):
    refresh_links(agent)
    # a SelectOutput's false exit (outF) goes down: its link is vertical whatever its dx; it is walked last, so a
    # block where both exits meet again is placed by the main (outT) line and the outF line bends into it
    links = sorted((l for l in _links(agent) if l[4] == 2), key=lambda l: l[5] == "outF")
    pos = {}
    for a, b, *_ in links:
        for n in (a, b):
            if n not in pos:
                blk = agent.getLevel(n)
                pos[n] = [float(blk.getX()), float(blk.getY())]
    incoming = {b for _, b, *_ in links}
    shift = {n: [0.0, 0.0] for n in pos}
    kind = {n: type(agent.getLevel(n)).__name__ for n in pos}
    # depth first, one root after another: real sources first, Enter blocks (a side entry into a chain) last, so a block
    # both reach is placed by the main chain and the side link bends into it; outT before outF
    def reach(r):                              # how many blocks a root leads to: the longer chain goes first
        got, st = {r}, [r]
        while st:
            a = st.pop()
            for la, lb, *_ in links:
                if la == a and lb not in got:
                    got.add(lb); st.append(lb)
        return len(got)
    roots = sorted((n for n in pos if n not in incoming), key=lambda n: (kind[n] == "Enter", -reach(n)))
    seen = set(roots)
    for root in roots:
        stack = [root]
        while stack:
            a = stack.pop()
            nxt = []
            for la, lb, p0, p1, _, port in links:
                if la != a or lb in seen:
                    continue
                sx, sy = shift[a]
                p0 = (p0[0] + sx, p0[1] + sy)
                dx, dy = p1[0] - p0[0], p1[1] - p0[1]
                if port == "outF":
                    if 0 < abs(dx) <= MAX_SHIFT:
                        shift[lb][0] = -dx
                elif abs(dx) >= abs(dy) and 0 < abs(dy) <= MAX_SHIFT:
                    shift[lb][1] = -dy
                elif abs(dy) > abs(dx) and 0 < abs(dx) <= MAX_SHIFT:
                    shift[lb][0] = -dx
                seen.add(lb)
                nxt.append(lb)
            stack.extend(reversed(nxt))       # the first link (outT) is walked first
    moves = {n: (pos[n][0] + s[0], pos[n][1] + s[1]) for n, s in shift.items() if abs(s[0]) > TOL or abs(s[1]) > TOL}
    if moves:
        move_blocks(agent, moves, verbose=verbose)
    bends = route_right_angles(agent)
    left = slanted(agent)
    if verbose:
        print(f"{agent.getName()}: straightened {len(moves)} blocks, {bends} links bent at right angles; "
              f"slanted links left: {left}")
    return moves


def route_right_angles(agent):
    """A link still slanted (a jump between rows, or a block reached twice) gets a Z route: out along its main
    direction to the middle, across, then on to the port (getPointList / setPointList: absolute x, y, z triples)."""
    n = 0
    for c in agent.getChildren():
        if c.item.typeName() != "Connector":
            continue
        try:
            pts = list(c.getPointList())
        except Exception:
            continue
        if len(pts) != 6:
            continue
        x0, y0, z0, x1, y1, z1 = pts
        dx, dy = x1 - x0, y1 - y0
        try:
            port = c.getSourcePort()[1]
        except Exception:
            port = None
        if port == "outF" and abs(dx) > TOL and abs(dy) > TOL:      # down from the false exit, then across
            c.setPointList([x0, y0, z0, x0, y1, z0, x1, y1, z1]); n += 1
        elif abs(dx) >= abs(dy) and abs(dy) > TOL:
            xm = float(round((x0 + x1) / 2.0))     # setPointList takes floats only (an int: "Cannot convert Integer")
            c.setPointList([x0, y0, z0, xm, y0, z0, xm, y1, z1, x1, y1, z1]); n += 1
        elif abs(dy) > abs(dx) and abs(dx) > TOL:
            ym = float(round((y0 + y1) / 2.0))
            c.setPointList([x0, y0, z0, x0, ym, z0, x1, ym, z1, x1, y1, z1]); n += 1
    return n


if __name__ == "__main__":
    if any(a in ("-h", "--help") for a in sys.argv[1:]):
        print(__doc__.strip())
        raise SystemExit(0)
    if len(sys.argv) < 2:
        print(__doc__.strip(), file=sys.stderr)
        raise SystemExit(2)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from _env import add_anylogic_path, get_token  # noqa: E402
    add_anylogic_path()
    from anylogic_design_time_api import Workspace
    m = Workspace(get_token()).getModel(sys.argv[1])
    agents = sys.argv[2:] or [a.getName() for a in m.getAgents()]
    total = 0
    for an in agents:
        bad = slanted(m.getAgent(an))
        total += len(bad)
        for a, b, dx, dy in bad:
            print(f"SLANTED {an}: {a} -> {b}  dx {dx}  dy {dy}")
    print(f"TOTAL: {total} slanted links")
