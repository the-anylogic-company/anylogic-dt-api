# anylogic-dt-api

Agent Skill and portable Python QA toolkit for building, editing, auditing, filming, and deploying **AnyLogic 8.9.11+** simulation models via the Design-Time Python API (`anylogic_design_time_api`).

Works with any coding agent that supports the Agent Skills format (`SKILL.md`), including Claude Code, Codex, Cursor, and Antigravity.

## What's Inside

| Path | Purpose |
| --- | --- |
| [SKILL.md](SKILL.md) | Core agent instructions: hard boundaries, starter template, design conventions, QA validation loop, and script index |
| [references/](references/) | On-demand topic guides loaded only when needed: [DT API workarounds](references/api-workarounds.md), [library runtime recipes](references/library-runtime-recipes.md), [custom blocks](references/custom-blocks.md), [AnyLogic Cloud & experiments](references/cloud.md), [presentation films](references/films.md), [LinkedIn drafts](references/linkedin.md), [bug reporting](references/bug-reporting.md), and [skill audit](references/skill-audit.md) |
| [scripts/](scripts/README.md) | Portable CLI QA checks and Python layout/fix-up helpers (`rules_check.py`, `audit_canvas.py`, `check_3d.py`, `fix_3d.py`, `straighten_links.py`, `audit_skill.py`, and more) |
| [bugs/DT_API_SUPPORT_BUGS.md](bugs/DT_API_SUPPORT_BUGS.md) | Structured template for logging verified DT API defects to report to AnyLogic Support |

## Requirements

- **AnyLogic 8.9.11+** with the Design-Time Python API connector enabled
- **Python 3.11+** (tested on 3.13)
- Python dependencies for the bundled scripts (never installed automatically):

```bash
pip install --require-hashes -r scripts/requirements.lock
```

(`scripts/requirements.txt` lists the unpinned ranges; regenerate `scripts/requirements.lock` with `uv pip compile requirements.txt --universal --python-version 3.11 --generate-hashes --no-header -o requirements.lock`.)

`py4j` is required for scripts that connect to the IDE; `Pillow` is optional (`audit_skill.py` and the `.alp` static checks use the Python standard library only). Always use the `anylogic_design_time_api` package bundled with the AnyLogic IDE — [`scripts/_env.py`](scripts/_env.py) puts it ahead of any pip-installed copy automatically.

## Installation

### Project-local skill (Claude Code / git clone)

```bash
git clone https://github.com/the-anylogic-company/anylogic-dt-api.git .claude/skills/anylogic-dt-api
```

### Agent Skills CLI

```bash
npx skills add the-anylogic-company/anylogic-dt-api
```

## Quick Start

1. Open your model in AnyLogic 8.9.11+.
2. Start the **Design-Time API** connector from the AnyLogic toolbar and copy the session token.
3. Provide the token via the `ANYLOGIC_TOKEN` environment variable or `~/.anylogic_dt_token` (never commit a `token.txt`).
4. Run the QA gate on an open model:

```bash
python -B scripts/rules_check.py "My Model"
python -B scripts/rules_check.py "My Model" --house-style
```

See [scripts/README.md](scripts/README.md) for all environment variables and optional tools (`ffmpeg`, Playwright).

## Contributing & Support

- **Skill improvements, workarounds, recipes, and QA scripts:** see [CONTRIBUTING.md](CONTRIBUTING.md).
- **Skill self-check:** run `python -B scripts/audit_skill.py --strict` before opening a pull request.
- **AnyLogic product bugs or modeling support:** contact [support@anylogic.com](mailto:support@anylogic.com).

## License

Licensed under the [Apache License, Version 2.0](LICENSE).
