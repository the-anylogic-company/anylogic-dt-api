"""Lay out an agent's data elements (parameters, variables, functions, events, outputs, populations) in topic
columns on the Model data screen. Column X follows `nextX >= prevX + 20 + maxLabelPx + 24`, using the same width
estimator as `audit_canvas.py` so the result passes with 0 overlaps. Each group is a heading Text followed by elements.

    from data_columns import lay_out
    lay_out(main, x0=40, y0=1650, columns=[
        [("parametersHeading", "Parameters", ["staff", "cooks"]), ...],   # column 1: groups top to bottom
        [...],
    ], y_max=2280)
Raises if an element is missing or a column runs past y_max; returns the names it placed."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _env import add_anylogic_path  # noqa: E402


def _label_width(s, size=12.5):
    """Estimate rendered text width consistently with audit_canvas._label_width."""
    scale, w = size / 12.5, 0.0
    for ch in s:
        w += (9.8 if ch.isupper() or ch in "MW@#%" else 5.0 if ch in "ilIj1.,:;|! " else 8.0) * scale
    return w

ROW, HEAD_GAP, GROUP_GAP = 22.0, 26.0, 14.0


def _set(el, x, y):
    if hasattr(el, "setX"):
        el.setX(float(x)); el.setY(float(y))
    else:
        el.setPropertyValue("x", float(x)); el.setPropertyValue("y", float(y))


def pack(groups, y0, y_max, row=ROW, min_split=3):
    """Greedy split of [(heading name, heading text, [names])] into columns that end by y_max (one element = one row;
    use for columns without populations or Outputs). A group that does not fit goes on in the next column under the
    heading name + "Cont" and the text + " (cont.)"."""
    cols, col, y = [], [], float(y0)
    for head, text, names in groups:
        names = list(names)
        part = 0
        while names:
            room = int((y_max - (y + HEAD_GAP)) // row) + 1
            if room < min(min_split, len(names)) and col:
                cols.append(col); col, y = [], float(y0)
                continue
            take = names[:max(room, 1)]
            names = names[len(take):]
            col.append((head + ("Cont" * part), text + (" (cont.)" if part else ""), take))
            y += HEAD_GAP + row * len(take) + GROUP_GAP
            part += 1
            if names:
                cols.append(col); col, y = [], float(y0)
    if col:
        cols.append(col)
    return cols


def lay_out(agent, columns, x0=40.0, y0=1650.0, y_max=2280.0, row=ROW, out_row=28.0, head_font=None, col_gap=44.0):
    add_anylogic_path()
    from anylogic_design_time_api.generated import Text

    by_name = {}
    for c in agent.getChildren():
        if c.item.typeName() not in ("Connector", "Level", "ViewArea"):
            by_name[c.getName()] = c
    levels = [c for c in agent.getChildren() if c.item.typeName() == "Level"]   # getLevels() can list other children
    lv = levels[0]
    for level in levels:
        for c in level.getChildren():
            if c.item.typeName() == "Text":
                by_name.setdefault(c.getName(), c)
    ref = next((by_name[h] for col in columns for h, _, _ in col if h in by_name), None)   # style of new headings
    placed, x = [], float(x0)
    for col in columns:
        y, widest = float(y0), 0.0
        for head, head_text, names in col:
            h = by_name.get(head)
            if h is None:
                h = Text.create(lv); h.setName(head)
                if head_font:
                    h.setFont(*head_font)
                if ref is not None:
                    h.setColor(ref.getColor())
            if head_text:
                h.setText(head_text)
            _set(h, x - 10.0, y)
            f = h.getFont() or ("", 10, 0)
            widest = max(widest, _label_width(head_text or h.getText(), float(f[1] or 10)) - 10.0)
            y += HEAD_GAP
            for n in names:
                el = by_name.get(n)
                if el is None:
                    raise KeyError(f"{agent.getName()}: no element {n}")
                pop = el.item.typeName() == "EmbeddedObject"
                if pop:
                    y += 12.0                 # a population draws its name above the icon
                _set(el, x, y)
                placed.append(n)
                extra = 16.0 if el.item.typeName() == "EmbeddedObject" else 0.0   # population: name + " [..]"
                widest = max(widest, 16.0 + _label_width(n + (" [..]" if extra else ""), 12.5))
                step = out_row if el.item.typeName() == "Output" else row + (12.0 if pop else 0.0)
                y += step
            last = y - (out_row if names and by_name[names[-1]].item.typeName() == "Output" else row)
            if last > y_max:
                raise ValueError(f"column at x={x}: {head} ends at y={last} > {y_max}")
            y += GROUP_GAP
        x += widest + col_gap
    return placed


if __name__ == "__main__":
    print(__doc__.strip())
