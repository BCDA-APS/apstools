#!/usr/bin/env python3
"""Update standard copyright notices to the current year.

This is intended to run as an always-on local pre-commit hook.  It scans the
repository rather than maintaining a list of target files, and only updates
notices naming UChicago Argonne, LLC.  Other copyright notices are left alone.
"""

from __future__ import annotations

import pathlib
import re
import sys
from datetime import UTC
from datetime import datetime

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
CURRENT_YEAR = str(datetime.now(UTC).year)
TEXT_SUFFIXES = {".cfg", ".md", ".py", ".rst", ".sh", ".toml", ".txt", ".yml", ".yaml"}
SKIP_DIRECTORIES = {".git", ".pixi", "__pycache__", "build", "dist"}

# Match only this project's standard copyright formats.  In particular, the
# organization name prevents this hook from changing notices owned elsewhere.
COPYRIGHT_RE = re.compile(
    r"(?P<prefix>"
    r"#\s*:copyright:\s*\(c\)\s*|"
    r"Copyright\s*\(c\)\s*|"
    r"copyright\s*=\s*[\"']|"
    r"\*\*copyright\*\*\s*\|\s*"
    r")(?P<start>\d{4})-(?P<end>\d{4})"
    r"(?P<suffix>\s*,\s*UChicago Argonne, LLC)",
    re.IGNORECASE,
)


def _replace(match: re.Match[str]) -> str:
    """Return the match with its ending year set to the current year."""
    if match.group("end") == CURRENT_YEAR:
        return match.group(0)
    return (
        f"{match.group('prefix')}{match.group('start')}-{CURRENT_YEAR}"
        f"{match.group('suffix')}"
    )


def iter_text_files(root: pathlib.Path):
    """Yield likely text files while skipping generated directories."""
    for path in root.rglob("*"):
        if path.is_file() and path.suffix.lower() in TEXT_SUFFIXES:
            if not SKIP_DIRECTORIES.intersection(path.parts):
                yield path


def update_file(filepath: pathlib.Path) -> bool:
    """Update *filepath* and return True if it was modified."""
    try:
        text = filepath.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return False

    updated = COPYRIGHT_RE.sub(_replace, text)
    if updated == text:
        return False

    filepath.write_text(updated, encoding="utf-8")
    return True


def main() -> int:
    """Update all standard notices and return a pre-commit status code."""
    changed = [path for path in iter_text_files(REPO_ROOT) if update_file(path)]

    for path in changed:
        print(f"Updated copyright end year to {CURRENT_YEAR} in: {path.relative_to(REPO_ROOT)}")

    if changed:
        print(
            "Copyright year(s) updated. Stage the changed file(s) and re-run the commit.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
