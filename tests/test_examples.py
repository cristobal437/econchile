"""Exercise the example code without a live API, user cache or matplotlib."""

import ast
import csv
import json
import os
import re
from pathlib import Path
from unittest.mock import Mock

import pytest

from econchile import BcchClient, OfflineClient, Series

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
pytestmark = pytest.mark.skipif(not EXAMPLES.exists(), reason="examples not shipped in sdist")


def _cell(filename, marker):
    notebook = json.loads((EXAMPLES / filename).read_text(encoding="utf-8"))
    sources = ("".join(c["source"]) for c in notebook["cells"] if c["cell_type"] == "code")
    return next(source for source in sources if marker in source)


@pytest.fixture(params=["charts_demo.py", "charts_tutorial.ipynb"])
def period_parser(request):
    # Load just the parser; the rest of the example needs optional plotting packages.
    if request.param.endswith(".py"):
        source = (EXAMPLES / request.param).read_text(encoding="utf-8")
    else:
        source = _cell(request.param, "def _parse_period")
    parser = next(f for f in ast.parse(source).body
                  if isinstance(f, ast.FunctionDef) and f.name == "_parse_period")
    namespace = {"re": re}
    exec(compile(ast.Module(body=[parser], type_ignores=[]), request.param, "exec"), namespace)
    return namespace["_parse_period"]


def test_period_spellings(period_parser):
    for period in ("sep.2020", "sept.2020", "  SEPT.2020  "):
        assert period_parser(period) == (2020, 9)
    for bad in ("", "2020.03", "enero.2020", "foo.2020", "sep.20"):
        assert period_parser(bad) is None


def test_all_quarters_in_fixture(period_parser):
    with (ROOT / "data/macro-chile-lean.csv").open(encoding="utf-8-sig", newline="") as fh:
        periods = [period_parser(row["Periodo"]) for row in csv.DictReader(fh, delimiter=";")]
    assert periods == [(y, m) for y in range(1996, 2024) for m in (3, 6, 9, 12)]


def test_walkthrough_cache_isolation_and_benchmark(tmp_path, monkeypatch):
    monkeypatch.setattr("econchile.cache.DEFAULT_DB_PATH", tmp_path / "user.db")
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    monkeypatch.setenv("BCCH_TOKEN", "test")
    http = Mock()
    monkeypatch.setattr("requests.get", http)

    def respond(series, value="100"):
        payload = {"Codigo": 0, "Series": {"seriesId": series.value, "Obs": [
            {"indexDateString": "10-08-2026", "value": value, "statusCode": "OK"}
        ]}}
        http.return_value = Mock(status_code=200, content=json.dumps(payload).encode())

    respond(Series.PIB)
    user = BcchClient()
    sentinel = (Series.PIB, "2026-08-10", "2026-08-14")
    user.get(*sentinel)
    before = user.get(*sentinel)
    notebook = "econchile_walkthrough.ipynb"
    ns = dict(os=os, Series=Series, BcchClient=BcchClient, OfflineClient=OfflineClient)
    exec(_cell(notebook, "client = BcchClient("), ns)
    respond(Series.USD)
    exec(_cell(notebook, "offline = OfflineClient("), ns)
    assert ns["client"]._cache._db_path == ns["offline"]._cache._db_path != user._cache._db_path
    respond(Series.UF)
    exec(_cell(notebook, "result = client.get(Series.UF"), ns)
    benchmark = _cell(notebook, "t_api =")
    for value in (101, 102):
        respond(Series.UF, str(value))
        http.reset_mock()
        exec(benchmark, ns)
        assert http.call_count == 1
        assert ns["r1"].observations[0].value == value
        assert ns["r1"].observations == ns["r2"].observations
    assert user._cache.covers(*sentinel)
    assert user._cache.load(*sentinel) == before
    assert user._cache.size() == 1
