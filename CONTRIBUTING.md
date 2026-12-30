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

## How to Contribute

We accept contributions by email for now; pull requests are closed on GitHub. Write to [support@anylogic.com](mailto:support@anylogic.com?subject=anylogic-dt-api%20contribution) with the subject `anylogic-dt-api contribution` and include:

- **One finding per email:** the proposed text or a patch, and the file it belongs to.
- **How to reproduce it:** a minimal setup, the expected and observed results, and the AnyLogic build (e.g., `8.9.11`). We re-run each finding before publishing it.
- **How to credit you:** a name and an optional GitHub handle for the [README](README.md#acknowledgements), or a note that you prefer no mention.

By sending a contribution you confirm that you have the right to share it and agree to license it under the repository's [Apache License 2.0](LICENSE). Please leave out customer data and confidential models.

## Before Sending a Patch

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
python -B -m unittest discover -s tests
```

CI runs both on every push; all errors and warnings must be `0`.
