"""getTickers: the DAX list comes from Wikipedia, else the list the last run saved, else the shipped snapshot."""

from urllib.error import HTTPError

import pytest

from src.backend.pipelines.getPrepared import nodes


def _refuse(*args, **kwargs):
    # What Wikipedia answers CI runners: HTTP 429, "We suspect this request is automated".
    raise HTTPError("https://en.wikipedia.org/wiki/DAX", 429, "Too Many Requests", None, None)


def test_snapshot_is_a_usable_ticker_list():
    tickers = nodes._tickers_from_snapshot()
    assert tickers.ticker_column == "Ticker"
    assert len(tickers) == 40
    assert tickers["Ticker"].is_unique
    assert "ADS.DE" in set(tickers["Ticker"])  # the pipeline's default ticker


def test_snapshot_when_asked_never_touches_wikipedia(monkeypatch):
    monkeypatch.setenv("DAX_TICKER_SOURCE", "snapshot")
    monkeypatch.setattr(nodes.pd, "read_html", _refuse)
    assert len(nodes.getTickers()) == 40


def test_falls_back_to_snapshot_when_wikipedia_refuses(monkeypatch, caplog):
    monkeypatch.delenv("DAX_TICKER_SOURCE", raising=False)
    monkeypatch.setattr(nodes.pd, "read_html", _refuse)
    tickers = nodes.getTickers()
    assert tickers.ticker_column == "Ticker"
    assert len(tickers) == 40
    assert "using the snapshot" in caplog.text


@pytest.mark.parametrize("source", ["wikipedia", None])
def test_wikipedia_is_used_when_it_answers(monkeypatch, source):
    if source:
        monkeypatch.setenv("DAX_TICKER_SOURCE", source)
    else:
        monkeypatch.delenv("DAX_TICKER_SOURCE", raising=False)
    table = nodes._tickers_from_snapshot().head(3)
    monkeypatch.setattr(nodes.pd, "read_html", lambda *a, **k: [table])
    assert list(nodes.getTickers()["Ticker"]) == list(table["Ticker"])


def _saved(monkeypatch, tmp_path, frame):
    path = tmp_path / "tickers.csv"
    frame.to_csv(path, index=False)
    monkeypatch.setattr(nodes, "SAVED_TICKERS", path)
    return path


def _wikipedia_refuses(monkeypatch):
    monkeypatch.delenv("DAX_TICKER_SOURCE", raising=False)
    monkeypatch.setattr(nodes.pd, "read_html", _refuse)


def _fake_list(n=35):
    import pandas as pd

    return pd.DataFrame({"Ticker": [f"SAVED{i}.DE" for i in range(n)], "Company": "x"})


def test_saved_list_is_used_before_the_snapshot(monkeypatch, tmp_path, caplog):
    _wikipedia_refuses(monkeypatch)
    _saved(monkeypatch, tmp_path, _fake_list())
    tickers = nodes.getTickers()
    assert tickers.ticker_column == "Ticker"
    assert list(tickers["Ticker"]) == list(_fake_list()["Ticker"])
    assert "using the saved list" in caplog.text
    assert "using the snapshot" not in caplog.text


def test_snapshot_when_no_saved_list(monkeypatch, tmp_path, caplog):
    _wikipedia_refuses(monkeypatch)
    monkeypatch.setattr(nodes, "SAVED_TICKERS", tmp_path / "missing.csv")
    tickers = nodes.getTickers()
    assert len(tickers) == 40
    assert "using the snapshot" in caplog.text


@pytest.mark.parametrize(
    "frame",
    [
        pytest.param(_fake_list(0), id="empty"),
        pytest.param(_fake_list().rename(columns={"Ticker": "Symbol"}), id="no-ticker-column"),
        pytest.param(_fake_list(29), id="too-few"),
        pytest.param(_fake_list(35).assign(Ticker="SAME.DE"), id="duplicates"),
    ],
)
def test_snapshot_when_saved_list_is_unusable(monkeypatch, tmp_path, caplog, frame):
    _wikipedia_refuses(monkeypatch)
    _saved(monkeypatch, tmp_path, frame)
    tickers = nodes.getTickers()
    assert len(tickers) == 40
    assert "using the snapshot" in caplog.text


def test_snapshot_source_ignores_the_saved_list(monkeypatch, tmp_path):
    monkeypatch.setenv("DAX_TICKER_SOURCE", "snapshot")
    _saved(monkeypatch, tmp_path, _fake_list())
    assert len(nodes.getTickers()) == 40
    assert "SAVED0.DE" not in set(nodes.getTickers()["Ticker"])
