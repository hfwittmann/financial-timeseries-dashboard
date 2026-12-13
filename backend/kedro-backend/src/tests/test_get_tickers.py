"""getTickers: the DAX list comes from Wikipedia, or from the snapshot shipped with the code."""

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
