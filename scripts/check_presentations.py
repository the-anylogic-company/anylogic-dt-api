"""Check saved XML for detached presentations and misplaced custom-block previews.

Preview geometry uses unrotated rectangles, ovals, lines and polylines,
including children in an embedded icon or preview group. Bounds are editor
coordinates within one level. A preview with unknown bounds and a suspect
origin is marked for review. Text-only and rotated icons need visual review.
"""

SIZE_TAGS = {"Rectangle", "RoundedRectangle", "Image"}


def _point(element, axes=("X", "Y")):
    return tuple(float(element.findtext(axis) or 0) for axis in axes)


def _bounds(shape, x=0, y=0):
    if float(shape.findtext("Rotation") or 0):
        return
    dx, dy = _point(shape)
    x, y = x + dx, y + dy
    if shape.tag == "Group":
        for child in shape.findall("Presentation/*"):
            yield from _bounds(child, x, y)
    elif shape.tag in SIZE_TAGS:
        w, h = _point(shape, ("Width", "Height"))
        if w > 0 and h > 0:
            yield x, y, x + w, y + h
    elif shape.tag == "Oval":
        rx, ry = _point(shape, ("RadiusX", "RadiusY"))
        if rx > 0 and ry > 0:
            yield x - rx, y - ry, x + rx, y + ry
    elif shape.tag in ("Line", "Polyline"):
        if shape.tag == "Line":
            points = [(0, 0), _point(shape, ("Dx", "Dy"))]
        else:
            points = [_point(point) for point in shape.findall("Points/Point")]
        if points:
            xs, ys = zip(*points)
            margin = float(shape.findtext("LineWidth") or 1) / 2
            yield x + min(xs) - margin, y + min(ys) - margin, x + max(xs) + margin, y + max(ys) + margin


def _overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _contains(outer, inner):
    return outer[0] <= inner[0] and outer[1] <= inner[1] and inner[2] <= outer[2] and inner[3] <= outer[3]


def ownership_findings(agent):
    """Match embedded objects and their drawings by ID: a drawing can be renamed or moved into a group."""
    owner = agent.findtext("Name", "?")
    claims = {}
    for eo in agent.findall("EmbeddedObjects/EmbeddedObject"):
        key = int(eo.findtext("PresentationId") or 0)
        if key:
            claims.setdefault(key, []).append(f"{owner}.{eo.findtext('Name', '?')}")
    drawings = {int(s.findtext("Id") or 0): s.findtext("Name", "?") for s in agent.iter("EmbeddedObjectPresentation")}
    for key, name in drawings.items():
        if key not in claims:
            yield "presentation", f"{owner}.{name} has no linked population (drawing {key})"
    for key, names in claims.items():
        if key not in drawings:
            yield "presentation", f"{names[0]} points to a missing drawing {key}"
        if len(names) > 1:
            yield "presentation", f"{', '.join(names)} share drawing {key}"


def findings(root):
    for model in root.iter("Model"):
        frame = model.find("Frame")
        for agent in model.iter("ActiveObjectClass"):
            agent_name = agent.findtext("Name", "?")
            yield from ownership_findings(agent)
            presentation = agent.find("Presentation")
            if presentation is None:
                continue
            areas = agent.findall("Areas/Area")
            presentation_views = [area for area in areas if area.findtext("Name") == "viewPresentation"]
            if presentation_views:
                areas = presentation_views
            elif frame is not None and agent.findtext("MakeDefaultViewArea") == "true":
                areas.append(frame)
            view_bounds = []
            for area in areas:
                x, y = _point(area)
                w, h = _point(area, ("Width", "Height"))
                if w > 0 and h > 0:
                    view_bounds.append((x, y, x + w, y + h))

            for level in presentation.findall("Level"):
                shapes = level.findall("Presentation/*")
                icons = [shape for shape in shapes if shape.findtext("EmbeddedIcon") == "true"]
                if not icons:
                    continue
                icon_bounds = [bounds for icon in icons for bounds in _bounds(icon)]
                for shape in shapes:
                    if shape.findtext("EmbeddedIcon") != "false":
                        continue
                    if not any(shape.findtext(axis, "").strip() for axis in ("XCode", "YCode")):
                        continue
                    name = f"{agent_name}.{shape.findtext('Name', '?')}"
                    bounds = list(_bounds(shape))
                    if not bounds:
                        x, y = _point(shape)
                        if any(left <= x < right and top <= y < bottom for left, top, right, bottom in icon_bounds):
                            yield "block preview review", f"{name} originates on the embedded icon; inspect its geometry"
                        elif view_bounds and not any(_contains(view, (x, y, x, y)) for view in view_bounds):
                            yield "block preview review", f"{name} originates outside the presentation view; inspect its geometry"
                    elif any(_overlaps(b, icon) for b in bounds for icon in icon_bounds):
                        yield "block preview", f"{name} overlaps the embedded icon bounds"
                    elif view_bounds and not any(all(_contains(view, b) for b in bounds) for view in view_bounds):
                        yield "block preview", f"{name} extends outside the presentation view"
