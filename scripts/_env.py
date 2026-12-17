"""Cross-machine environment helpers for AnyLogic Design-Time API scripts.

Resolves AnyLogic's Python package, the connector auth token, and the Models folder
without hardcoded user paths. The IDE bundles the released markup API only (presentation,
space markup, material-handling markup); the general API (agent logic, library blocks,
experiments, Run Configuration, Cloud export) ships as the pip preview
(`python -m pip install anylogic-design-time-api==<preview>`). A pip-installed package
with the general API wins; otherwise the IDE's bundled package goes first on sys.path.
"""

from __future__ import annotations

import glob
import os
import re
import sys
from pathlib import Path

__author__ = "Aleksandr Safronov, simulation engineer"

sys.dont_write_bytecode = True


def _version_key(path_str: str) -> list[tuple[int, int | str]]:
    """Natural numeric sort key so AnyLogic 9.0 > 8.9.11 > 8.9.9."""
    return [(0, int(tok)) if tok.isdigit() else (1, tok.lower()) for tok in re.split(r"(\d+)", path_str)]


def _has_general_api(root: str | Path) -> bool:
    """The package under `root` carries the general API (agent logic, blocks, experiments)."""
    return (Path(root) / "anylogic_design_time_api" / "generated" / "GeneratedAgentLogic.py").is_file()


def _pip_general_api(exclude: set[str]) -> str | None:
    """A sys.path entry (e.g. site-packages) holding the general-API package, or None."""
    for entry in sys.path:
        if entry and os.path.normcase(os.path.abspath(entry)) not in exclude and _has_general_api(entry):
            return entry
    return None


def add_anylogic_path() -> str:
    """Put the right `anylogic_design_time_api` first: the pip preview with the general API when the IDE
    bundles only the markup API, else the IDE's bundled package."""
    candidates: list[str] = []
    env_dir = os.environ.get("ANYLOGIC_DIR")
    if env_dir:
        candidates.append(env_dir)

    if sys.platform == "win32":
        found = glob.glob(r"C:\Program Files\AnyLogic*")
    elif sys.platform == "darwin":
        found = glob.glob("/Applications/AnyLogic*.app/Contents/Resources")
    else:
        found = glob.glob("/opt/anylogic*") + [str(Path.home() / "anylogic")]

    candidates.extend(sorted(found, key=_version_key, reverse=True))

    for c in candidates:
        p = Path(c)
        if (p / "anylogic_design_time_api").is_dir():
            s = str(p)
            if not _has_general_api(p):
                pip = _pip_general_api({os.path.normcase(os.path.abspath(x)) for x in candidates})
                if pip:
                    while s in sys.path:
                        sys.path.remove(s)
                    return pip
            while s in sys.path:
                sys.path.remove(s)
            sys.path.insert(0, s)
            return s

    raise SystemExit(
        "AnyLogic installation with a bundled 'anylogic_design_time_api' package not found. "
        "Set ANYLOGIC_DIR to the AnyLogic install folder (the one containing anylogic_design_time_api)."
    )


def get_token(cli_token: str | None = None) -> str:
    """Resolve the AnyLogic Python connector token from CLI, env, or local token files."""
    if cli_token and cli_token.strip():
        return cli_token.strip()
    env_tok = os.environ.get("ANYLOGIC_TOKEN", "").strip()
    if env_tok:
        return env_tok

    cwd = Path.cwd()
    script_dir = Path(__file__).resolve().parent
    search_paths = [
        cwd / "token.txt",
        script_dir / "token.txt",
        Path.home() / ".anylogic_dt_token",
    ]
    for p in search_paths:
        if p.is_file():
            tok = p.read_text(encoding="utf-8").strip()
            if tok:
                return tok

    raise SystemExit(
        "AnyLogic connector token not found. Set ANYLOGIC_TOKEN env var, write ./token.txt, or save ~/.anylogic_dt_token"
    )


def models_dir() -> Path:
    """Return the AnyLogic Models directory (ANYLOGIC_MODELS_DIR or ~/Models)."""
    env_dir = os.environ.get("ANYLOGIC_MODELS_DIR")
    if env_dir:
        return Path(env_dir)
    return Path.home() / "Models"


def find_alp(name_or_path: str) -> str | None:
    """Find a model's .alp file by path or model name (read-only)."""
    if name_or_path.lower().endswith(".alp") and os.path.isfile(name_or_path):
        return name_or_path

    pattern = str(models_dir() / "*" / "*.alp")
    matches = glob.glob(pattern)
    # A model's own file is <Models>/<name>/<name>.alp; copies in other folders are backups.
    for f in matches:
        if os.path.basename(f)[:-4] == name_or_path and os.path.basename(os.path.dirname(f)) == name_or_path:
            return f
    for f in matches:
        if os.path.basename(f)[:-4] == name_or_path:
            return f
    for f in matches:
        try:
            with open(f, encoding="utf-8", errors="ignore") as fh:
                head = fh.read(4000)
        except Exception:
            continue
        if f"<Name><![CDATA[{name_or_path}]]></Name>" in head:
            return f
    return None
