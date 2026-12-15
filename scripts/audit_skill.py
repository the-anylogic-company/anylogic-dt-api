#!/usr/bin/env python3
"""Portable deterministic auditor and diff generator for the anylogic-dt-api skill.

Pure Python 3 standard library; zero IDE/orchestrator dependencies.
Exit codes:
  0 — clean (or no static errors in default mode)
  1 — static errors found
  2 — warnings or unreviewed changes found (in --check / --strict modes)
"""

from __future__ import annotations

import argparse
import ast
import difflib
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent

# Generic portability & cleanliness checks (append org-specific patterns via ANYLOGIC_SKILL_AUDIT_EXTRA_LEAK_RE)
STALE_RE = re.compile(r"\b(?:DRAFT|_skill_draft|MODEL_RULES(?:\.md)?|DT_API_BUGS(?:\.md)?|DT_API_NOTES(?:\.md)?)\b")
LEAK_RE = re.compile(r"(?:`[CHML]\d+`|\([CHML]\d+(?:,\s*[CHML]\d+)*\)|\bModel1\d\d\b|\b[A-Z]{2,5}-\d{4,6}\b)")
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
WIN_ABS_PATH_RE = re.compile(r"[A-Za-z]:\\(?:Users|Program Files)\\[^\s`\"')]+")
UNIX_USER_PATH_RE = re.compile(r"(?:/Users/|/home/)[A-Za-z0-9._-]+/[^\s`\"')]+")
MOJIBAKE_RE = re.compile(r"(?:â€”|â€“|â†’|â€œ|â€\x9d|Ã[©¨ª«¬­®¯°±²³´µ¶·¸¹º»¼½¾¿]|Ð[ -¿]Ð)")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]*)?\)")

# Section-placement heuristics for references/library-runtime-recipes.md
RECIPE_SECTION_RULES = [
    (
        re.compile(
            r"\b(?:StackerCraneSystem|RackStorage|ConveyorSpur|ConveyorSimpleStation|FREE_SPACE_NAVIGATION|TransporterExtension|OVERHEAD_CRANE_MOVEMENT_CONCURRENT)\b"
        ),
        {3},
        "MHL runtime rule placed outside §3 (Material Handling Library)",
    ),
    (
        re.compile(r"\b(?:Wait\.onEnter|wait\.free|SelectOutputChecker)\b"),
        {2},
        "PML Wait/SelectOutput trap placed outside §2 (Process Modeling)",
    ),
    (
        re.compile(r"\b(?:RailStopline|TrainMoveTo|TrainSource|RailroadSwitch)\b"),
        {5},
        "Rail Library rule placed outside §5 (Rail, Road Traffic, GIS & SD)",
    ),
]


def extra_leak_regex() -> re.Pattern[str] | None:
    raw = os.environ.get("ANYLOGIC_SKILL_AUDIT_EXTRA_LEAK_RE", "").strip()
    return re.compile(raw) if raw else None


def default_state_file() -> Path:
    env_state = os.environ.get("ANYLOGIC_SKILL_AUDIT_STATE")
    if env_state:
        return Path(env_state)
    return Path.home() / ".cache" / "anylogic-dt-api" / "snapshot.json"


def iter_skill_md_files(skill_dir: Path) -> list[Path]:
    return sorted(p for p in skill_dir.rglob("*.md") if p.is_file())


def iter_skill_py_files(skill_dir: Path) -> list[Path]:
    scripts_dir = skill_dir / "scripts"
    if not scripts_dir.is_dir():
        return []
    return sorted(p for p in scripts_dir.glob("*.py") if p.is_file())


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_snapshot(state_file: Path) -> dict:
    if not state_file.exists():
        return {}
    return json.loads(state_file.read_text(encoding="utf-8"))


def save_snapshot(state_file: Path, files_map: dict[str, str]) -> None:
    state_file.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "files": {
            rel: {"sha256": sha256_text(text), "text": text}
            for rel, text in sorted(files_map.items())
        },
    }
    state_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def audit_skill(skill_dir: Path = SKILL_DIR) -> tuple[list[str], list[str], dict[str, str]]:
    errors: list[str] = []
    warnings: list[str] = []
    files_map: dict[str, str] = {}
    extra_leak = extra_leak_regex()

    if not skill_dir.exists():
        return [f"Target skill folder missing: {skill_dir}"], [], {}

    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        errors.append("SKILL.md is missing")
        return errors, warnings, {}

    for path in iter_skill_md_files(skill_dir):
        rel = path.relative_to(skill_dir).as_posix()
        try:
            raw = path.read_bytes()
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"{rel}: not valid UTF-8 ({exc})")
            continue
        if b"\r\n" in raw:
            warnings.append(f"{rel}: uses Windows CRLF line endings (normalize to LF)")
        files_map[rel] = text
        lines = text.splitlines()
        # bugs/ holds the DT API bug log and its sent/ archive: IDs and length are expected there
        is_bug_log = rel.startswith("bugs/")

        # 1. Line budgets
        if is_bug_log:
            pass
        elif rel == "SKILL.md":
            if len(lines) > 450:
                errors.append(f"SKILL.md: {len(lines)} lines exceeds 450-line hard limit")
            elif len(lines) > 200:
                warnings.append(f"SKILL.md: {len(lines)} lines exceeds 200-line target budget")
        else:
            if len(lines) > 400:
                errors.append(f"{rel}: {len(lines)} lines exceeds 400-line hard limit")
            elif len(lines) > 250:
                warnings.append(f"{rel}: {len(lines)} lines exceeds 250-line target budget")

        # 2. Frontmatter on SKILL.md
        if rel == "SKILL.md":
            fm_match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
            if not fm_match:
                errors.append("SKILL.md: missing or malformed YAML frontmatter")
            else:
                fm = fm_match.group(1)
                name_m = re.search(r"^name:\s*(.+)$", fm, re.M)
                desc_m = re.search(r"^description:\s*(.*)$", fm, re.M)
                if not name_m:
                    errors.append("SKILL.md: frontmatter missing 'name'")
                else:
                    name_val = name_m.group(1).strip().strip("'\"")
                    if name_val != skill_dir.name:
                        errors.append(f"SKILL.md: frontmatter name '{name_val}' != directory '{skill_dir.name}'")
                    if len(name_val) > 64:
                        errors.append(f"SKILL.md: name exceeds 64 chars ({len(name_val)})")
                    if not NAME_RE.match(name_val):
                        errors.append(f"SKILL.md: name '{name_val}' must be lowercase letters, numbers, and single hyphens")
                    if any(w in name_val for w in ("anthropic", "claude")):
                        errors.append(f"SKILL.md: name '{name_val}' uses reserved word")
                if not desc_m:
                    errors.append("SKILL.md: frontmatter missing 'description'")
                else:
                    desc_raw = desc_m.group(1).strip()
                    if desc_raw in ("|", ">", "|-", ">-"):
                        block_lines = []
                        for bl in fm[desc_m.end():].splitlines():
                            if bl.startswith((" ", "\t")) or not bl.strip():
                                block_lines.append(bl.strip())
                            else:
                                break
                        desc_val = " ".join(x for x in block_lines if x)
                    else:
                        desc_val = desc_raw.strip("'\"")
                    if not desc_val:
                        errors.append("SKILL.md: frontmatter 'description' is empty")
                    elif len(desc_val) > 1024:
                        errors.append(f"SKILL.md: description exceeds 1024 chars ({len(desc_val)})")
                    if "<" in desc_val or ">" in desc_val:
                        warnings.append("SKILL.md: frontmatter description should not contain XML angle brackets")
                compat_m = re.search(r"^compatibility:\s*(.*)$", fm, re.M)
                if compat_m:
                    compat_raw = compat_m.group(1).strip()
                    if compat_raw in ("|", ">", "|-", ">-"):
                        block_lines = []
                        for bl in fm[compat_m.end():].splitlines():
                            if bl.startswith((" ", "\t")) or not bl.strip():
                                block_lines.append(bl.strip())
                            else:
                                break
                        compat_val = " ".join(x for x in block_lines if x)
                    else:
                        compat_val = compat_raw.strip("'\"")
                    if not compat_val:
                        errors.append("SKILL.md: frontmatter 'compatibility' is empty")
                    elif len(compat_val) > 500:
                        errors.append(f"SKILL.md: compatibility exceeds 500 chars ({len(compat_val)})")

        # 3. Internal links
        for idx, line in enumerate(lines, 1):
            for match in MD_LINK_RE.finditer(line):
                target = match.group(1).strip()
                if not target or target.startswith(("http://", "https://", "mailto:", "file://")):
                    continue
                resolved = (path.parent / target).resolve()
                if not resolved.exists():
                    errors.append(f"{rel}:{idx}: broken link target '{target}'")

        # 4. Stale doc names & internal leakage
        for idx, line in enumerate(lines, 1):
            m = STALE_RE.search(line)
            if m:
                errors.append(f"{rel}:{idx}: stale archived reference '{m.group(0)}'")
            lm = None if is_bug_log else LEAK_RE.search(line)
            if lm:
                warnings.append(f"{rel}:{idx}: internal/tracker leakage '{lm.group(0)}' reduces portability")
            if extra_leak:
                em = extra_leak.search(line)
                if em:
                    warnings.append(f"{rel}:{idx}: workspace leakage '{em.group(0)}' reduces portability")

        # 5. Cross-machine path portability (allow placeholder examples like C:\Users\... in skill-audit.md)
        for idx, line in enumerate(lines, 1):
            for pat in (WIN_ABS_PATH_RE, UNIX_USER_PATH_RE):
                m = pat.search(line)
                if not m:
                    continue
                if rel == "references/skill-audit.md" and "..." in m.group(0):
                    continue
                warnings.append(
                    f"{rel}:{idx}: machine-specific absolute path '{m.group(0)}' reduces skill portability"
                )

        # 6. Markdown & encoding hygiene
        fence_count = sum(1 for line in lines if line.lstrip().startswith("```"))
        if fence_count % 2 != 0:
            errors.append(f"{rel}: unbalanced fenced code blocks ({fence_count} fences)")

        seen_headings: dict[str, int] = {}
        in_code = False
        for idx, line in enumerate(lines, 1):
            if line.lstrip().startswith("```"):
                in_code = not in_code
                continue
            if line.startswith(("<<<<<<<", ">>>>>>>")):
                errors.append(f"{rel}:{idx}: merge conflict marker found")
            if MOJIBAKE_RE.search(line):
                warnings.append(f"{rel}:{idx}: possible UTF-8 mojibake sequence")
            if not in_code and re.match(r"^#{2,3}\s+", line):
                norm = line.strip().lower()
                if norm in seen_headings:
                    warnings.append(
                        f"{rel}:{idx}: duplicate heading '{line.strip()}' (first at line {seen_headings[norm]})"
                    )
                else:
                    seen_headings[norm] = idx

        # 7. Section placement heuristics for library-runtime-recipes.md
        if rel == "references/library-runtime-recipes.md":
            cur_sec = 0
            in_code = False
            for idx, line in enumerate(lines, 1):
                if line.lstrip().startswith("```"):
                    in_code = not in_code
                    continue
                sec_m = re.match(r"^##\s+(\d+)\.", line)
                if sec_m and not in_code:
                    cur_sec = int(sec_m.group(1))
                    continue
                if not in_code and re.match(r"^##\s+", line) and line.strip().lower() != "## contents":
                    warnings.append(f"{rel}:{idx}: unnumbered H2 heading '{line.strip()}' outside §1-§6 structure")
                    continue
                if cur_sec <= 1 or in_code:
                    continue
                for pat, allowed_secs, msg in RECIPE_SECTION_RULES:
                    if cur_sec not in allowed_secs and pat.search(line):
                        warnings.append(f"{rel}:{idx}: {msg} (currently in §{cur_sec})")

    # 8. Orphan reference files (every references/*.md must be linked in SKILL.md)
    skill_text = files_map.get("SKILL.md", "")
    for rel in sorted(files_map):
        if rel.startswith("references/") and rel not in skill_text:
            errors.append(f"SKILL.md: Reference Map is missing '{rel}'")

    # 9. Bundled Python scripts syntax, leakage, CRLF & snapshot tracking
    for py_path in iter_skill_py_files(skill_dir):
        rel = py_path.relative_to(skill_dir).as_posix()
        try:
            raw = py_path.read_bytes()
            src = raw.decode("utf-8")
            ast.parse(src, filename=str(py_path))
            # compile() also catches errors ast.parse accepts, e.g. a misplaced `from __future__` import
            compile(src, str(py_path), "exec", dont_inherit=True)
        except Exception as exc:
            errors.append(f"{rel}: Python syntax/read error ({exc})")
            continue
        if b"\r\n" in raw:
            warnings.append(f"{rel}: uses Windows CRLF line endings (normalize to LF)")
        files_map[rel] = src
        if py_path.name == "audit_skill.py":
            continue
        for idx, line in enumerate(src.splitlines(), 1):
            sm = STALE_RE.search(line)
            if sm:
                errors.append(f"{rel}:{idx}: stale archived reference '{sm.group(0)}'")
            lm = LEAK_RE.search(line)
            if lm:
                warnings.append(f"{rel}:{idx}: internal/tracker leakage '{lm.group(0)}'")
            if extra_leak:
                em = extra_leak.search(line)
                if em:
                    warnings.append(f"{rel}:{idx}: workspace leakage '{em.group(0)}'")
            for pat in (WIN_ABS_PATH_RE, UNIX_USER_PATH_RE):
                pm = pat.search(line)
                if pm and ("\\Users\\" in pm.group(0) or "/Users/" in pm.group(0) or "/home/" in pm.group(0)):
                    warnings.append(f"{rel}:{idx}: hardcoded user path '{pm.group(0)}'")

    # 10. Stray bytecode caches inside skill directory
    pycache_hits = list(skill_dir.rglob("__pycache__")) + list(skill_dir.rglob("*.pyc"))
    if pycache_hits:
        warnings.append(f"skill directory contains {len(pycache_hits)} stray __pycache__/.pyc artifact(s)")

    return errors, warnings, files_map


def compute_changes(state_file: Path, files_map: dict[str, str]) -> tuple[list[str], str]:
    snap = load_snapshot(state_file)
    prev_files = snap.get("files", {})
    changed: list[str] = []
    diffs: list[str] = []

    for rel in sorted(set(prev_files.keys()) | set(files_map.keys())):
        old_text = prev_files.get(rel, {}).get("text")
        new_text = files_map.get(rel)
        if old_text == new_text:
            continue
        if old_text is None:
            changed.append(f"ADDED {rel}")
        elif new_text is None:
            changed.append(f"REMOVED {rel}")
        else:
            changed.append(f"MODIFIED {rel}")
        lines = difflib.unified_diff(
            (old_text or "").splitlines(keepends=True), (new_text or "").splitlines(keepends=True),
            fromfile=f"a/{rel}", tofile=f"b/{rel}", n=2,
        )
        diffs.append("\n".join(line[:-1] if line.endswith("\n") else f"{line}\n\\ No newline at end of file"
                               for line in lines))

    return changed, "\n\n".join(d for d in diffs if d)


def main() -> int:
    ap = argparse.ArgumentParser(description="Portable deterministic auditor for anylogic-dt-api")
    ap.add_argument("--state", type=Path, default=None, help="Path to snapshot.json baseline")
    ap.add_argument("--update-baseline", action="store_true", help="Save current skill contents as clean baseline")
    ap.add_argument("--check", action="store_true", help="Exit non-zero if any error, warning, or unreviewed diff exists")
    ap.add_argument("--strict", action="store_true", help="CI mode: exit non-zero on any static error or warning (ignores baseline diff)")
    ap.add_argument("--quiet", action="store_true", help="Suppress output when clean")
    ap.add_argument("--json", action="store_true", help="Print JSON payload")
    ap.add_argument("--full-diff", action="store_true", help="Include every changed hunk in the output")
    args = ap.parse_args()

    state_file = args.state or default_state_file()
    errors, warnings, files_map = audit_skill(SKILL_DIR)
    changed, diff_text = ([], "") if args.strict else compute_changes(state_file, files_map)
    if not args.full_diff and len(diff_text) > 12000:
        diff_text = diff_text[:12000] + "\n... [diff truncated; use --full-diff for semantic review]"

    if args.update_baseline:
        if errors or warnings:
            print("Refusing to update baseline while static findings exist:", file=sys.stderr)
            for e in errors:
                print(f"  ERROR: {e}", file=sys.stderr)
            for w in warnings:
                print(f"  WARN:  {w}", file=sys.stderr)
            return 1 if errors else 2
        save_snapshot(state_file, files_map)
        if not args.quiet:
            print(f"Baseline updated ({len(files_map)} files) -> {state_file}")
        return 0

    clean = not errors and not warnings and not changed
    if args.json:
        print(
            json.dumps(
                {
                    "target": str(SKILL_DIR),
                    "state_file": str(state_file),
                    "files_checked": len(files_map),
                    "errors": errors,
                    "warnings": warnings,
                    "changed": changed,
                    "diff": diff_text,
                    "clean": clean,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    elif not (args.quiet and clean):
        print(f"Target: {SKILL_DIR}")
        print(f"Files checked: {len(files_map)} | Errors: {len(errors)} | Warnings: {len(warnings)} | Changed: {len(changed)}")
        for e in errors:
            print(f"  ERROR: {e}")
        for w in warnings:
            print(f"  WARN:  {w}")
        for c in changed:
            print(f"  DIFF:  {c}")
        if diff_text:
            print("\n--- Unified Diff ---")
            print(diff_text)

    if errors:
        return 1
    if (args.check or args.strict) and (warnings or changed):
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
