# anylogic-dt-api scripts

QA, fix-up and audit helpers for AnyLogic models edited through the Design-Time Python API. Most scripts work on a model open in the AnyLogic IDE or read its saved `.alp` file without changing it; `audit_skill.py` checks this skill, `cloud_safe.py` builds Java code text, and `capture_window.py` grabs a running simulation window.

## Requirements

- AnyLogic 8.9.11 or newer with the Design-Time API connector
- Python 3.11 or newer (tested on 3.13)
- The `anylogic_design_time_api` package. The IDE bundles the released markup API; the general API (agent logic, library blocks, experiments, Run Configuration, Cloud export) is the pip preview: `python -m pip install anylogic-design-time-api==8.9.12.dev1`. `_env.add_anylogic_path()` puts the preview first when it carries the general API and the IDE copy does not, otherwise the IDE's copy, so the Python wrapper matches the IDE's Java side.

The scripts never install packages themselves. Install the dependencies once (prefer the hash-pinned lockfile for deterministic installs):

```bash
pip install --require-hashes -r requirements.lock
```

(`requirements.txt` holds the loose ranges used to generate `requirements.lock`.)

| Package  | Needed by                                                                       | Required                                          |
| -------- | ------------------------------------------------------------------------------- | ------------------------------------------------- |
| `py4j`   | every script that talks to the IDE (the IDE package imports it)                 | yes                                               |
| `Pillow` | `check_3d.py` (exact TrueType text metrics), `capture_window.py` (PNG encoding) | optional — both fall back to the standard library |

`audit_skill.py`, `check_flowcharts.py`, `check_people_anim.py`, `check_presentations.py`, `check_saved_model.py` and `cloud_safe.py` use the standard library only.

External tools and optional packages (not in `requirements.txt`):

| Tool | Needed for |
|---|---|
| `screencapture` (macOS) or `xdotool` + ImageMagick `import` / `scrot` (Linux) | `capture_window.py` outside Windows |
| `ffmpeg` (or `imageio-ffmpeg`) | recording films ([films.md](../references/films.md)) |
| Playwright with a browser | recording AnyLogic Cloud dashboard clips ([films.md](../references/films.md)) |

## Before running

1. Open the model in AnyLogic.
2. Start the Design-Time API connector from the AnyLogic toolbar and copy the token from its dialog. Toggle the connector off and on to get a new token, for example before editing another model.
3. Give the token to the scripts, preferably through the `ANYLOGIC_TOKEN` environment variable or `~/.anylogic_dt_token`. `./token.txt` and `<scripts>/token.txt` also work; never commit or share a `token.txt`.

Optional environment variables: `ANYLOGIC_DIR` (AnyLogic install folder, found automatically in the default location) and `ANYLOGIC_MODELS_DIR` (models folder, default `~/Models`).

## Usage

```bash
python -B rules_check.py "My Model"                # QA gate: findings + STYLE notes
python -B rules_check.py "My Model" --house-style  # also count the presentation conventions as findings
python -B check_saved_model.py "Model.alpx"        # offline: duplicate Ids, open SelectOutput ports, detached presentations
python -B audit_skill.py --check                   # deterministic audit of the skill itself
```

Every command-line script prints its usage with `-h`. The table in `../SKILL.md` §4 lists what each one does.

<!-- anylogic-dt-api scripts by Aleksandr Safronov, simulation engineer -->
