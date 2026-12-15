# Reusable Custom Flowchart Blocks Workflow & Local Catalog

Whenever a project uses repeated equipment, multi-block idioms, or custom logic bridging an AnyLogic library gap, manage reusable blocks in a **project-local library and catalog** (rather than burying one-off workarounds in `Main`).

## 1. Mandatory Workflow: Compare → Reuse / Improve → Promote

Before building any custom flowchart logic on a new model:

1. **Compare before building:** Inspect your project's local block catalog (`blocks/CATALOG.md` if present) and compare each physical stage against existing shared blocks.
2. **Reuse or improve in place (*one block per job*):** Never create a parallel duplicate block for the same job. If an existing block almost fits or exposes a hardcoded assumption, generalize it in place with backwards-compatible defaults (new mode, parameter, KPI, or 3D option).
3. **Promote genuinely new blocks:** When bridging a reusable library gap, extract the block into your project's shared custom-blocks library (`Flowchart block = true`, typed `Port`s, grouped `Parameter`s, clean API methods) and register it in the project's local catalog.

---

## 2. Reusable Custom Block Authoring Standard

Every new or generalized custom flowchart block MUST satisfy these engineering requirements so it can be dropped into unrelated models without editing block internals:

1. **Zero host-model coupling:** Never reference `main.*`, concrete host-model agent subclasses (use `Agent`, `Iterable<? extends Agent>`, or a block-owned Java interface), or hardcoded host coordinates inside block code. Pass external space markup (`Robot`, `ConveyorPath`, `OverheadCrane`, `Lift`, `TransporterFleet`, `TargetLine`, `PointNode[]`, `Path[]`), origin coordinates, and agent populations as typed parameters.
2. **Parameterize dimensions, capacities, kinematics, and policies:** Never hardcode fixed counts (lanes, bays, tiers, slots, stations, lines, zones) or fixed physics constants (speeds, accelerations, battery capacities, thresholds, cycle times) inside Java loops or 3D replications when another facility might vary them. Allocate backing arrays to a documented upper bound (`MAX_*`), clamp active runtime counts safely to `[min, MAX_*]`, provide realistic backwards-compatible defaults, and drive 3D replications and geometry expressions dynamically from those parameters.
3. **Toggleable built-in visuals (`drawBuiltIn* = true`):** Ship ready-to-use Hybrid 2D/3D animation with the block (built-in presentation anchored at `(0, 0)` for `PointNode` placement, or a companion `*3D` helper / animated agent type) AND expose a `boolean drawBuiltIn*` parameter (default `true`) so host models with custom architecture or surrounding equipment can hide built-in shapes cleanly without breaking block logic.
4. **Action callbacks, external-feed support & public API:**
   - Expose `ACTION` parameters (`onEnter`, `onComplete`, `onBlocked`, `onAlarm`, `onStateChange`, etc.) so host models wire custom KPIs, downstream routing, or PLC/WMS rules without modifying the block.
   - Where a block includes an optional internal generator/source for standalone use, expose an `external*Only` boolean (default `false`) plus public request/injection methods so host models can drive arrivals from upstream flowcharts or external schedules.
   - Expose public Java query/control functions (`utilization()`, `throughput()`, `resetStats()`, etc.) with warm-up support (`warmUpSec`).
5. **Clean canvas & 3D hygiene:** Keep companion/embedded animation agents free of decorative `Text` shapes (prevents design-time text bleed onto `Main`), with `0 z-fights` under `scripts/check_3d.py` and `0 outside / 0 overlaps` under `scripts/audit_canvas.py`. Recommended layout: `1200 × 700` `ViewArea`s named `viewPresentation`, `viewLogic`, `viewCode` (start `viewCode` items at `y >= viewTop + 20`); `scripts/check_presentations.py` checks the block preview against `viewPresentation`, or against every view area if none has that name. Wire internal ports via pure wrappers (`Connector.setX/Y/PointList` BEFORE `setTargetPort`/`setSource`; see [api-workarounds.md](api-workarounds.md)).
   Keep the icon and external ports together at their connection origin. Give the preview representative design-time coordinates in free space inside its presentation view. To reposition a group in the editor, move its root to preserve child offsets, then verify the runtime position expressions and placement anchors. Inspect the block type at fit-to-content zoom, then check a placed instance and its host population in a live 2D/3D run.
6. **Non-default runtime verification:** Before marking a reusable block done, run at least one live simulation test with **non-default parameters** (changed dimensions/counts, alternate operating mode/policy, custom callbacks, or `drawBuiltIn* = false`) and verify zero build/runtime errors and responsive KPIs.
7. **Library packaging:** Export the shared library model via `File → Export → To AnyLogic Library...` whenever you want the blocks available in the IDE Palette.

---

## 3. Model Scenario Parameterization & Cloud Readiness

When embedding custom blocks (or native library blocks) into a runnable model:

- **Expose scenario levers on `Main`:** Do not leave key operational or equipment knobs (demand rates, speeds, capacities, battery/charger specs, thresholds, cycle times, ABC skew) hardcoded as string literals inside `configure(...)` calls on `Main`. Expose them as `Main` `Parameter`s wired into both the custom block and any matching native library elements (`TransporterFleet`, `Conveyor`, `Source`), keeping `Main`'s `Model data` column strictly non-overlapping (`0 outside, 0 overlaps`).
- **Mirror sweepable parameters into `RunConfiguration`:** Include every operational and design lever an analyst would vary on AnyLogic Cloud or in a Parameter Variation experiment in `RunConfiguration` inputs ([cloud.md](cloud.md#2-runconfiguration-setup)).

---

## 4. Project-Local Catalog Template

If a project has no block catalog yet and introduces reusable custom blocks, create `blocks/CATALOG.md` in the workspace using this structure:

```markdown
# Project Custom Blocks Catalog

Shared library model: `<LibraryModelName>`
Rebuild command: `<rebuild script>`

| Block (+ Companions) | Module / Path | Purpose, Key Parameters & Public API | Used In |
|---|---|---|---|
| `ExampleBlock` + `Example3D` | `blocks/example.py` | Short description, mode/parameters, callbacks, 3D helper. | Model A, Model B |
```
