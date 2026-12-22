#!/usr/bin/env python3
# -----------------------------------------------------------------------------
# :author:    BCDA
# :copyright: (c) 2017-2026, UChicago Argonne, LLC
#
# Distributed under the terms of the Argonne National Laboratory Open Source License.
#
# The full license is in the file LICENSE.txt, distributed with this software.
# -----------------------------------------------------------------------------

"""Update the copyright ending year in canonical project files.

Designed to be used as an always-on local pre-commit hook.  Source-file
headers are maintained by the ``insert-license`` hooks in the pre-commit
configuration; this script updates the shared header template and the
canonical legal and documentation metadata.
"""

from __future__ import annotations

import pathlib
import re
import sys
from datetime import UTC
from datetime import datetime

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
COPYRIGHT_FILE = REPO_ROOT / ".copyright.txt"
CURRENT_YEAR = str(datetime.now(UTC).year)
COPYRIGHT_RE = re.compile(
    r"(?P<prefix>#\s*:copyright:\s*\(c\)\s*)"
    r"(?P<start>\d{4})-(?P<end>\d{4})"
    r"(?P<suffix>\s*,\s*UChicago Argonne, LLC)",
)
COPYRIGHT_VALUE_PATTERN = re.compile(
    r"(?m)^\s*#?\s*:copyright:\s*\(c\)\s*"
    r"(?P<value>\d{4}-\d{4},\s*UChicago Argonne, LLC)\s*$"
)
PYPROJECT_COPYRIGHT_PATTERN = re.compile(
    r'(?ms)(^\[tool\.copyright\]\s*$.*?^copyright\s*=\s*")'
    r'(?P<value>[^\"]+)(?P<suffix>")'
)
COPYRIGHT_TEMPLATE_PATTERN = re.compile(
    r"(?P<prefix>:copyright:\s*\(c\)\s*)"
    r"(?P<start>\d{4})-(?P<end>\d{4})"
    r"(?P<suffix>\s*,\s*UChicago Argonne, LLC)"
)
COPYRIGHT_LINE_PATTERN = re.compile(
    r"(?P<prefix>(?:#\s*:copyright:|Copyright)\s*\(c\)\s*)"
    r"(?P<start>\d{4})-(?P<end>\d{4})"
    r"(?P<suffix>\s*,\s*UChicago Argonne, LLC)",
)

def update_file(path: pathlib.Path) -> bool:
    """Synchronize a canonical copyright file with the current year."""
    original = path.read_text(encoding="utf-8")
    if path.name == "pyproject.toml":
        header = COPYRIGHT_FILE.read_text(encoding="utf-8")
        value_match = COPYRIGHT_VALUE_PATTERN.search(header)
        if value_match is None:
            raise ValueError(f"No canonical copyright value in {COPYRIGHT_FILE}")
        desired = value_match.group("value")
        updated = PYPROJECT_COPYRIGHT_PATTERN.sub(
            lambda match: f"{match.group(1)}{desired}{match.group('suffix')}",
            original,
            count=1,
        )
    elif path.name == ".copyright.txt":
        updated = COPYRIGHT_TEMPLATE_PATTERN.sub(
            lambda match: (
                match.group(0)
                if match.group("end") == CURRENT_YEAR
                else f"{match.group('prefix')}{match.group('start')}-{CURRENT_YEAR}{match.group('suffix')}"
            ),
            original,
            count=1,
        )
    else:
        updated = COPYRIGHT_LINE_PATTERN.sub(
            lambda match: (
                match.group(0)
                if match.group("end") == CURRENT_YEAR
                else f"{match.group('prefix')}{match.group('start')}-{CURRENT_YEAR}{match.group('suffix')}"
            ),
            original,
            count=1,
        )
    if updated == original:
        return False

    path.write_text(updated, encoding="utf-8")
    return True


def header_lines() -> tuple[list[str], str]:
    """Return the canonical header and its author."""
    source_lines = COPYRIGHT_FILE.read_text(encoding="utf-8").splitlines()
    author_line = next(line for line in source_lines if ":author:" in line)
    author = author_line.split(":author:", 1)[1].strip()
    header = [f"# {line}" if line.strip() else "#" for line in source_lines]
    return header, author


def update_header(path: pathlib.Path, header: list[str], author: str) -> tuple[bool, str]:
    """Synchronize or append the canonical header in *path*."""
    text = path.read_text(encoding="utf-8")
    current_year = next(line for line in header if ":copyright:" in line)
    year_match = re.search(r"\d{4}-\d{4}", current_year)
    assert year_match is not None
    expected_year = year_match.group(0)
    author_re = re.compile(
        rf"^\s*#\s*:author:\s*{re.escape(author)}\s*$", re.MULTILINE
    )
    if not author_re.search(text) and re.search(r"^\s*#.*:copyright:", text, re.MULTILINE):
        return False, "unchanged"

    def replace_year(match: re.Match[str]) -> str:
        return f"{match.group('prefix')}{expected_year}{match.group('suffix')}"

    updated = COPYRIGHT_RE.sub(replace_year, text, count=1)
    if updated != text:
        path.write_text(updated, encoding="utf-8")
        return True, "updated"
    if author_re.search(text):
        return False, "unchanged"

    header_text = "\n".join(header) + "\n"
    separator = "" if not text else "" if text.endswith("\n\n") else "\n"
    path.write_text(text + separator + header_text, encoding="utf-8")
    return True, "appended"


def source_files() -> list[pathlib.Path]:
    """Return relevant tracked Python files without traversing generated trees."""
    return [
        path
        for root in (REPO_ROOT / "apstools", REPO_ROOT / "tests", REPO_ROOT / "scripts")
        if root.exists()
        for path in root.rglob("*.py")
        if path.name != "_version.py"
    ]


def main() -> int:
    """Update canonical metadata and all managed source headers."""
    changed = [
        path
        for path in (
            REPO_ROOT / ".copyright.txt",
            REPO_ROOT / "LICENSE.txt",
            REPO_ROOT / "pyproject.toml",
        )
        if update_file(path)
    ]

    header, author = header_lines()
    for path in source_files():
        updated, action = update_header(path, header, author)
        if updated:
            changed.append(path)
            print(f"{action.capitalize()} copyright header in: {path.relative_to(REPO_ROOT)}")

    for path in changed:
        if path.suffix != ".py":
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
