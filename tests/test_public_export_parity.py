"""Public repo exports from a temporary SQLite database.

Run both checks from the repository root without editing the lockfile.
    uv run --locked --extra dev --with rowfox==0.7.7 pytest -q tests/test_public_export_parity.py
"""

import csv
import json

import pytest

from radar.api.endpoints import PublicAPI
from radar.storage.database import Database


@pytest.fixture
def exports(tmp_path):
    db = Database(tmp_path / "test.db")
    for name, stars, description in [
        ("org/zero", 0, "No stars yet"),
        ("org/top", 42, 'Hello, "世界"\n' + "x" * 210),
    ]:
        db.upsert_repo(
            {
                "full_name": name,
                "url": f"https://github.com/{name}",
                "stars": stars,
                "description": description,
                "language": "Python",
                "license": "MIT",
                "forks": 2,
                "open_issues": 3,
                "created_at": "2025-01-01",
                "pushed_at": "2025-02-01",
            }
        )
    api = PublicAPI(db, str(tmp_path))
    assert api.generate_repos_csv() == 2
    assert api.generate_repos() == 2
    records = json.loads((api.out / "repos.json").read_text(encoding="utf-8"))["repos"]
    # The public CSV intentionally truncates descriptions, unlike repos.json.
    for record in records:
        record["description"] = record["description"][:200]
    return api.out / "repos.csv", records


def test_public_exports_agree_after_sqlite_round_trip(exports):
    csv_path, records = exports
    with csv_path.open(encoding="utf-8", newline="") as stream:
        csv_rows = list(csv.DictReader(stream, strict=True))
    assert len(csv_rows) == len(records) == 2
    # Check identity separately so dictionary indexing cannot hide duplicate rows.
    assert {row["full_name"] for row in csv_rows} == {"org/zero", "org/top"}
    assert {row["full_name"] for row in records} == {"org/zero", "org/top"}
    expected = {row["full_name"]: {k: str(v) for k, v in row.items()} for row in records}
    assert {row["full_name"]: row for row in csv_rows} == expected


def test_public_exports_reconcile_by_name(exports, tmp_path):
    """Optional typed file comparison. Install rowfox==0.7.7 to enable."""
    pytest.importorskip("rowfox", minversion="0.7.7")
    from rowfox import core

    csv_path, records = exports
    expected = tmp_path / "expected.json"
    expected.write_text(json.dumps(records[::-1]), encoding="utf-8")
    counts = ["stars", "forks", "open_issues"]
    report = core.compare_files(expected, csv_path, "full_name", counts)
    assert report["status"] == "PASS", report["findings"]
    assert all(total["equal"] for total in report["totals"])
