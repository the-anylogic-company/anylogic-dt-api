---
name: anylogic-dt-api
description: Builds, edits, audits, verifies, films, and deploys AnyLogic (8.9.11+) simulation models via the Design-Time Python API (anylogic_design_time_api). Use when creating or modifying AnyLogic models, flowcharts, space markup, 2D/3D animation, reusable custom blocks, experiments, AnyLogic Cloud Run Configurations/uploads, presentation films, or auditing this skill itself.
license: Apache-2.0
compatibility: Requires AnyLogic 8.9.11+ with the Design-Time Python API connector, Python 3.11+ and py4j. Agent logic, library blocks and experiments need the general Design-Time API preview, pip install anylogic-design-time-api==8.9.12.dev1. Optional - Pillow for 3D text metrics and PNG capture; ffmpeg and Playwright for films.
---

# AnyLogic Design-Time Python API

Use Python 3.11+ with AnyLogic 8.9.11+ and its Design-Time Python API enabled. The IDE bundles only the released markup API (presentation, space markup, material-handling markup). The general API — agent logic, library blocks, experiments, Run Configuration, `exportToCloud` — is the pip preview: `python -m pip install anylogic-design-time-api==8.9.12.dev1` (ask the user to install it; scripts never install packages). `scripts/_env.py` picks the pip preview when it carries the general API and the IDE copy does not, otherwise the IDE's bundled package (a package that does not match the IDE's Java side fails with `Py4JException: Method ... does not exist`). Install `py4j` (and optionally `Pillow`) per [scripts/README.md](scripts/README.md); the scripts never install packages themselves.

**Connector token:** start the Design-Time API connector from the AnyLogic toolbar and copy the token from its dialog; toggling the connector off and on issues a new token.

## Reference Map (Read on Demand)

For normal API usage, read the official agent docs shipped with the IDE package (`<AnyLogic>/anylogic_design_time_api/AGENTS.md` and `docs/*.md`). Their cleanup advice to delete an agent's children must skip the default `Level` (see below). Then load only the reference file relevant to the current task:
- **Open API bugs, workarounds & `setPropertyValue` keys:** [references/api-workarounds.md](references/api-workarounds.md)
- **Library runtime traps (PML, MHL, Pedestrian, Rail, Road, GIS, SD & 3D gallery):** [references/library-runtime-recipes.md](references/library-runtime-recipes.md)
- **Reusable custom blocks workflow & local catalog template:** [references/custom-blocks.md](references/custom-blocks.md)
- **Experiment design and verification, Cloud readiness, RunConfiguration & upload consent:** [references/cloud.md](references/cloud.md)
- **Presentation films (`film.mp4`) & Cloud experiment clips:** [references/films.md](references/films.md)
- **LinkedIn post editorial rules (share finished work):** [references/linkedin.md](references/linkedin.md)
- **Logging DT API bugs, committing the log & reporting to AnyLogic Support:** [references/bug-reporting.md](references/bug-reporting.md)
- **Independent skill audit sub-skill & recurring schedule setup:** [references/skill-audit.md](references/skill-audit.md) *(run semantic review ONLY in a fresh thread or clean subagent without edit history)*

---

## 1. Hard Boundaries & Quick Start

1. **Wrappers only:** Use `Workspace`, `Model`, `Agent`, `BaseWorkspaceElement`, `BaseFlowchartBlockElement`, `Utils`, and `anylogic_design_time_api.generated.*`. Never call `.workspace.get*Manager()` directly — the **only** sanctioned exception is creating `Output` elements (no generated class yet).
2. **Never edit `.alp` files or `~/Models/*` directly:** Every edit goes through the Design-Time API. Read-only XML inspection via Python scripts is allowed.
3. **One model per editing session:** Import from the IDE's own package and refresh the connector token before editing another model. Keep IDE calls sequential. On `Py4JAuthenticationError` / `Py4JNetworkError`, refresh or ask for the token and retry at most once. See [connector and batch workarounds](references/api-workarounds.md#2-critical--high-impact-api-defects).
4. **Build scripts are the source of truth:** Apply targeted fixes via a patch script AND update the build scripts so a full rebuild reproduces the model with `0 exceptions`. Save (`model.saveModel()`) after every clean build stage. Never kill `AnyLogic` unprompted.
5. **Language & clarity:** Model internals (names, labels, UI, charts, descriptions, comments) are **English** (unless the user requests another language); reply to the user in their language with clear, factual engineering prose.
6. **No external paths in model code:** Model Java code, resources, and temporary sync files must use only relative paths inside the model's own folder.
7. **Clean, portable skill updates & bug tracking:** Always log newly verified DT API bugs in the skill's own [bugs/DT_API_SUPPORT_BUGS.md](bugs/DT_API_SUPPORT_BUGS.md), commit it to the skill's own git repository (skip if it has none), and remind the user to send it to `support@anylogic.com` when a trigger in [references/bug-reporting.md](references/bug-reporting.md) §3 holds. When maintaining this skill locally (if the skill directory is writable), record general workarounds in their matching numbered section — **no project-specific model names, no workspace paths, no internal bug/ticket IDs, no personal machine paths, and no duplicates** — and run `python -B <skill>/scripts/audit_skill.py` immediately; run semantic review only in a fresh independent thread/subagent per [references/skill-audit.md](references/skill-audit.md).

### Starter Script Template
```python
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path("<skill>/scripts")))
from _env import add_anylogic_path, get_token
add_anylogic_path()

from anylogic_design_time_api import *
from anylogic_design_time_api.generated import *

ws = Workspace(get_token())         # default port 25333; token sources: see section 4
model = ws.getModel("My Model")     # throws ElementNotFoundException if missing
main = model.getAgent("Main")
lv = main.getLevels()[0]            # NEVER delete an agent's default Level!

# Core unit conventions & gotchas:
# - Design-time setRotation(...) & Camera3D.setRotationX/Z: DEGREES (180.0, -90.0)
# - Runtime Java code & dynamic "Rotation Code": RADIANS
# - Agent.setScale(float_px_per_meter): MUST pass float (pixels per meter)
# - Model.setModelTimeUnit(ModelTimeUnitEnum.*), NOT TimeUnits.*
# - `from ...generated import *` shadows stdlib `datetime` and `pathlib.Path` (markup class `Path`)
#   -> use `import datetime as dt` and `import pathlib`
# - Experiment names must start with an uppercase letter (they become Java class names)
# - Enum getters return py4j JavaObject: str(val) == Enum.MEMBER.value.split('.')[-1]
# - Colors: Utils.getIntFromARGB(a, r, g, b)

res = model.buildModel()
assert "raised 0 exceptions" in res, res
model.saveModel()
```

### Creation Parent Rules
- **Agent parent (`Main` / custom agent):** `ViewArea`, `Parameter`, `PlainVariable`, `CollectionVariable`, `Function`, `TableFunction`, `CustomDistribution`, `Event`, `DynamicEvent`, `Schedule`, `Port`, `Connector`, `RouteProvider`, `TrafficLight`, `Output`, `StockVariable`, `Flow`, `AuxVariable`, `Link`, and library blocks (`Source.create(agent)` or `agent.createEmbeddedObject("Type")`).
- **Level parent (`agent.getLevels()[0]`):** Shapes (`Rectangle`, `Oval`, `Text`, `Polyline`, `Group`, `Object3D`, `Camera3D`, `Window3D`, `GISMap`), space markup (`Path`, `PointNode`, `RectangleNode`, `PolygonNode`, `Wall`, `Conveyor`, `OverheadCrane`, `Crane`, `RackStorage`, `Lift`, `Elevator`, `EscalatorGroup`, `Road`, `RoadJunction`, `RailTrack`, `ServiceWithArea`, `ServiceWithLine`).
- **Markup/Chart parent:** `ConveyorSimpleStation`/`PositionOnConveyor`/`ConveyorSpur` → `Conveyor`; `RailStopline` → `RailTrack`; `RoadStopline`/`BusStop`/`ParkingLot` → `Road`; `GISPoint`/`GISRoute`/`GISRegion` → `GISMap`; `PlotExpression` → `Plot`/`TimePlot`; `DataSequenceExpression` → `TimeStackChart`.

---

## 2. Model Design & Presentation Conventions

Architecture and naming apply to every model. Screens, headers, welcome page, canvas layout and flowchart geometry are **recommended defaults**: follow the project's own conventions when it has them. `rules_check.py` reports deviations from these defaults as `STYLE` notes and counts them only with `--house-style`.

### Architecture & Naming
- **Domain libraries first (no decorative flowcharts):** Prefer Material Handling, Pedestrian, Rail, Road Traffic, Fluid, Statecharts, and System Dynamics over PML `Delay` + hand-drawn shapes. Every library flowchart placed on `Logic` must drive real simulation flow, transit delays, or moving agents — never leave zero-rate/disconnected library blocks as decoration while hand-coding mass balance or queues in periodic Java ticks, and never fake moving vehicles with static shapes toggled by `Visible Code` where `Rail`, `Road Traffic`, or `MHL` agents apply.
- **Reusable custom blocks:** Follow `Compare → Reuse / Improve → Promote` ([references/custom-blocks.md](references/custom-blocks.md)) — maintain a project-local block catalog, generalize existing blocks in place (*one block per job*), and ship Hybrid 2D/3D presentation.
- **Reuse repeated equipment:** Build 2D/3D geometry + logic once in an agent/block type (origin `(0, 0)` on anchor) and place instances on `Main` via `PointNode`s. Parameterize identical flowchart chains.
- **Readable, purposeful models:** Research real-system layouts, equipment, and numbers first; record open engineering assumptions in `README.md` under `Decisions to confirm`. Put logic in `Function`s, state in `PlainVariable`s, modes in `Statechart`s; keep `AdditionalClassCode` and `StartupCode` short. Include a warm-up so the system is active at `t = 0` and collect KPIs after warm-up.
- **Naming:** Human camelCase names (`arrivalsSlider`, `cameraFlying`, `bay12`). Never random/time suffixes, hex IDs, coordinates, technical prefixes (`gui`, `ui`, `tmp`, `probe`), or numbered placeholder titles (`Model1`, `Model2`).

### Screens, Headers, Welcome Page & Fonts (Recommended)
- **1200 × 700 px grid:** Every `ViewArea` and experiment window is `1200 × 700`. Screens never overlap the 2D/3D scene or yard extent.
- **Screen split:** `3D` (first if the model has 3D; full-screen `Window3D`, camera links, flying camera), `2D` (plan + controls + small KPIs), `Statistics` (optional), `Logic` (flowcharts only), `Model data` (parameters, variables, populations, events — never on `2D`).
- **Default header palette by primary library** (applied across screens, welcome page, and experiments; header shapes **2D-only**; match neutral/domain hues for other libraries unless a project specifies its own branding):

  | Primary Library | Bar RGB | Title Block RGB | Active Tab RGB |
  |---|---|---|---|
  | **Material Handling (MHL)** | `(174, 134, 222)` | `(118, 66, 178)` | `(142, 96, 198)` |
  | **Pedestrian** | `(126, 204, 146)` | `(46, 148, 82)` | `(86, 176, 114)` |
  | **Rail** | `(242, 204, 96)` | `(204, 148, 24)` | `(224, 176, 58)` |
  | **Process Modeling / General** | `(125, 190, 250)` | `(30, 135, 225)` | `(85, 160, 240)` |

- **Welcome page (`Simulation`):** Keep `"Skip experiment screen"` **OFF** when saved. Plain AnyLogic example style: matching header (no nav links), short English description, 3D picture, scenario controls matching in-model controls, 1-line start hint. **No cards, pills, drawn schematics, colored callouts, or experiment results.**
- **Navigation, 3D cameras, fonts & memory:** Every experiment needs `ViewArea(0, 0, 1200, 700)` with `viewX.navigateTo()` in `InitialSetupCode`; `Main.StartupCode` navigates to `view3D`/`view2D`. Every `Window3D` uses `NavigationTypeEnum.FULL`; pass `follow=false` for static cameras and `true` only for animated `cameraFlying`/`cameraFollow`. Place cameras outside solid boxes; never overlay panels on `Window3D`. Use platform font aliases (`SansSerif`, `Serif`, `Monospaced`, `Dialog`, `DialogInput`, and CSS `monospace` for space-aligned tables), **never italic**, bold sparingly, max **`1024 MB`** memory, and write a clear `Model.Description` (`>= 80` chars).
- **Clean canvases:** Keep agent data in tidy columns inside the `1200 × 700` blue frame (`x >= 180, y = 80..620`), free of decorative `Text` shapes on embedded agents. Delete unneeded `<block>_presentation` shapes on `Main` and move non-map embedded-agent presentations off-screen (see GIS note in [references/library-runtime-recipes.md](references/library-runtime-recipes.md)).

### Flowcharts, System Dynamics, Realism & Experiments (Layout Recommended)
- **Flowcharts:** Straight H/V links only (place blocks by port heights and run `scripts/straighten_links.py`); a link with right-angle bends is fine (`straighten_links.route_right_angles`). Sources/`Enter` on the left; `SelectOutput` false exit straight down; `Exit → Enter` only for loops back, row wraps and jumps `>= 300 px`, never to dodge a bend; end every chain in `Sink` or an `Exit` whose `On exit` hands the agent on. When a rework replaces part of a chain, delete by the connector graph (every block left without links or code references), not by a hand-written name list. `scripts/check_flowcharts.py` (inside `rules_check.py`) flags orphan blocks, unfed `Enter`s, dead-end `Exit`s and short bridges. Horizontal gap `>= max(135, (len(A)+len(B))/2 * 7.8 + 26)` px; row captions `>= 38 px` above icons. Lay out `Model data` columns by widest label (`scripts/data_columns.py`).
- **System Dynamics:** Straight H/V flow pipes to stock centres, clouds at free ends, ~80–100 px spacing, nothing within `40 px` of a valve, `Link` for every referenced element. Keep SD inputs beside what they feed (never in `Model data`).
- **2D/3D realism:** Prefer built-in 3D gallery models (`Utils.get3DObjectNames(lv)`) over primitive boxes; semi-transparent enclosing walls (ARGB alpha `90–120`, ~35–48% opacity); `>= 0.03–0.05 m` clearance (`0 z-fights`); static texts fit inside plates (`0 texts`); no pass-throughs; carried/stacked loads sit flush with matching rotation. Verify that people change poses as they walk (see [3D gallery and walking poses](references/library-runtime-recipes.md#6-3d-rendering--built-in-gallery-reference)). Seated pedestrians, pedestrian queues and MHL spur geometry follow [library-runtime-recipes.md](references/library-runtime-recipes.md) §3–§4.
- **Experiments:** Start with the decision, a baseline, an input that actually changes model behaviour, and a KPI that measures the intended effect. Record these in the model's `README.md`. Use the [experiment design and result checks](references/cloud.md#4-experiment-design--result-checks) for desktop and Cloud experiments.

---

## 3. Validation Loop & Customer Acceptance Gate

Follow this loop **model by model** (verify live via `ws.getModels()` — never mark models done from memory):

1. **Full rebuild:** After a Git merge, first run `check_saved_model.py "<path>"`: with duplicate Ids the API edits the wrong element. Run full rebuild script → assert `raised 0 exceptions` → `model.saveModel()`.
2. **Automated QA gate (`0 findings`):** Run `python -B <skill>/scripts/rules_check.py "<Model Name>"` (`STYLE` notes are advisory). Fix findings by running CLI scripts (`fix_3d.py`, `fit_texts.py`, `fix_rotations.py`) or importing Python helpers (`straighten_links.straighten`, `data_columns.lay_out`, `cloud_safe.cloud_safe`) until `0 findings`. `rules_check.py` reads `.alp` only; for a split `.alpx`, run `check_saved_model.py "<path>"` and inspect the rest live.
3. **Long virtual-time run:** `0` run errors, realistic KPIs, zero stuck agents or deadlocks.
4. **Visual, video & Customer Acceptance Gate (mandatory):** Inspect live screenshots of every screen (required on every platform). Whenever video capture is available (or before final presentation/film delivery), also review 60–120 s of recorded video per 3D camera. Reject and fix immediately if ANY of these appear:
   - **Drive-through / clipping:** `FREE_SPACE_NAVIGATION` cutting through 3D-only obstacles, or inline highway nodes where vehicles clip waiting loads (use path-guided fleets or real obstacles, off-highway spurs, and adjacent buffer pads).
   - **Stacked / chaotic load piles:** Unlimited single-point `Delay`/`Queue` staging or random overlapping spawns inside an open `RectangleNode` (use deterministic slots, saddles, or accumulating zones).
   - **Teleports, decorative flowcharts & bare props:** `jumpTo` replacing physical handling; zero-rate/decorative library blocks hiding Java-tick queues or static `Visible Code` vehicles; bare tractor cabs without semi-trailers/flatbeds; wrong-category/wrong-scale gallery assets; empty gray slabs without spatial context (aisles, bollards, fencing); motionless decorative props; racks without uprights/beams.
   - **Skewed KPIs or dead cuts:** KPIs true by construction, throughput above physical ceiling, experiment inputs that do not change the intended behaviour, or frozen 5–8 s video cuts.
5. **Cleanup & late-edit re-check:** Mark temporary capture/debug code with a `// <tool> (temporary)` comment (e.g. `// film (temporary)`) so `rules_check.py` finds leftovers; remove all such hooks and `setBypassInitialScreen(True)`, re-run `<skill>/scripts/rules_check.py`, rebuild with `0 exceptions`, and save.
6. **Near-completion offer (Cloud + LinkedIn):** Proactively offer:
   - **AnyLogic Cloud:** Follow the [upload consent and visibility rules](references/cloud.md#3-uploading--cloud-analytical-experiments).
   - **Film experiment clips:** Follow the [experiment clip workflow](references/films.md): Cloud dashboards by default, a desktop recording for experiment types unavailable in Cloud.
   - **LinkedIn post:** Offer one copy-ready English draft grounded strictly in verified run figures, so the work reaches other modelers ([references/linkedin.md](references/linkedin.md)).

---

## 4. Bundled Portable Scripts (`<skill>/scripts/`)

All scripts auto-discover the AnyLogic install (`ANYLOGIC_DIR` or default OS path), connector token (`ANYLOGIC_TOKEN` or `~/.anylogic_dt_token` preferred; `./token.txt` and `<skill>/scripts/token.txt` also work — never commit them), and Models folder (`ANYLOGIC_MODELS_DIR` or `~/Models`). Run CLI scripts directly (`python -B <skill>/scripts/<script> -h` for flags) instead of loading their source into context; import helper modules from Python. Dependencies and setup: [scripts/README.md](scripts/README.md) (`py4j` required, `Pillow` optional; nothing is installed automatically):

| Script | Mode | Purpose |
|---|---|---|
| `_env.py` | Import | Resolve bundled IDE package path, connector token, Models folder, and `.alp` path |
| `rules_check.py` | Run (CLI) | Master QA gate for canvas, connectors, flowchart leftovers, 3D, animation, block previews, Cloud and conveyor spurs (`--house-style` counts `STYLE` notes, `--cloud` only the Cloud ones) |
| `audit_canvas.py` | Run (CLI) | Bounding-box overlap & `ViewArea` check across all agents and experiments |
| `check_3d.py` / `fix_3d.py` | Run (CLI) | Detect and auto-fix 3D z-fighting and text-on-plate overflow |
| `check_people_anim.py` | Run (CLI) | Static indicators of frozen poses in saved 3D figures |
| `check_saved_model.py` | Run (CLI) | Offline check of an `.alp` or split `.alpx`: duplicate Ids, open `SelectOutput` ports, detached presentations (called by `rules_check.py` for Ids) |
| `check_flowcharts.py` | Run / Import | Saved XML checks for orphan blocks, open `SelectOutput` ports, unfed `Enter`s, dead-end `Exit`s and short `Exit → Enter` bridges (called by `rules_check.py`) |
| `check_presentations.py` | Import | Saved XML checks for detached presentations and misplaced custom-block previews (called by `rules_check.py`) |
| `fit_texts.py` / `fix_rotations.py` | Run (CLI) | Auto-fit overflowing plate texts; fix radian-vs-degree design-time rotations |
| `straighten_links.py` / `move_blocks.py` | Run / Import | Straighten slanted flowchart links (CLI or `straighten()`); move blocks while preserving connectors & custom-block `Port` links (`move_blocks()`) |
| `data_columns.py` | Import | Auto-layout `Model data` columns by widest label (`0 overlaps`) |
| `add_outputs.py` / `cloud_safe.py` | Run / Import | Create Cloud `Output` elements (`add_outputs.py` CLI); guard welcome-page `BeforeSimulationRunCode` against overwriting Cloud inputs (`cloud_safe()`) |
| `sampled_plot.py` | Import | Convert `TimePlot` series to evenly-sampled `DataSet` + self-restarting `Event` + `HH_MM` |
| `capture_window.py` | Run (CLI) | Capture live simulation/experiment windows to PNG (`PrintWindow` on Windows + stdlib PNG fallback) |
| `audit_skill.py` | Run (CLI) | Portable deterministic linter & diff generator for this skill ([references/skill-audit.md](references/skill-audit.md)) |

<!-- Skill compiled from field work by Aleksandr Safronov, simulation engineer. -->
