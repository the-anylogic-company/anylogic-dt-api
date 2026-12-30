# Library Runtime Traps, Java Recipes & 3D Gallery Reference

## Contents
1. [Agent Lifecycle & General Java](#1-agent-lifecycle--general-java)
2. [Process Modeling, Controls & Charts](#2-process-modeling-controls--charts)
3. [Material Handling Library (MHL)](#3-material-handling-library-mhl)
4. [Pedestrian Library](#4-pedestrian-library)
5. [Rail, Road Traffic, GIS & System Dynamics](#5-rail-road-traffic-gis--system-dynamics)
6. [3D Rendering & Built-in Gallery Reference](#6-3d-rendering--built-in-gallery-reference)

---

## 1. Agent Lifecycle & General Java

- **Initialization order:** `Level` fields → `PlainVariable` initializers (`setupPlainVariables_xjal`) → `level.initialize()` → `StartupCode`.
  - Fields written in `onBeforeCreate()`, a Source's `"New agent"` expression, or `ParamVariationExperiment`'s `"Before simulation run"` onto a `PlainVariable` are **reset** by `PlainVariable` initializers! Initialize agent fields in `"On at exit"` (not `"On exit"`, which runs after instant downstream blocks), and pass experiment settings via `Parameter`s (never `PlainVariable`s).
  - **Pre-`level.initialize()` hook:** A `PlainVariable` initialized by a helper in `AdditionalClassCode` can programmatically add markup to a `Level` (`lowerLevel.add(el)`) before `level.initialize()` locks it. Defer runtime setters requiring `isInitialized()` to `StartupCode`.
  - **First-frame race:** Animation can draw before `StartupCode` finishes (`NullPointerException`/`IndexOutOfBoundsException` hangs boot). Guard dynamic UI/replication expressions with `boolean ready = false;` flipped at the end of `StartupCode`.
- **Reserved names:** Never name agent types `Store`, `Stack`, or `Service` (collide with Java/library classes). Avoid field names `index`, `state`, `icon`, or `train` (on rail cars). Never give a `Text` the same name as a `Function`.
- **Code variable names by library:** PML = `agent`; Pedestrian = `ped`; Rail = `train` (custom train/car agents require `setFlowChartsUsage(FlowChartsUsage.TRAIN / RAIL_CAR)`); Road Traffic = `car`; MHL `MoveByTransporter` = `unit` (vehicle); `Downtime` = `unit` (machine) except in destination-node code where machine = `agent` and resource = `unit`.
- **2-arg `weibull(a, b)` trap:** Use the 3-argument `weibull(shape, scale, min)`.
- **Clearing a replicated population in Java:** `pop.clear()` does not exist — use `while (pop.size() > 0) remove_<pop>(pop.get(0));`.
- **Independent replications in `ParamVariationExperiment`:** Set `RandomNumberGenerationType.RANDOMSEED` so replications do not reuse identical streams.
- **Anonymous `DynamicEvent` hang:** Never write `new DynamicEvent(this, dt) { @Override public void execute() { ... } }` without `super.execute()` — leaked events hang `Engine.stop()` at 75–91% in Cloud and Parameter Variation runs. Use a canvas `Event` or `DynamicEvent` element.
- **Library module loading:** A fresh model with only MHL markup (or runtime `new Storage()`) can fail (`'Rack System Module' is not loaded` / `ConveyorPathDescriptor cannot be resolved`) until at least one PML/MHL block (`Delay`, `Conveyor`) exists and is built once.

---

## 2. Process Modeling, Controls & Charts

- **`SelectOutput` defaults & double-evaluation crash:**
  - `setCondition(...)` alone does NOT switch mode from probabilistic `0.5` — always call `setConditionIsProbabilistic(False)`.
  - **Unwired branch:** a model with an unconnected `outT`/`outF` builds with 0 exceptions and runs until the first agent takes that branch (`Agent can't leave the port ... it has no connections`). Connect both outputs, or run a case that sends an agent down each one. A connector excluded from the build leaves its port open in the same way. `scripts/check_saved_model.py` lists open ports.
  - **`Choice-changed` crash:** `SelectOutput` evaluates its condition **twice** — before upstream `onExit` and again on exit. Never mutate routing fields in `SelectOutput.onEnter`, avoid side effects in the condition, and insert a zero-time unlimited `Queue` (`setMaximumCapacity("true")`) between any block whose `onExit` mutates routing fields and a downstream `SelectOutput`.
  - **`Hold` has no `size()`** (PML and Rail alike: agents only pass through it) — count the `Queue` in front of it.
  - **`Hold -> SelectOutput` stale condition trap:** A `Hold` directly feeding a `SelectOutput` lets `SelectOutput` pre-evaluate when the agent enters the upstream `Queue`, caching stale state. Insert a `0.05 s` `Delay` between `Hold` and `SelectOutput` when routing depends on live state at release time.
- **`Delay` evaluates duration BEFORE `onEnter` runs** — compute per-agent durations upstream.
- **`Delay` completion vs departure:** with `Forced pushing` off, a blocked receiver holds the agent in the `Delay`: `On at exit` fires when processing ends, `On exit` only when the agent leaves. Measure processing time from `On enter` to `On at exit`; `On exit` adds downstream blocking to it. A `Queue` with free space after the `Delay` hides the difference. With `Forced pushing` on, the same blockage is a runtime error (`An agent was not able to leave the port`).
- **`Wait.free(agent)`** releases only one agent per event in a tight loop; stagger or use `remove(agent)` for batches — always `break;` after `wait.free(a)` inside a multi-resource dispatch loop (restarting the dispatcher in `0.05 s`), or the next idle resource double-dispatches `wait.get(0)`. Inside `Wait.onEnter`, `wait.free(agent)` defers removal until `onEnter` returns, so companion loops must skip `agent` (`w.get(i) != agent`).
- **`Source.inject(1)`** does not execute `On at exit` synchronously inside `inject()` — pass per-entity metadata through a FIFO queue, not a shared scalar field.
- **`Sink` deletes the agent itself** — never call `remove_<pop>(agent)` inside `Sink.onEnter` (`Error in deleteSelf()`).
- **`Pickup` `On exit`:** `container` is NOT the vehicle (`ClassCastException` if cast).
- **`ResourcePool` failures:** `setEnableFailuresRepairs("true")` alone does nothing (`downtimeSource` defaults to empty `DOWNTIME_LIST`); set `DOWNTIME_RESOURCE_POOL_PROPERTIES` and `setInitialTimeToFailure(...)`. Moving units lack `isIdle()`/`isBusy()` — track via `"On unit state change"`.
- **`Downtime` maintenance reset:** Resetting failures does not force `cyclesToOccurrence` to re-sample — call `breakdown.restartTriggers(station)` in maintenance `onFinish`.
- **Statechart performance:** Replace high-frequency condition-triggered transitions with message transitions on a periodic `"tick"` with a guard (3–5× speedup).
- **Controls & Charts:**
  - `RadioButtons` does not follow programmatic parameter changes — also call `radio.setValue(val, false)`.
  - `Plot` `DataSet` item expression evaluates **once** at startup — refill fixed `DataSet`s instead. In `ParamVariationExperiment`, set `plot.setAutoUpdate(False)` and call `plot.updateData()` in `AfterSimulationRun` so curves refresh after each run.
  - `Plot` X-axis with numeric years adds a thousands separator (`"2,030"`) — set `setHorLabelsPosition(LabelsPositionEnum.NONE)` and draw year labels manually.
  - A `PlainVariable` of type `DataSet` freezes its first-sample text on the canvas — set `setShowAtRuntime(False)`.

---

## 3. Material Handling Library (MHL)

### Conveyors, Spurs & Turntables
- `Convey` fails with `Parameter sourcePath is not specified` until `setSourceType(SOURCE_CURRENT_POSITION)` is set.
- Agent wider than conveyor throws `Incorrect item width` in `ConveyorEnter`. Set item dimensions in `Source` (`changeDimensions`) rather than `ConveyorEnter`. Place a `Queue` before `ConveyorEnter` (cannot accept a 2nd agent while placing the 1st).
- `Convey` to offset stops the **leading edge** at offset (`center + length/2`).
- `ConveyorSimpleStation` defaults to `LOADING_MODE_AFTER_UNLOADING` — switch to `SIMULTANEOUS_WITH_UNLOADING` when appropriate. A `0.80 m` capacity-1 station on a non-accumulating `CONVEYOR_TYPE_BELT` with `0.40 m` cartons deadlocks — use accumulating `CONVEYOR_TYPE_ROLLER` and tight station length (`0.45 m`). Also note `Conveyor.setMaxSpeed(...)` overrides `initialSpeed` unless both track your speed parameter.
- Reversing a conveyor while a `Convey` runs on it ejects agents through `outRedirect` (crashes if unconnected).
- **3D Spur & Bend geometry:**
  1. Branch angle `theta` MUST lie in **`[45°, 135°]`** (angles `< 45°` clamp to `45°` with a visible kink).
  2. Branch endpoint clearance from the main conveyor side edge MUST strictly exceed `(W_branch / 2) * |cos(theta)|` — recommended design margin **`edge_gap >= (W_branch / 2) * |cos(theta)| + 0.35 m`** (typically `0.6–0.75 * W_main`), never `0` or on the main centerline (causes missing 3D cutouts or stretched triangles). Place `spur.setOffset(...)` at the exact ray intersection with the main side edge.
  3. Use circular-arc Bezier bends/U-turns ([point lists](api-workarounds.md#3-medium--low-workarounds)), never faceted polylines.
- **`ConveyorTurntable` & `TransferTable`:**
  - `TransferTable` requires internal passes to form a `90°` angle (use a `Turntable` for multi-direction merges).
  - Track occupied turntable rotation via `tt.getAgent(0).getRotation()` (shortest mod-`PI` diff while `tt.size() > 0`) and slew idle turntables at `30 deg/s` (`Math.toRadians(30.0)`) toward approaching carriers (`dot > 0.85`).
- **Continuous / mass-flow conveyor items:** Track real particle/slot positions `(s[], y[], v[])` so items glide at belt speed, pack smoothly from the accumulation tail, and drain cleanly — never snap-scroll with `(time()*v) % pitch`.

### Transporters, Cranes, Lifts, Storage & Robots
- `MoveByTransporter` forwards the agent BEFORE `On unloading finished` runs — put state updates in `setOnAtExit`.
- `SeizeTransporter` / `MoveByTransporter` with `DEST_XYZ` require `setDestinationLevel("level")` (for the `SeizeTransporter` destination setter see [api-workarounds.md](api-workarounds.md#1-verified-setpropertyvalue-string-keys)).
- Free-space `MoveByTransporter` seize traps:
  - Default `NEAREST` dispatching routes to the incoming `agent` even when `seizeDestinationType = PICKUP_XYZ` — place the agent in space beforehand (`jumpTo` or `Source` `LOCATION_XYZ`), or `"cannot build a route to agent since it is not in space"` is thrown.
  - Picking up an agent that just exited a `Conveyor` (a Free Space obstacle) fails with `Path not found!` unless `PICKUP_XYZ` targets open floor `>= 1.0–1.5 m` clear of the conveyor centerline.
- Live transporter API: `TransporterExtension.setMaximumSpeed(v, MPS)` and `getDistanceTravelled(METER)`.
- **Dense grid AMR routing:** Bidirectional cell-by-cell reservation on dense grids causes pairwise swap deadlocks. Use a **strictly one-way alternating Manhattan grid** (every corner has `in-degree = out-degree = 1`) with BFS over unoccupied cells and idle-robot nudging.
- **Path-guided fleet:** `PATH_GUIDED_NAVIGATION` has **no built-in collision avoidance** unless a **`TransporterControl`** block (`setAvoidCollisions(True)`, `setResolveCollisions(True)`, `setCollisionDetectionTimeout(...)`) is placed on `Main` — without it, transporters pass straight through one another on shared lanes and curves. Idle vehicle at a node is driven through (not an obstacle); idle vehicle on a path blocks followers forever; each home `PointNode` holds only **1** vehicle (always supply `>= maxFleetSize` distinct home `PointNode`s spaced `>= L + minDist` apart); curve speed applies only to arc segments. A second transporter targeting the exact same `(path, offset)` as a seized vehicle stopped in `Delay` can overlap it — serialize station cells via a lock + upstream staging offsets.
- **Free-space navigation:** Never release two AGVs simultaneously to one shared waiting waypoint (overtaking deadlock). Keep yield-crawl `setMaximumSpeed >= 0.15 m/s` (values `< 0.08 m/s` in tight aisles with `>= 8` units trigger collision-avoidance deadlocks).
- Parallel experiments: set `MHLSettings.FREE_SPACE_MIN_AGENTS_FOR_THREAD = Integer.MAX_VALUE` in `BeforeSimulationRunCode` (disable parallel evaluations if MHL + RoadTraffic still stall).
- **Overhead Cranes:**
  - `getCurrentTrolleyOffset()` and `getCurrentHookOffset()` freeze at `0.0` during `MoveByCrane` — use **`crane.getAbsoluteHookPosition(crane.getBridge(i))`** in `try/catch` with cached fallback. `crane.setShowAtRuntime(False)` hides the default gantry while keeping carried loads drawn for custom 3D skins.
  - **`CONCURRENT` mode bent L-path:** In `OVERHEAD_CRANE_MOVEMENT_CONCURRENT`, bridge (`v_x`) and trolley (`v_y`) run at independent speeds, so the shorter axis finishes first and traces a **two-segment bent L-path**, not a straight diagonal. Sample `x(t) = x1 + (x2 - x1)*min(1, t/tx)`, `y(t) = y1 + (y2 - y1)*min(1, t/ty)` over `t in [0, max(tx, ty)]` for geofence checks.
  - Call `agent.setDimensions(L, W, H, METER)` on lifted loads (default `1.0 m` sinks spreaders into tall loads).
  - Guard all `MoveByCrane` XYZ targets with `Double.isFinite(...)` (Road Traffic `Car.getX/Y()` can transiently return `Infinity` at a `ParkingLot`).
  - `MoveByCrane.setDestinationType` takes `SeizeCrane_DestinationType.DEST_XYZ`; seize callback is `setOnSeize`.
- **`Lift`:** Set `onPickupStarted` on **every** landing, not only the main landing.
- **`RackStorage` & `StackerCraneSystem`:**
  - Always call `rack.setSimplifiedAgentAnimation(False)` when storing custom 3D agents (default `True` replaces them with random-color placeholder cubes).
  - Gravity `RackStorage` + `Store(RESOURCE_PML)` throws NPE on early release — use `setMoveAgentTo(AISLE)`.
  - `StackerCraneSystem`: set `rack.setRotation(270.0)` **before** `setServiceType(STACKER_CRANES)` to orient bays along `+X` with rail extension at `-X`. With `POINT_NODE`, place input/output `PointNode`s manually inside the rail extension working area; cell-to-cell reshuffle (`Retrieve -> Store`) must move the agent from output node to `getInputNodes().get(0)` on `Retrieve.onExit`. `Store (RESOURCE_SRM)` does not fire `onStorageFinished` — use `onExit`.
- **Programmatic runtime `new Storage()`:** Instantiate `new Storage()`, configure dimensions/type, add to a new `Level`, call `lv.initialize()` and `presentation.add(lv)` (requires at least one MHL element in the model so Rack System Module loads).
- **Linear-track `Robot`:** MHL `Robot` cannot move its base at runtime — embed `Robot` inside a custom agent ("Visible on upper agent") moved by a path-guided `TransporterFleet`.

---

## 4. Pedestrian Library

- **Seated pedestrians (iron-clad rule):** Never hold seated people in `PedWait` (social-force jitter/spinning). Always use `PedGoTo` → `PedExit` (`setRemoveFromSpace("false")` so they remain drawn) → PML `Delay` (lock exact `setXY`, `setRotation`, `setZ`, and pose `"sit"`/`"sit_desk"`) → `PedEnter` (`setLevel("level")`).
- **Queues:** Use serpentine `TargetLine`s (`LOCATION_LINE`), never an open `PedWait` area.
- **Navmesh, memory & collinearity hazards:**
  - **City-scale NavMesh OOM (`O(Area × Targets)`):** Keep pedestrian `Wall`/`RectangleWall` extents tight around walkable corridors — draw non-walkable outer buildings as 3D `Rectangle` shapes instead of `Wall`s.
  - **Collinear wall/area seal:** Never let a `Wall` lie collinearly on the edge of a `speedRestricted` or `accessRestricted` `PolygonNode`/`RectangleNode` — inset restricted areas by **`0.25–0.30 m`** off all walls. Keep waiting areas clear of walls (even a `0.6 px` overlap causes `Unreachable target`).
  - Keep `PedChangeLevel` lines and `Elevator` doors outside every restricted `AreaNode` and `>= 1.0 m` from walls.
  - Replace zero-thickness 180° hairpin divider `Wall`s with `0.24–0.30 m` wide `RectangleWall`s. Add an invisible `Wall` at `Z = 0` under raised `Z > 0` glass balustrades. Avoid gaps `<= 0.55 m` and dead-end pockets.
- **Timing, coordinates, static params & sweeps:**
  - `PedGoTo` evaluates `Location X`/`Y` BEFORE `onEnter`; `PedService.onExit`/`onEndService` run AFTER downstream `SelectOutput` pre-evaluates (reserve downstream slots in `onBeginService`).
  - `PedWait<T>` exposes `getPeds()`, not `get(int)`.
  - `Attractor.getX()`/`getY()` are **relative to their parent area** — add `area.getX()` / `area.getY()` when passing coordinates to `PedGoTo`/`PedEnter` `LOCATION_POINT` or `setXY`. Conversely, `ServiceWithLine` children (`QueueSerpentine`, `ServiceLine`) use **WORLD coordinates** (not coordinates relative to `ServiceWithLine`) — passing parent-relative coords sends pedestrians toward `(0, 0)`.
  - `PedSelectOutput` ports `out3..out5` default to probability `0.2` each — explicitly set unused `probability3/4/5 = "0.0"` to prevent unconnected-port runtime errors.
  - `PedEnter.level`, `PedService.services`, and `PedEscalator.escalators` evaluate ONCE (no `ped` in scope) — branch via `SelectOutput` into one block per target. `PedEscalator` defaults to `MOVEMENT_DIRECTION_UP`.
  - `PedGoTo`/`PedWait` `LOCATION_POINT` defaults to ground floor — use `TargetLine`s on upper floors.
  - `PedWait` with `ATTRACTOR_CHOICE_FREE` freezes model time when all attractors are full — use `ATTRACTOR_CHOICE_CUSTOM` with fallback.
  - `AreaNode.getPeds()` can return `0` when occupied — scan `pedestrianLevel.getPeds()` directly against coordinates.
  - `AreaNode.setSpeedRestricted(true)` throws at runtime — enable at design time and change only `setMaxSpeed` at runtime. For dynamic closures pedestrians avoid, enable `setAccessRestricted("true")` + `AREA_ACCESS_RESTRICTION_MANUAL` + `setAvoidedIfClosed("true")` at design time and call `area.close()`/`open()`.
  - **Sloped stairs:** Two sloped `RectangleNode` flights per storey (`setSloped(True)`, `SlopeTypeEnum.DZ`, `setSlopeX/Y`, `setDX/DY`, `setDZ`) with flat landings before and after.
  - **`DensityMap` legend:** `x/y/width/height` control the legend box (use ~`70 × 96` so labels don't collide); draw order is creation order, so create `DensityMap` after panel backgrounds.
  - `EscalatorGroup.turnOff()` stops steps while letting pedestrians walk on them; `block()` closes it.
  - **Large pedestrian `ParamVariationExperiment` sweeps:** Can fail with `PedSFMMovementController: Internal multithread error` even with parallel runs off — fall back to seeded `Simulation` runs if a sweep stalls.

---

## 5. Rail, Road Traffic, GIS & System Dynamics

- **Rail:** Set `TrainMoveTo.setRouteType(ROUTE_AUTO)` (default `ROUTE_NOT_SPECIFIED` ignores switches) and `setOffsetFromBeginningOfTrack(...)` explicitly (defaults to `False` = from end). Set `TrainSource.setInitialSpeed("0", ...)` when starting from rest. Never call `getDirection()` on a standing train or `setCruiseSpeed()` while moving. Connect `outHit` if trains can collide (route to `TrainDispose` on pure animation layers). `Hold<Train>` has no `.size()` — place a `Queue` before `Hold`. Rail `Delay`/`TrainMoveTo` have no `contains(train)` — check `t.currentBlock() == block`. Disconnected `RailTrack`s each get an auto-created `RailwayNetwork` (number them uniquely). Rail car 3D models do not render in 2D — add a 2D shape. `block()` closes a track to ALL trains; `STOP_AT_SWITCH` stops right on the switch point (target ~40 m before the switch for clearance).
- **Road Traffic:** One `CarSource` per entry road. Forward lane `0` is kerbside (right-hand traffic). `CarSource.laneDirection` evaluates once (set per-car in `"New car"`); explicit `laneIndex` can evaluate more than once per car (read `getLaneIndex()` downstream instead of drawing random numbers inside it; forcing a car across multiple queued lanes throws `Car failed to change lane`). `CarMoveTo.destination` is a static enum (branch via `SelectOutput` for bidirectional corridors). `RoadNetworkDescriptor` density map colors roads in 3D too — enable only on 2D screen (pause engine before toggling from another thread).
- **GIS:** `GISMap.create(level)` switches agent space to GIS. `GISMap.setOnClickCode` passes `(lat, lon)` in `clickx, clicky`. `moveTo(gisPoint)` follows a `GISNetwork`; to use a `RouteProvider`, move to `(lat, lon)`. `jumpTo(lat, lon)` keeps the previous network node — use `jumpTo(gisPoint)` to re-attach. Build runtime GIS networks via `new GISNetwork(map, "name", true)` + `addAll(points)` + `addAll(routes)` + `initialize()` (`map.add(net)` is not visible). Disable route generalization (`setMapScaleBasedGeneralization(False)`, `setAbsolutePrecisionGeneralization(10)`) for crisp routes. Toggle route visibility instead of runtime `add/remove` (NPE). Only repaint regions whose value changed.
  - **Embedded detail-agent presentations on GIS maps:** The editor draws an embedded agent's whole level at its `<pop>_presentation` design-time point — move non-map presentations off-screen (via `"Latitude"`/`"Longitude"` inside `GISMap`, or `x < 0` elsewhere), and gate detail-screen visibility with `getEngine().getPresentation().getPresentable() == this` so detail screens never render over map markers.
- **System Dynamics:** Every variable/parameter used in a stock/flow/auxiliary formula needs a `Link`. A `Flow` name starts at its valve (mid-flow) and a `StockVariable` name at its centre — make flows `>= ~170 px` (or use `setPointList` with a longer first segment) so names don't overlap; `Link`s follow moved endpoints automatically. Inspect embedded SD agents at runtime via `getEngine().getPresentation().setPresentable(agent)`.

---

## 6. 3D Rendering & Built-in Gallery Reference

- **Draw mode in `Level`:** `.dae` gallery `Object3D`s with `SHAPE_DRAW_3D` inside a `Level` can fail to render in `Window3D` — default to `SHAPE_DRAW_2D3D` for them. Upright sign `Group`s and GLB people below are verified to render with `SHAPE_DRAW_3D`; check any other 3D-only shape on a 3D screenshot.
- **Extruded 2D shapes & rotating `Rectangle`s:** Extruded shapes (`zHeight > 0`) draw side faces in **Line Color** and top in **Fill Color** — match both (and set `"Line Color Code"` whenever `"Fill Color Code"` is dynamic). Closed filled `Polyline` and `Oval` extrude to ~10 px unless `setZHeight(...)` is set. Plain `Agent` entities render as random-colored disks in 3D — create an empty invisible agent type for logical tokens. `Rectangle` rotates around its **top-left corner**, not its center — spin turrets/carousels by placing centered children `(-w/2, -h/2)` inside a `Group` at `(cx, cy)` and rotating the `Group`.
- `Object3D` has no `onClick` (add a transparent shape). `PointNode` draws as a dark disk in 3D (store pure code coords as numbers). Match `agent.setScale(main_ppm)` on embedded agents (`createAgent` defaults to `10.0 px/m`).
- **Upright 3D signs:** `Group` (`SHAPE_DRAW_3D`, `setRotationXCode("-PI/2")`) + thin board + 3D-only `Text` slightly in front. Build 4× larger and scale by `0.25` so small fonts don't clip letter tops. Avoid back-to-back coplanar boards (flicker); stagger multi-line text ~2 cm closer in Z per lower line; use one `Text` per column (`Monospaced` falls back to serif in 3D).
- **`Camera3D` orientation & look-at formula:** `RotationZ` is the horizontal heading `(cos rz, sin rz)` (`0° = +X`, `+90° = +Y`, `180° = -X`, `-90° = -Y`); `RotationX` is the tilt below the horizon (`0° = horizontal`, `+90° = straight down`). Design-time and runtime use the **same** convention, differing only in units (degrees at design time, radians in Java). To aim a camera at `(cx, cy, cz)` toward `(tx, ty, tz)` (same units, e.g. px): `dx = tx - cx`, `dy = ty - cy`, `dz = cz - tz`; `rz = atan2(dy, dx)`, `rx = atan2(dz, hypot(dx, dy))` (convert with `math.degrees(...)` for `Camera3D.setRotationZ/X`, or pass radians directly to `cam.setRotationZ/X(...)` in Java).
- **Gallery people come in two families** (`Utils.get3DObjectNames` names):
  - **Legacy `.dae` figures** `"Person"`, `"Worker"`, `"Office Worker"` (`3d/person.dae`, …) animate their legs automatically under Pedestrian Library `PedGoTo`. Draw them with `SHAPE_DRAW_2D3D` (see the draw-mode note above).
  - **Skinned GLB figures** `"Person 1 (Female)"` … `"Person 9 (Female)"`, `"Worker 1 (Male)"` … `"Worker 8 (Female)"`, `"Office Worker 1 (Male)"` …, `"Police Officer 1 (Male)"` … (`3d/ped_*.glb`, `3d/worker_*.glb`) stay in one static pose unless `"Animation pose code"` switches it. Face `+X` at rotation `0`; `YZX_AXIS_ORDER`. Poses (`"Animation pose code"`): `carry`, `drive`, `idle`, `lie`, `lie_side`, `run_left`, `run_right`, `sit`, `sit_desk`, `stand`, `stand_desk`, `walk_left`, `walk_right`. In `sit`/`sit_desk`, origin is at feet and hips sit ~0.4 m behind. Recolor via `Object3D.setColorTable`. Set GLB `Object3D` to `SHAPE_DRAW_3D` and add a `SHAPE_DRAW_2D` shape (2D GLB icons render broken).
  - For manually controlled gait, use a skinned `.glb` or `.gltf` asset with poses such as `walk_left` and `walk_right`. Check the actual names in the 3D preview. For movement tracked by the agent, use a dynamic expression such as `selectWalkAnimationPose(this, "idle", "walk_left", "walk_right")`. For a figure moved by shape coordinates, switch between the gait poses from the movement state and model time. Use a still pose for a seated or standing figure. `check_people_anim.py` flags constant gait pose expressions and marks ambiguous position expressions for review. Inspect actual movement in a live run, especially for figures driven by functions, variables, or library code.
- **Verified built-in DAE gallery & homonym traps (`resources/3dobjects.xml`, `setAutoScale(True)`):**
  - **Never pick a `Utils.add3DObject` name by substring match alone** — verify category and dimensions in `resources/3dobjects.xml` and inspect a 3D screenshot.
  - **Homonym trap:** `"Shuttle"` (`3d/shuttle.dae`) is an **~11.6 m passenger airport/rail bus**, NOT a warehouse radio shuttle — use `"Automated Guided Vehicle"` (`3d/agv.dae`) or `"Roller Deck AGV"` (`3d/roller_deck_agv.dae`) for low-profile warehouse vehicles.
  - **Buildings** (centred on `(x, y)`, front `+Y`; 2D icon != footprint): `"Building 1"` `16×10×9.4 m`, `"Building 2"` `13×7.7×17.5 m`, `"Building 3"` `17×17×4 m`, `"House"` `11×8 m`.
  - **Rail & Trucks** (face `+X`): `"Intermodal Flat Car 87.8' Unloaded"` = `26.70 m` (`25.22 m` deck at `Z = 1.55 m`, two 40-ft containers at `dx = ±6.25 m`); `"Locomotive 2 Right"` = `17.00 m`, cab `+X` (`"Locomotive 1 Right"` cab `-X`); `"Truck 1"` `6.93 m`, `"Truck 2"` `6.97 m`, `"Truck 3"` `5.05 m` (fifth wheel `Z = 1.09–1.11 m`).
- **Industrial 3D realism, palette & OEM proportions:**
  - Prefer true 3D cylinders (`Oval` + `setZHeight`), rotary carousels with moving internals (`Rotation Code`), and gallery machinery (`Tank 1..3`, `Photo Eye`, `Dynamic Checkweigher`, `Inline Scanner`, `Pallet Wrapper`, `Robot 1`, `Conveyor Sealing Machine`, `Panel 1`, `Controller 1`, `Bottle 1..7`, `Fork Lift Truck`) over abstract gray cubes. Check gallery tunnel clearance before placing it over loads (e.g., `Inline Scanner` is a compact ~0.5 m carton tunnel — oversized coils/carts clip straight through it; build a clearance-checked steel portal arch instead).
  - Use a natural industrial palette: polished concrete `(208, 205, 198)`, brushed stainless `(198, 204, 210)`, acetal chain `(236, 232, 222)`, kraft cardboard `(188, 156, 118)`, muted graphite `(62, 68, 76)` with subtle color-coded trim instead of saturated neon blocks.
  - Match real OEM equipment proportions and reuse native library markup (`Storage`, `Conveyor` with stands, `ConveyorTurntable`, `Lift`, `OverheadCrane`, `TransporterFleet`) wherever possible; carried loads must sit flush on carriers/forks/decks, floor slabs should top flush at `z = 0.00 m` (leaving a `-0.15 m` slab gap makes walking people appear to levitate), and overhead beacons/zones/curtains must be structurally grounded on floor-bolted stanchions or gantry arches rather than floating mid-air.
