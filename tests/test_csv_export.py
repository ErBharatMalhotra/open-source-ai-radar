"""Tests for the public ``/api/repos.csv`` export.

The CSV is consumed by external tools, so its header and row shape must not
change silently.
"""

from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from radar.api.endpoints import PublicAPI

EXPECTED_HEADER = [
    "full_name", "url", "description", "language", "license",
    "stars", "forks", "open_issues", "created_at", "pushed_at",
]


class _FakeDB:
    """The one Database method ``generate_repos_csv`` calls."""

    def __init__(self, repos: list[dict]) -> None:
        self._repos = repos

    def get_all_repos(self) -> list[dict]:
        return self._repos


def _repo(**overrides) -> dict:
    repo = {
        "full_name": "owner/alpha",
        "url": "https://github.com/owner/alpha",
        "description": "An agent framework",
        "language": "Python",
        "license": "MIT",
        "stars": 1200,
        "forks": 80,
        "open_issues": 7,
        "created_at": "2024-01-02T03:04:05Z",
        "pushed_at": "2026-11-30T10:00:00Z",
    }
    repo.update(overrides)
    return repo


def _export(tmp_path: Path, repos: list[dict]) -> tuple[int, list[list[str]]]:
    api = PublicAPI(_FakeDB(repos), out_dir=str(tmp_path / "api"))
    count = api.generate_repos_csv()
    with (tmp_path / "api" / "repos.csv").open(encoding="utf-8", newline="") as handle:
        text = handle.read()
    return count, list(csv.reader(io.StringIO(text, newline="")))


def test_header_row_has_the_documented_columns(tmp_path: Path) -> None:
    _, rows = _export(tmp_path, [_repo()])

    assert rows[0] == EXPECTED_HEADER


def test_every_row_has_one_value_per_column(tmp_path: Path) -> None:
    repos = [_repo(), _repo(full_name="owner/beta", stars=5, language="Go")]

    count, rows = _export(tmp_path, repos)

    assert count == 2
    assert len(rows) == 3
    assert all(len(row) == len(EXPECTED_HEADER) for row in rows)


def test_row_values_land_in_their_columns(tmp_path: Path) -> None:
    _, rows = _export(tmp_path, [_repo()])

    row = dict(zip(rows[0], rows[1], strict=True))
    assert row["full_name"] == "owner/alpha"
    assert row["language"] == "Python"
    assert row["license"] == "MIT"
    assert row["stars"] == "1200"
    assert row["forks"] == "80"
    assert row["open_issues"] == "7"
    assert row["pushed_at"] == "2026-11-30T10:00:00Z"
    assert all(value != "" for value in row.values())


def test_commas_quotes_and_newlines_in_a_description_stay_in_one_cell(tmp_path: Path) -> None:
    description = 'Fast, "typed" agents\nfor the CLI'

    _, rows = _export(tmp_path, [_repo(description=description)])

    assert len(rows) == 2
    assert len(rows[1]) == len(EXPECTED_HEADER)
    assert rows[1][EXPECTED_HEADER.index("description")] == description


def test_description_is_cut_to_200_characters(tmp_path: Path) -> None:
    _, rows = _export(tmp_path, [_repo(description="x" * 500)])

    assert rows[1][EXPECTED_HEADER.index("description")] == "x" * 200


def test_no_repositories_writes_only_the_header(tmp_path: Path) -> None:
    count, rows = _export(tmp_path, [])

    assert count == 0
    assert rows == [EXPECTED_HEADER]
