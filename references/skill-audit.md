# Independent Skill Audit Sub-Skill

Audit updates to `anylogic-dt-api` so ongoing additions stay accurate, compact, well-organized, and portable across machines, teams, and IDEs.

## 0. Clean-Context Rule (Mandatory)

- **Deterministic check (`scripts/audit_skill.py`)** may be run immediately after any edit in the same session.
- **Semantic review and `--update-baseline` MUST run in a fresh independent thread or a clean subagent with zero prior editing history.** If asked to audit this skill inside a session that just edited it, spawn a clean subagent (or ask the user to start a fresh thread) passing ONLY this file (`references/skill-audit.md`) and the output/diff of `scripts/audit_skill.py`.

---

## 1. Run Deterministic Audit First

```bash
python -B <skill>/scripts/audit_skill.py --check --full-diff
```

The script checks YAML frontmatter, line budgets, internal link targets (heading anchors are not checked), Reference Map completeness, bundled `scripts/*.py` syntax and portability, stale doc names, workspace/ticket/bug-ID leakage, machine-specific paths, stray bytecode caches, section placement in `references/library-runtime-recipes.md`, Markdown hygiene, and outputs the unified diff since the last clean baseline (`snapshot.json`).

---

## 2. Review Every Changed Hunk Semantically

Inspect every added or modified line in the diff against six criteria:

1. **Right file and numbered section:**
   - Open DT API defects, setters, enums, `setPropertyValue` keys → `references/api-workarounds.md` (and structured Support tickets → `bugs/DT_API_SUPPORT_BUGS.md` per `references/bug-reporting.md`; bug IDs are expected only there).
   - Library runtime traps → matching numbered section of `references/library-runtime-recipes.md` (`§1` Lifecycle/Java, `§2` PML/Controls/Charts, `§3` MHL, `§4` Pedestrian, `§5` Rail/Road/GIS/SD, `§6` 3D Rendering & Gallery). Reject any unnumbered `##` heading appended at the bottom.
   - Custom blocks pattern, Cloud, films, LinkedIn, bug reporting, skill audit → their dedicated files (keep general 3D/model-acceptance rules out of `films.md`).
2. **Zero project or model leakage:** No project-specific model names, no local workspace paths, no internal issue-tracker or bug-log IDs, no personal language/editor preferences. Every rule must be phrased as general AnyLogic engineering guidance.
3. **Cross-machine & cross-IDE portability:** No user paths (`C:\Users\...`, `/Users/...`), no hardcoded IDE install paths inside `references/*.md`, no IDE/orchestrator-specific commands inside the core skill.
4. **Compactness and zero duplication:** Keep `SKILL.md` under 200 lines (hard cap 450) and references under 250 lines (hard cap 400). Merge overlapping notes into existing bullets rather than appending near-duplicates.
5. **No contradictions or regressions:** Confirm new guidance does not contradict existing rules or re-introduce already-fixed API bugs.
6. **Clarity and accuracy:** Prefer concrete API/runtime facts (exact method/enum names, failure modes, numeric thresholds) over vague advice.

---

## 3. Baseline Update & Reporting Rule

- **Everything clean (`0` static findings and `0` semantic issues):**
  1. Run `python -B <skill>/scripts/audit_skill.py --update-baseline`.
  2. Confirm in one concise sentence that the audit passed and the baseline was updated.
- **Any issue found (static error/warning OR semantic problem):**
  1. Do **not** update the baseline until the issues are resolved.
  2. Report each finding concisely (facts first, file path + line numbers, concrete fix recommendation). Wait for user confirmation before rewriting ambiguous rules or overwriting edits from another active session.

---

## 4. Setting Up Recurring Audits in Any Environment

When installing this skill on a new machine or when the user asks for periodic checks, proactively offer to configure a recurring schedule suited to their environment:

- **Linux / macOS (`cron`):** Daily check at 09:00 (`--check --quiet` exits `0` silently when unchanged & clean, `1`/`2` when findings or unreviewed edits exist):
  ```cron
  0 9 * * * python3 -B /path/to/anylogic-dt-api/scripts/audit_skill.py --check --quiet || python3 -B /path/to/anylogic-dt-api/scripts/audit_skill.py > /tmp/anylogic-skill-audit.log 2>&1
  ```
- **Windows (Task Scheduler):** Create a daily task running `python -B <skill>/scripts/audit_skill.py --check` (optionally piping non-zero output to a notification or fresh CLI agent run).
- **Git repository (pre-commit hook / GitHub Actions CI):** Run `python -B <skill>/scripts/audit_skill.py --strict` on any commit or PR touching the skill directory (fails CI on static errors or warnings without needing a local snapshot).
- **Agent IDE schedulers (automation plugins or built-in task schedulers):** Configure a lightweight daily script tick running `audit_skill.py --json`; spawn a fresh independent audit thread pointing to `references/skill-audit.md` **only** when `errors`, `warnings`, or `changed` is non-empty.
