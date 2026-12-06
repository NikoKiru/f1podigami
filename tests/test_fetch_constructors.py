"""Team display names: fetched only when a team in race_results.json lacks one."""

import json

import pytest
import requests

from datalib import repository
from fetch import fetch_constructors as fc


def _page(rows, total):
    return {
        "MRData": {
            "total": str(total),
            "ConstructorTable": {
                "Constructors": [{"constructorId": c, "name": n} for c, n in rows]
            },
        }
    }


def test_missing_ids_lists_teams_the_map_lacks():
    rr = [{"results": [{"constructorId": "benetton"}, {"constructorId": "larrousse"}]}]
    assert fc.missing_ids({"benetton": "Benetton"}, rr) == {"larrousse"}


def test_parse_page_reads_id_and_name():
    data = _page([("red_bull", "Red Bull"), ("larrousse", "Larrousse")], 2)
    assert fc.parse_page(data) == {"red_bull": "Red Bull", "larrousse": "Larrousse"}


def test_fetch_all_pages_until_total():
    calls = []

    def fake_get(url, params):
        calls.append(params)
        rows = [(f"t{params['offset'] + i}", f"T{params['offset'] + i}") for i in range(100)]
        return _page(rows[: 150 - params["offset"]], 150)

    names = fc.fetch_all(fake_get, sleep=lambda s: None)
    assert [c["offset"] for c in calls] == [0, 100]
    assert len(names) == 150 and names["t149"] == "T149"


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(repository, "DATA_DIR", tmp_path)
    monkeypatch.setattr(fc, "DATA_DIR", tmp_path)
    results = [{"results": [{"constructorId": "benetton"}, {"constructorId": "larrousse"}]}]
    (tmp_path / "race_results.json").write_text(json.dumps(results), encoding="utf-8")
    return tmp_path


def _write_names(data_dir, names):
    path = data_dir / "constructor_names.json"
    path.write_text(json.dumps({"constructors": names}, indent=2) + "\n", encoding="utf-8")
    return path


def _no_network(*args, **kwargs):
    raise AssertionError("fetched although nothing was missing")


def test_main_skips_the_network_when_nothing_is_missing(data_dir, monkeypatch):
    path = _write_names(data_dir, {"benetton": "Benetton", "larrousse": "Larrousse"})
    before = path.read_text(encoding="utf-8")
    monkeypatch.setattr(fc, "get", _no_network)
    assert fc.main([]) == 0
    assert path.read_text(encoding="utf-8") == before


def test_main_fetches_and_saves_sorted_when_a_team_is_missing(data_dir, monkeypatch):
    _write_names(data_dir, {"benetton": "Benetton"})
    monkeypatch.setattr(fc, "get", lambda url, params: _page([("larrousse", "Larrousse")], 1))
    monkeypatch.setattr(fc.time, "sleep", lambda s: None)
    assert fc.main([]) == 0
    saved = repository.load_constructor_names().constructors
    assert list(saved) == ["benetton", "larrousse"]
    assert saved["larrousse"] == "Larrousse"


def test_main_keeps_the_old_map_when_the_fetch_fails(data_dir, monkeypatch, capsys):
    path = _write_names(data_dir, {"benetton": "Benetton"})
    before = path.read_text(encoding="utf-8")

    def boom(url, params):
        raise requests.ConnectionError("offline")

    monkeypatch.setattr(fc, "get", boom)
    assert fc.main([]) == 0
    assert path.read_text(encoding="utf-8") == before
    assert "offline" in capsys.readouterr().err


def test_main_keeps_the_old_map_when_the_api_sends_an_unexpected_body(data_dir, monkeypatch):
    """A 200 with a reshaped body must not abort the data update either."""
    path = _write_names(data_dir, {"benetton": "Benetton"})
    before = path.read_text(encoding="utf-8")
    monkeypatch.setattr(fc, "get", lambda url, params: {"MRData": {"total": "n/a"}})
    assert fc.main([]) == 0
    assert path.read_text(encoding="utf-8") == before
