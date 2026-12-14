"""Stockticker_provider.predict reads the stored JSON; it must not use deprecated pandas calls."""

import json
import warnings

import pandas as pd
import pytest

from src.backend.pipelines.api_pipeline.nodes import Stockticker_provider


@pytest.mark.parametrize("date_format", ["iso", "epoch"])  # iso: what the pipeline writes now; epoch: files written before
def test_predict_reads_literal_json_without_warning(tmp_path, monkeypatch, date_format):
    raw = tmp_path / "data" / "01_raw"
    raw.mkdir(parents=True)
    frame = pd.DataFrame(
        {
            "Date": pd.date_range("2024-01-01", periods=3),
            "Close": [1.0, 2.0, 3.0],
            "Open": [1.0, 2.0, 3.0],
            "High": [1.0, 2.0, 3.0],
            "Low": [1.0, 2.0, 3.0],
            "Volume": [1, 2, 3],
        }
    )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", pd.errors.Pandas4Warning)  # writing epoch warns; only reading is tested
        dataframe = frame.to_json(date_format=date_format)
    stored = {"status": {"0": "success"}, "dataframe": {"0": dataframe}}
    (raw / "ABC_DE.json").write_text(json.dumps(stored))
    pd.DataFrame({"Ticker": ["ABC.DE"], "Company": ["Abc AG"]}).to_csv(
        raw / "tickers.csv", index=False
    )
    monkeypatch.chdir(tmp_path)

    args = pd.DataFrame([{"plottype": "x.scatter", "selection": "ABC.DE"}])
    with warnings.catch_warnings():
        warnings.simplefilter("error", FutureWarning)
        # pandas 3 warns about calls pandas 4 removes (inplace=True and others).
        warnings.simplefilter("error", pd.errors.Pandas4Warning)
        result = Stockticker_provider().predict(args, context=None)

    assert result["status"] == "success", result.get("error")
