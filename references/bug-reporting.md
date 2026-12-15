# Logging DT API Bugs & Sending Reports to AnyLogic Support

Keep two synchronized records when you encounter a **Design-Time Python API defect** (library runtime traps go to [library-runtime-recipes.md](library-runtime-recipes.md); bugs in a project's own model are not logged here):

1. **Working workaround for agents (when maintaining this skill locally and the directory is writable):** Add a concise 1–2 line entry to [api-workarounds.md](api-workarounds.md) so future builds avoid the trap immediately.
2. **Support handover ticket:** Append a structured bug entry to `bugs/DT_API_SUPPORT_BUGS.md` inside this skill's directory (create it from the template below if missing) so the user can periodically forward a clean batch to AnyLogic Support at `support@anylogic.com`. The log travels with the skill, so every agent that uses it sees the verified bugs.
3. **Commit the log to the skill's git repository** right after each update (see [§2](#2-entry-format--severity-dt_api_support_bugsmd)). Commit only when the skill has a repository of its own (`git -C <skill> rev-parse --show-toplevel` prints the skill directory itself); otherwise keep the file there anyway, skip the commit, and offer to share the new entries with the skill maintainers as a pull request or issue.

---

## 1. Before Logging a Bug

1. **Confirm it is an actual DT API defect on the current IDE build**, using only public wrappers (`Workspace`, `Model`, `Agent`, generated classes, `BaseWorkspaceElement`, `Utils`).
2. **Deduplicate:** Check `bugs/DT_API_SUPPORT_BUGS.md` (open unsent bugs) and the `bugs/sent/` archive.
   - If the exact bug is already logged, do **not** duplicate it.
   - If an already-logged bug changed behavior or was partially fixed in a newer IDE build, append a dated **Update** line to the existing entry (or reference its old ID if already sent).
   - If a previously logged bug is verified fixed on the current build, move its ID to the **"Resolved in current build"** header note instead of leaving stale entries in the open report.

---

## 2. Entry Format & Severity (`DT_API_SUPPORT_BUGS.md`)

Append each new bug to the end of its severity section using the next free sequential ID listed in the header (never reuse IDs that have been sent to Support):

| Severity | Prefix | Criteria |
|---|---|---|
| **Critical** | `C` | IDE hangs/crashes or needs restart, model corruption, silent data loss, or a core task is impossible |
| **High** | `H` | Feature impossible through public wrappers (missing element class/property; only manual UI or non-wrapper workaround) |
| **Medium** | `M` | Wrong result, silent failure, or compile/runtime break from a valid API call; wrapper workaround exists |
| **Low** | `L` | Inconsistency, misleading error message, missing getter/unit doc, or minor ergonomics gap |

Entry template:

```markdown
**<ID> (YYYY-MM-DD). Short factual summary of the defect.**
AnyLogic 8.9.11+ (build YYYY-MM-DD, package `anylogic_design_time_api` <version>): `<exact Python call>` -> expected: <expected behavior> -> actual: `<exact exception or wrong result>`. Workaround: <wrapper workaround or "none; manual step in IDE">.
```

File template (when creating `bugs/DT_API_SUPPORT_BUGS.md`):

```markdown
# AnyLogic Design-Time Python API — Open Unsent Bug Report (for AnyLogic Support)

- **Environment:** AnyLogic 8.9.11+ (build `YYYY-MM-DD`), `anylogic_design_time_api` `<version>` shipped with the IDE.
- **Last sent to AnyLogic Support:** `never` (or `YYYY-MM-DD`, archive path).
- **Resolved in current build (sent IDs not reused):** none yet.
- **Open unsent bugs in this report:** `0 Critical`, `0 High`, `0 Medium`, `0 Low` (**0 open entries**).
- **Next free ids:** **`C1, H1, M1, L1`**

## Critical

## High

## Medium

## Low
```

Always advance `Next free ids` and `Open unsent bugs` in the header of `DT_API_SUPPORT_BUGS.md` in the same edit.

Then commit only that file in the skill's repository, without touching other staged or unstaged changes:

```bash
git -C <skill> add bugs/DT_API_SUPPORT_BUGS.md
git -C <skill> commit -m "DT API bugs: add <IDs>" -- bugs/DT_API_SUPPORT_BUGS.md
```

Never push without the user's request. Never put tokens, credentials, customer names or private paths into the log: it is shared with everyone who uses the skill.

---

## 3. Periodic Reminder to Send to AnyLogic Support

Never email, upload, or submit a bug report automatically. Instead, proactively **remind the user** to review and forward `DT_API_SUPPORT_BUGS.md` to AnyLogic Support (`support@anylogic.com`) whenever any of these triggers holds (check the header metadata when logging a bug or finishing a model batch):

- **Count threshold:** `>= 5` new open bugs have accumulated since `Last sent`.
- **Time threshold:** `>= 14` days have elapsed since `Last sent` and at least 1 open bug is waiting.
- **High-impact trigger:** Any new **Critical (`C`)** or **High (`H`)** defect was just logged.

Keep the reminder to 1–2 concise sentences in the user's language: state how many unsent bugs are in `DT_API_SUPPORT_BUGS.md`, when the last report was sent, and highlight any new `Critical`/`High` IDs. Offer a ready email draft to `support@anylogic.com` with the open entries pasted in.

---

## 4. After the User Sends a Report

When the user confirms a batch was sent to AnyLogic Support:

1. Copy the sent contents of `bugs/DT_API_SUPPORT_BUGS.md` into `bugs/sent/DT_API_SUPPORT_BUGS_sent_<YYYY-MM-DD>.md` (creating `bugs/sent/` if needed).
2. Clear the sent entries from `DT_API_SUPPORT_BUGS.md`, keeping its header, severity sections, updated `Last sent` date (with the sent ID ranges), and `Next free ids` (never reset numbering).
3. Commit the archive and the reset bug file together in the skill's repository (`git -C <skill> add bugs/` + `git -C <skill> commit -m "DT API bugs: sent <date>" -- bugs/`).
4. Confirm in one line that the handover archive was created and the active bug file is reset for the next cycle.
