# AnyLogic Cloud Readiness, Upload & Analytical Experiments

Making every finished model **Cloud-ready** is recommended, even when upload itself waits for the user's request: the same model then runs in Cloud experiments and in filmed experiment clips.

## Contents
1. [Cloud-Neutral `Main` Rules](#1-cloud-neutral-main-rules)
2. [`RunConfiguration` Setup](#2-runconfiguration-setup)
3. [Uploading & Cloud Analytical Experiments](#3-uploading--cloud-analytical-experiments)
4. [Experiment Design & Result Checks](#4-experiment-design--result-checks)

---

## 1. Cloud-Neutral `Main` Rules

AnyLogic Cloud ignores desktop experiments (`Simulation`, `ParamVariationExperiment`) and runs `Main` directly through `RunConfiguration` (both headless virtual time and animated real time):

1. **No `getExperiment()` & valid in-run controls:** `getExperiment()` is unavailable in Cloud. Layout-fixing choices go on a settings screen inside `Main` that spawns/removes the system agent; in-run controls only change parameters that can genuinely change mid-run. Design for responsive 1-CPU Cloud execution without dropping features.
2. **Never overwrite Cloud inputs from the welcome page:** Wrap `BeforeSimulationRunCode` with `scripts/cloud_safe.py`:
   ```python
   sim.setBeforeSimulationRunCode(cloud_safe(SIM_CODE, SIM_BEFORE))
   ```
   Values are copied to `Main` ONLY when the user moved a welcome-page control away from its default.
3. **Guard `setRealTimeMode(true)`:** Wrap any post-warm-up switch back to real time with `if (getEngine().getRealTimeMode())` so headless Cloud runs stay in virtual time and never stall.
4. **No leaked anonymous `DynamicEvent`s:** see [library-runtime-recipes.md](library-runtime-recipes.md#1-agent-lifecycle--general-java) §1 (they hang `Engine.stop()` in Cloud).
5. **External data files:** For any `ExcelFile` opened from code (`new ExcelFile("data.xlsx", false)`), embed a gzipped Base64 fallback in `AdditionalClassCode` and catch `Exception` around `readFile()` so desktop keeps reading `.xlsx` while Cloud falls back seamlessly.
6. **Viewport scaling:** Call `view3D.navigateTo()` / `view2D.navigateTo()` on `Main`'s own `ViewArea` in `Main.StartupCode` so Cloud animation scales `1200 × 700` cleanly instead of cropping to `1000 × 600`.
7. **Default start flag:** Any `autoStart`-style parameter defaults to `true` on `Main` (desktop `Simulation` can override to `false` for interactive welcome) so headless Cloud runs execute and produce real non-zero outputs.

---

## 2. `RunConfiguration` Setup

Configure via `model.getRunConfiguration()` (set the root agent before `setInputs`; `setInputs`/`setOutputs` replace the whole list, so read, modify and write it back):
- **Inputs (`rc.setInputs([...])`):** Business levers only; hide internal sweep/warm-up switches. Document code-number meanings in the model's `README.md`.
- **Outputs (`rc.setOutputs([...])`):** `Output` elements (`scripts/add_outputs.py`) + key charts.
- **Stop time:** Warm-up + measured horizon — **never** leave at default `100`!
- **Start date:** Match `Simulation`.
- **Memory:** match the `Simulation` experiment ([SKILL.md](../SKILL.md) §2).
- **Model description:** Clear English `model.setDescription(...)` for Cloud discoverability.

---

## 3. Uploading & Cloud Analytical Experiments

- **HARD RULE — Consent & Visibility:**
  - **Upload only with explicit user consent.** A standing authorization recorded in the workspace counts within its stated scope. Offer an upload and wait for consent when none applies.
  - **New models default to private (`publish=False`).** For a new version, verify the existing model's visibility and use the same Cloud name and visibility within the authorized scope. Use `publish=True` to keep an existing public model public or when the user explicitly authorizes making a model public. If you cannot establish visibility for an existing model, resolve it before exporting.
- **Upload API:**
  - Run `scripts/rules_check.py "<Model Name>" --cloud` first (`0 findings`; `--cloud` makes its Cloud checks binding: inputs, outputs, `Output` elements and stop time != `100`).
  - Upload from the running IDE via `model.exportToCloud(cloud_name, publish=publish, include_sources=False)`, with `publish` set by the consent and visibility rules above. `exportToCloud` saves the model first, so unsaved edits go to disk too, and it uses the IDE's Cloud sign-in (official `docs/run-configuration.md`).
  - Never print, hardcode, or commit Cloud credentials or API keys — store them in environment variables or a user-level secret file outside the project repo.
- **Post-upload verification & analytical dashboards:**
  1. Run & verify the Cloud `Simulation` reaches 100% with real non-zero outputs (via AnyLogic Cloud web UI or Cloud Open API).
  2. Configure, rerun, and inspect the relevant analytical experiments on the uploaded version. Follow the design and result checks in §4.
  3. Set Cloud categories, application areas, methods, and tags on the model's Cloud page.
     Read back all four lists on the model's **General** tab after upload. Check that the description explains the decision being modeled. An empty tag list or a sole default category leaves this check open.

## 4. Experiment Design & Result Checks

Use these checks for desktop and Cloud experiments.

1. **Start with the decision.** Identify the baseline, feasible alternatives, primary KPI, and any trade-off or limit that would change the decision. For explicit alternatives, use desktop Compare Runs or Parameter Variation, or Cloud Variation. For uncertain assumptions, use desktop Sensitivity Analysis or Monte Carlo, or Cloud Monte Carlo 2nd order when sampling input distributions. Use Optimization for a validated objective with the relevant controls and constraints. A full grid can be easier to interpret when there are only a few combinations.
2. **Trace controls and metrics to runtime.** Check that each alternative changes the policy, capacity, or process it claims to change. For a resource-count comparison, verify the number of resources actually available to do work. Check where each KPI is measured, its denominator and units, and its treatment of warm-up and empty runs. Label estimates as estimates. For a key KPI, add a contrast case where a plausible measurement mistake would give a different number (for example, processing time with the downstream block free and then blocked). Select measures that respond to the decision, such as waiting time or service level for staffing and rehandling per dispatch for storage policy. Use one unit when two KPIs differ only by a unit conversion.
3. **Run a fair comparison.** Hold unrelated inputs and the evaluation protocol constant. Use a common observation window for fixed-horizon studies and a common stopping rule for time-to-event studies. Vary factors together when their interaction matters. For stochastic models, use enough replications to judge the size of the effect against run-to-run variation. Match random seeds or input traces across alternatives when practical. If results look similar, check that the inputs reached the runtime, inspect the KPI formula, and test the relevant operating range. Report a small or uncertain effect when the data support it.
4. **Show the decision on the dashboard.** Put the primary KPI first and show scenario names, units, and relevant spread or trade-offs. Use labeled 2D comparisons for discrete scenarios. Reserve surfaces for two quantitative factors with a grid dense enough to support interpolation. When a native chart pools scenarios or hides an essential factor, use a supported 2D view and provide a grouped chart or table from those same run results.
5. **Verify saved results.** After a Cloud version change, read back the current inputs, chart bindings, and any applicable ranges, replication settings, or optimization objective. Confirm the results contain the expected scenario groups and runs, and reopen the dashboard to check that each chart renders meaningful data.
