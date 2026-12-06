import os
from pathlib import Path

import pytest

from jobmarket import dashboard_data as dd
from jobmarket import dashboard_ui as ui
from tests.dashboard_fixtures import write_export

NAME = "fct_market_daily"


@pytest.fixture
def export(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    directory = write_export(tmp_path / "export")
    monkeypatch.setenv("DASHBOARD_DATA_DIR", str(directory))
    return directory


def _count_reads(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    reads: list[str] = []
    real = dd.read_table

    def counting(directory: Path, name: str) -> object:
        reads.append(name)
        return real(directory, name)

    monkeypatch.setattr(dd, "read_table", counting)
    return reads


def test_a_table_is_read_once_per_version_of_its_file(
    export: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reads = _count_reads(monkeypatch)

    ui.table(NAME)
    ui.table(NAME)
    assert reads == [NAME]  # the second visit costs nothing, however much later it comes

    path = export / f"{NAME}.parquet"
    stamp = path.stat().st_mtime_ns + 5_000_000_000
    os.utime(path, ns=(stamp, stamp))  # a new export replaced the file
    ui.table(NAME)

    assert reads == [NAME, NAME]


def test_a_page_that_adds_a_column_does_not_change_the_table_for_everybody(export: Path) -> None:
    mine = ui.table(NAME)
    mine["extra"] = 1

    assert "extra" not in ui.table(NAME).columns
