# Contributing to `anylogic-dt-api`

Thanks for helping keep this skill accurate, compact, and portable across teams, operating systems, and coding agents.

## Scope

Contributions welcome here:
- Verified Design-Time Python API workarounds (`references/api-workarounds.md`)
- AnyLogic library runtime recipes (`references/library-runtime-recipes.md`)
- Clarifications or improvements to [SKILL.md](SKILL.md) and other `references/*.md` guides
- Portable QA checks and helper fixes in `scripts/`

Out of scope for this repository:
- Project-specific or customer-specific model rules, names, or paths
- General AnyLogic product bug reports and modeling support (send those to [support@anylogic.com](mailto:support@anylogic.com))

## Before Opening a Pull Request

1. **Place edits in the right file and section** — see the semantic checklist in [references/skill-audit.md](references/skill-audit.md).
   - DT API defects, setters, enums, and `setPropertyValue` keys go to `references/api-workarounds.md`.
   - Library runtime traps go into the matching numbered section (`§1`–`§6`) of `references/library-runtime-recipes.md`.
   - If you add a new `references/*.md` file, link it from the Reference Map in `SKILL.md`.
2. **Keep everything portable and compact:**
   - Use LF (`\n`) line endings and UTF-8 encoding.
   - No personal machine paths, workspace paths, tokens, customer names, or internal issue-tracker IDs.
   - Respect the line budgets (`SKILL.md` target `<= 200` lines; reference files target `<= 250` lines). Merge overlapping notes into existing bullets instead of duplicating them.
3. **Script rules (`scripts/*.py`):**
   - Target Python 3.11+.
   - Keep scripts dependency-free beyond `py4j` (required for IDE calls) and optional `Pillow`. Never auto-install packages inside scripts.
   - Never commit `token.txt`, `.env`, or `__pycache__/`.
4. **Run the built-in linter:**

```bash
python -B scripts/audit_skill.py --strict
```

CI runs the same check on every pull request; all errors and warnings must be `0`.

## Pull Request Tips

- Keep PRs focused on one topic or script fix.
- Note the AnyLogic build (e.g., `8.9.11`) where you verified a new API workaround or script change.
- Fill out the PR checklist in `.github/pull_request_template.md`.
