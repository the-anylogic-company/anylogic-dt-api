# Open Design-Time API Defects, Workarounds & `setPropertyValue` Keys

Live-verified against the AnyLogic 8.9.11 IDE with the release `anylogic_design_time_api` 8.9.11 package. Always use the package bundled with your IDE, and re-check Java-side entries after an IDE upgrade. The package ships official agent docs (`<AnyLogic>/anylogic_design_time_api/AGENTS.md` and `docs/*.md`): read them for normal API usage. This file lists what they miss or get wrong, verified on a live IDE.

## Contents
1. [Verified `setPropertyValue` String Keys](#1-verified-setpropertyvalue-string-keys)
2. [Critical & High-Impact API Defects](#2-critical--high-impact-api-defects)
3. [Medium & Low Workarounds](#3-medium--low-workarounds)

---

## 1. Verified `setPropertyValue` String Keys

Unknown property names are **silently ignored**. Use these exact case-sensitive keys:

| Element / Context | Exact Key | Value Type | Notes |
|---|---|---|---|
| Dynamic shape/group props | `"x Code"`, `"y Code"`, `"z Code"`, `"Width Code"`, `"Fill Color Code"`, `"Visible Code"`, `"Rotation Code"` | **Plain Python `str`** | Passing `getCodeValue(...)` silently stores `''`! |
| Chart outer size | `"Width"`, `"Height"` | `float` | See [Charts](#3-medium--low-workarounds) |
| Replicated population | `"In Environment"` | `bool` (`True`) | Required or `Space is not set` at runtime |
| `RoadStopline` lanes | `"Left Lane"`, `"Right Lane"` | `int` | Defaults to `2` / `0`; set `Left Lane = lanes`, `Right Lane = 0` |
| `Output` element | `"Name"`, `"Type"`, `"Description"`, `"x"`, `"y"` / `"Value"` | `str`/`float` / `getCodeValue(expr)` | See [No `Output` class](#2-critical--high-impact-api-defects) |
| `RoadNetworkDescriptor` | `"x"`, `"y"` / `"enableDensityMap"`, `"redSpeedLevel"`, … | `float` / `getCodeValue` or `getCodeUnitValue` | Bare `BaseWorkspaceElement` (no generated class): configure via these keys |
| Custom `.glb` on `Object3D` | `"File Name"` | `str` (`"3d/foo.glb"`) | Follow with `setAxisOrder(AxisOrderEnum.YZX_AXIS_ORDER)` |
| `SeizeTransporter` dest | `setDestinationType("self.DEST_XYZ")` | `str` | Enum `material_handling_SeizeTransporter_DestinationType` emits `PICKUP_*` (wrong for `SeizeTransporter`) |

---

## 2. Critical & High-Impact API Defects

- **Never delete an agent's default `Level`:** Silently deletes populations on it and leaves `CurrentLevel = null`, placing subsequent `EmbeddedObjectPresentation`s directly under `ActiveObjectClass` and crashing the IDE graphical editor with NPE. Delete the level's children instead.
- **Ghost names in long IDE sessions:** Deleted names can stay "in use" (`IllegalArgumentException: Name is already in use`) while `getElements` finds nothing, leaving an unnamed element on each failed `setName`. **Workaround:** Update elements in place instead of delete/recreate; leave unreferenced shapes unnamed rather than suffixing; restart IDE if a code-referenced name is stuck.
- **Editor paint NPE on embedded-agent rebuild:** Deleting/recreating shapes inside an embedded agent while `Main` is open in the graphical editor triggers a red banner (`EOPresentationFeedback.getBounds` NPE). The `.alp` is intact (`buildModel()` = 0 errors); close and reopen `Main`'s tab.
- **Duplicate element Ids edit the wrong element:** two branches merged in Git can give two elements the same `Id`. The model builds with 0 exceptions and runs, but the API returns the first element for both (`getChild("failEnd").getName()` gives `passEnd`), so edits land in the wrong block. Find them with `scripts/check_saved_model.py`, then recreate one of the two elements in the IDE.
- **Concurrent writes to the same agent type:** Simultaneous writes to the same agent type throw `ConcurrentModificationException` — keep all IDE API calls strictly single-threaded, although the official `AGENTS.md` says several `Workspace` objects on one token work in parallel.
- **Cross-model writes:** Some writes to a second model in the same connector session can fail with `RuntimeException: Only one model can be modified per Python Design Time API session`, even if earlier calls succeeded. Refresh the connector token before editing the next model. If a batch failed partway, inspect the model for changes before retrying.
- **Modal dialogs stall calls:** If `closeModel()` prompts to save unsaved work, cancel and leave the model open unless the user authorized saving or discarding it. If `closeModel()` or `buildModel()` stalls during sequential exports and the IDE shows `Event Loop Exception: Transaction already active`, acknowledge the error, check the pending operation's result, and leave the tabs open between exports.
- **`runModel` / `isRunning` / `getModelRunErrors` hazards:**
  - Calling `runModel` after a failed `buildModel` blocks on a modal IDE dialog. Always assert `"raised 0 exceptions"` first.
  - `Model.isRunning()` is IDE-wide (`True` for every open model while any model runs). Verify your own run via a marker file written in `Main.StartupCode`.
  - `getModelRunErrors()` returns stale errors from the previous run until the new run boots, and returns `""` if `Main.StartupCode` throws uncaught. Compare against prior error text and wrap check-run startup in `try/catch` to a log file when debugging boot failures.
  - After a failed run, `runModel` may throw `IExperiment.getModel() ... null` or start nothing; call `stopModel()`, `buildModel()`, then `runModel()` again.
- **Model rename breaks builds:** `model.setName(...)` leaves the `.alp` file and folder unchanged, so `buildModel()` throws an NPE (`OMModel.getRunConfiguration()` on a null model); setting the old name back restores the build. Workaround: save → `closeModel()` → rename folder and `.alp` on disk → reopen via AnyLogic → fetch fresh `Model` wrapper → set name & `java_package`. Avoid `:` or `&` in file/folder names.
- **No `Output` class:** `RunConfiguration.setInputs`/`setOutputs` work, but `Output` has no generated class. Create via `BaseWorkspaceElement(ws, ws.workspace.getElementManager().createElement(main.item, "Output"))` (`scripts/add_outputs.py`).
- **Experiment parameter values, null `ActiveObjectClass` & headless start:**
  - Experiment names must start with an uppercase letter (`IllegalArgumentException: By convention, Java type names usually start with an uppercase letter`).
  - `ParamVariationExperiment.create(model)` leaves `ActiveObjectClass = null` (NPE on param edits, compiles `root` as `Agent`) — call `exp.setActiveObjectClass(main)` immediately.
  - `ParamVariationExperiment.setFixedReplicationsNumber(True)` is a **boolean** toggle (not the count); set the replication count via `exp.setReplicationPerIteration(N)` (defaults to `10`).
  - Experiment `ParamValue` children cannot be cleanly read/set via API (and throw `Element is not supported by container` if deleted); drive sweeps through `BeforeSimulationRunCode` / `AfterSimulationRunCode` or AnyLogic Cloud experiments.
  - `ParamVariationExperiment` has no `setBypassInitialScreen`. Temporarily add `new Thread(() -> { try { Thread.sleep(1000); } catch (Exception ex) {} run(); }).start();` to `InitialSetupCode`, run, then remove it.
  - `SimulationExperiment.getStopOption()` returns a display label that `setStopOption(...)` rejects (`No enum constant ...StopOptionsEnum.Never`) — map it to `StopOptionsEnum` explicitly. `getSnapshotFileReference()` throws `AttributeError` when unset.
- **Optimization experiments:** `MultiObjectiveOptimizationExperiment.create(model)` with `Objective(label, expression, type)` and `OptimizationParameter(...)`; `SingleObjectiveOptimizationExperiment` gained `getParameters`/`setParameters`. Call `setActiveObjectClass(main)` and use an uppercase name, as for other experiments.
- **`Utils.setParent` / `Utils.createDefaultUI`:** the release package has them, but they call Java methods (`setElementParent`, `createExperimentDefaultUI`) missing from IDE builds up to at least 8.9.11 of 2026-11-27 (`Py4JException: Method ... does not exist`). Test once before relying on them; build experiment UI manually otherwise.
- **Missing classes & accessors:**
  - `Workspace.createModel` does not exist — create a blank model in the IDE first.
  - `Conveyor.setFrameColor(...)`: breaks Java compilation (`_<name>_FrameColor cannot be resolved`) — do not call.
  - `EmbeddedObjectPresentation` (`<name>_presentation`) and `Output`: wrap as bare `BaseWorkspaceElement` without `setX`/`setY` — move via `setPropertyValue("x"/"y", ...)`. (`EmbeddedObject` populations have `setX`/`setY` in 8.9.11.)
  - `Downtime`: no accessors for `resetAllFailures`, `resetFailures`, or distance triggers.
  - `ConveyorEnter`: no `setOnExit` (only `setOnAtEnter`, `setOnEnter`, `setOnCancelEnter`).
  - `RoundRectangle`: no `setZ`/`setZHeight` — use `Rectangle` for 3D solids.
  - `Image` from local file: `Utils.addPicture` accepts gallery names only; `Image.setImageResourceRefs(["file.png"])` throws `No resource found for path: [Ljava.lang.Object;@...`. Leave the `Image` placeholder on the welcome page for manual selection.
  - `ExcelFile`: there is no API to add a file to the model's resources; `setResourceReference(...)` with a file not yet among them is a silent no-op, and `getResourceReference()` then throws `AttributeError`. Use a `PlainVariable` of type `ExcelFile` (`new ExcelFile("data.xlsx", false)` + `readFile()` in startup) with the Cloud fallback from [cloud.md](cloud.md#1-cloud-neutral-main-rules).
  - Block name labels: no label X/Y offset accessor (only `setShowLabel`).
  - Flowchart blocks: no accessor for the block's agent type (`Seize<MyType>`) — cast in every code property, `((MyType) agent).field`.

---

## 3. Medium & Low Workarounds

- **API vs engine type names & common setter/enum names:** Unknown type names fail with `IndexOutOfBoundsException: Index: 0`. Key mismatches: `RailTrack` (not `RailwayTrack`), `RailroadSwitch` (not `RailwaySwitch`), `RailStopline` (not `PositionOnTrack`; `RailStopline.create(track)` + `setOffset(px)` works with `TrainSource`/`TrainMoveTo.setPositionOnTrack(...)`, or use track + offset `LOCATION_TRACK_OFFSET` / `TARGET_AT_TRACK_OFFSET`), `CustomStation` (not `ConveyorCustomStation`), `TurnStation` (not `ConveyorTurnStation`), `RectangleNode` (not `RectangularNode`), `Crane` (not `JibCrane`/`TowerCrane`). Watch enum/setter names: `Model.setModelTimeUnit(ModelTimeUnitEnum.*)`, `TimePlot.setTimeWindowUnits(TimeoutUnitEnum.*)`, `Event.setTimeout(value, TimeUnits.*)`, `AlignmentEnum` (not `TextAlignmentEnum`), `ExecutionModeEnum.VIRTUALTIME`, `Button.setLabelText` (not `setLabel`), `Function.setArguments(...)` (not `setMethodArguments`), `Camera3D` has no `setShowAtRuntime`, `Agent.setScale` rejects `int` (pass `float`). `from anylogic_design_time_api.generated import *` shadows Python's `datetime` and `pathlib.Path` (`import datetime as dt`, `import pathlib`).
- **`Agent.getLevels()` lists every child, not only levels:** `Level`s come first, followed by functions, parameters, blocks, etc. `getLevels()[0]` is still the default Level, but any loop over levels MUST filter `c.item.typeName() == "Level"`.
- **Silent `None` vs exceptions:** `getLevel(name)`, `getChild(name)`, `getPropertyValue(unknown)`, `Utils.add3DObject(unknown)`, and `Utils.addPicture(unknown)` return `None` silently; `getModel`/`getAgent` throw `ElementNotFoundException`. `executeDbQuery`/`getDbStructure` return `""` when no DB exists.
- **`Utils.add3DObject`:**
  - Accepts gallery names only (`Utils.get3DObjectNames(lv)`). Created `Object3D`s have `isAutoScale() == False` and `scale == 1.0` — **always call `setAutoScale(True)`**.
  - Grouped gallery items (e.g. `"Fork Lift Truck"`, `"Bicyclist"`, `"Traffic Light 1"`) return a `Group` without `setAutoScale` — check `hasattr(o, "setAutoScale")` and apply to child `Object3D`s. Placing a grouped gallery item twice causes Java `Duplicate field` errors unless you iterate `list(o.getChildren())` and rename each child uniquely **before** renaming the `Group` (renaming the `Group` first throws NPE on `getChildren()`).
  - `.glb` gallery items can occasionally wedge CEF `waitLoaded` on the SWT thread in long sessions; `.dae` gallery objects load in `<0.25 s`.
  - `setScale` truncates floats (`1.6 -> 1.0`), throws `IllegalArgumentException: Value is out of range` for `< 1.0`, and is ignored when `AutoScale=True`. To rescale any built-in `Object3D` cleanly, keep `setAutoScale(True)` at `(0, 0, 0)` inside a `Group` placed at `(x, y, z)` and set `grp.setScaleXCode/YCode/ZCode(...)`.
- **Populations & custom blocks:**
  - Newly created replicated populations default to `"In Environment" = False` and `ReplicationCode = "100"` (`SPECIFIED_NUMBER`). Set `p.setPropertyValue("In Environment", True)` and `p.setReplicationCode("0")` (or desired count).
  - A population created by `agent.createEmbeddedObject(...)` gets no `<pop>_presentation` on the `Level`. If a model already has one (placed in the IDE), delete it together with the population, or the rebuild fails with `Duplicate field`.
  - Deleting a custom block's `Parameter` silently resets values on every embedded instance — update parameters in place. Deleting all elements of an embedded agent type can break `main` resolution until its population is recreated.
  - Embedded custom blocks wrap as `EmbeddedObject`; link them with `eo.connectTo("out", target, "in")` (the block type must define that `Port`, otherwise `Unable to find port`).
- **Connectors & port wiring:**
  - Pure wrapper port wiring inside custom blocks: `c = Connector.create(blk); c.setX(...); c.setY(...); c.setPointList(...); c.setTargetPort(innerBlk, "in"); c.setSource(portIn)` (mirror `setSourcePort` / `setTarget`). Set geometry BEFORE connecting.
  - Deleting a block leaves dangling connectors on neighbours (`Port ... is already connected`).
  - On flowchart connectors use `c.getSourcePort()` / `c.getTargetPort()` to get `(blockWrapper, portName)`. On agent-level `Port` connectors inside custom flowchart blocks (`in -> queue`, `release -> out`), `getSourcePort()`/`getTargetPort()` fail while `getSource()`/`getTarget()` return the `Port` — skip `Port` connectors instead of treating them as hanging (`scripts/move_blocks.py`, `scripts/straighten_links.py`).
  - Moving a block with `setX`/`setY` leaves connector endpoints at old coordinates — use `scripts/move_blocks.py`.
- **Cyclic & delayed `Event`:** `setTimeout` sets only `<Timeout>` (first occurrence), leaving `<RecurrenceCode>` at `1` time unit. `EventTimeoutModeEnum.OCCURESONCE` (exact enum spelling) fires once after `setTimeout(dt)` (and can restart itself via `ev.restart(dt);` in its action, as in `scripts/sampled_plot.py`). For delayed one-shot events that must never fire at `t = 0`, use `EventTimeoutModeEnum.USERCONTROLS` and start via `ev.restart(dt)` in `StartupCode`.
- **Charts:**
  - `setWidth`/`setHeight` set the inner `"Chart Area Width/Height"` (a new chart is `260` px wide outside, `180` inside); an inner size above the outer one throws `Width is too large`. Set the outer `setPropertyValue("Width", w)` / `"Height", h` and `setXOffset`/`setYOffset` FIRST, leaving ~40 px bottom margin for axis labels. New charts come with default series, and list setters replace a container's children wholesale (see the official `docs/charts.md`).
  - `PlotExpression.create(plot)` defaults to `isUseValueExpression() == True`, so `setExpression(expr)` alone (as in the official chart recipe) leaves the plotted value at `0`: set `setUseValueExpression(True)` + `setValueExpression(expr)` for expressions, or `setUseValueExpression(False)` + `setExpression("myDataSet")` for `DataSet` mode. `TimeStackChart` requires `DataSequenceExpression`.
  - Auto-update period is unreachable — use `scripts/sampled_plot.py`.
- **`Slider`:** `setLinkTo(True)` has no target-variable setter. Leave unlinked and use `setDefaultValueCode("myParam")` + `setActionCode("set_myParam((int) value);")`. Call `setOrientation(OrientationEnum.HORIZONTAL)` **before** `setWidth`/`setHeight` (calling it afterwards swaps width and height).
- **`Function` return values:** `setReturnType("double")` leaves the function `VOID` unless you also call `setReturnModificator(ReturnModificatorEnum.RETURNS_VALUE)`.
- **`Parameter.setType(None)`:** Throws bare NPE; skip `setType` for `ACTION` parameters.
- **`Branch` transitions:** Newly created `Transition`s default to `DefaultTransition = True` — call `setDefaultTransition(False)` on conditional exits.
- **`EscalatorGroup`:**
  - `setUpperLevel(lv)` writes `<UpperLevel>` cleanly and builds with 0 errors (though `getUpperLevel()` reads back `None`).
  - `setWidth(w)` sets the width of **one** escalator step, not the whole group; set balustrade widths explicitly.
- **Reference points:** `Lift`, `Turntable`, `Elevator`, and `StockVariable` are placed by **centre**; `Rectangle`, `RectangleNode`, `RackStorage` by **top-left corner**; `ConveyorSimpleStation.setOffset` is the **far end** in pixels.
- **Point lists & `Utils.py`:**
  - Bezier lists hold 3 control points per vertex `(anchor, in_handle, out_handle)`. Pre-release bundles had broken `Utils.arcTo`, `Utils.lineTo` and 2-arg `Utils.addPoint(list, Point3D)` (use 4-arg `addPoint` or build lists directly there). With the release package, start with `Utils.lineTo(pts, x, y, z)`, then `Utils.arcTo(pts, ex, ey, ez, startAngle, endAngle, ratio)` (travel directions in radians; `ratio` = handle length / chord, ~`0.39` for a quarter circle; it raises `ValueError` without a start vertex). `Utils.addPoint(list, x, y, z)`, `Utils.addPoint(list, Point3D)` and `Utils.addPoint3D(list, p)` append flat points.
  - `Utils.createStraightPointsList` requires `float`s (rejects `int`s: `Cannot convert java.lang.Integer to java.lang.Double`).
  - `Wall.setPointList` MUST receive Bezier triplets (`Utils.createStraightPointsList`); a flat float list is accepted silently, then `buildModel()` throws `IllegalArgumentException: Illegal Capacity: -1`. `Wall` has no closed flag — repeat point 0.
  - `Polyline.setPointList` normalizes point 0 to `(0, 0)` and shifts `X`/`Y`, breaking centered rotation pivots — place centered shapes inside a `Group` at `(cx, cy)` and rotate the `Group`.
  - `Utils.toggleArcSegment` has unpredictable handle ordering — compute circular-arc Bezier tangent handles explicitly: `h = (4/3) * tan(angle/4) * R` (also for conveyor bends and U-turns).
- **Container traversal & stale wrappers:**
  - `el.item.name()` is frozen at wrap time (keeps creation name after `setName(...)`) — always read `el.getName()`.
  - `getChildren()` throws `ClassCastException` on leaf elements (`Object3D`, `Crane`, `Lift`, `GISPoint`). Recurse only into `Group`, `Level`, `*Network`, `GISMap`.
  - `Level` wrappers go stale after renaming the level — re-fetch it by the new name (`agent.getLevel(name)`).
  - `"File Name"` on `Object3D` requires the file to already exist under `<model folder>/3d/` before setting the property.
  - Re-fetch wrappers by name after creating charts or `GISMap`, after `ServiceWithLine.setQueueType(...)`, or after `Road` network merges.
- **Conveyors & Lifts (spur quirks):**
  - `Conveyor.setPointList` strips Z — set height via `setZ(...)`.
  - Two Bezier conveyors refuse to join end to start (`InvalidConnectionException`) even with coinciding ends: join straight polylines through the same ends with `setTarget` both ways, then set the Bezier point lists.
  - Two conveyors cannot both end on a third via `setTarget(mainConv)` (2nd join ejects 1st; chaining throws `StackOverflowError`) — merge via `ConveyorSpur` or `Turntable`.
  - Disconnected conveyors split into auto-named `conveyorNetwork`, `conveyorNetwork1`… — delete conveyors by name + auto-networks on rebuild.
  - Spur joins & `TransferTable`: `Conveyor.setTarget(ConveyorSpur)` rejects multi-segment Bezier conveyors and renamed spurs — create a 2-point straight 45° segment, join BEFORE renaming the spur, then apply Bezier `setPointList` (triplet order `(anchor, in_handle, out_handle)`). On merge spurs, spur offset must exceed the side conveyor's start-to-end distance (build trunk longer upstream, join, trim, re-apply side `setPointList`); on divert chutes, create a 2 px stub, `setSource(spur)`, then set full `setPointList`. On conveyors touching turntables, call `setTarget` before `setSource`. `TransferTable` requires `>= 0.50 m` span.
  - `Lift`: use `getMainLanding()` / `setMainLanding(bool)` (no `isMainLanding`); set `setMainLanding(True)` on the main landing, `setMainLanding(False)` + `setMainLift(name)` on others, and `setFloorElevation(z)` on every landing.
- **GIS:** Point lists are flat `[lat, lon, z, ...]` (not Bezier triplets); `getPointList()` truncates coordinates to whole degrees (keep exact floats in Python); `GISRoute.setSource`/`setTarget` do not move endpoints (match first/last points to `GISPoint` coords); no map search/shapefile API (read shapefiles in Python with `pyshp`).
- **SD `Flow` geometry before connect:** Set `Flow.setX/Y/PointList` BEFORE calling `setSource`/`setTarget` (otherwise `InvalidConnectionException`).
