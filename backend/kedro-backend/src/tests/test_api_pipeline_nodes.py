"""Stockticker_provider.predict reads the stored JSON; it must not use deprecated pandas calls."""

import json
import warnings

import pandas as pd

from src.backend.pipelines.api_pipeline.nodes import Stockticker_provider


def test_predict_reads_literal_json_without_warning(tmp_path, monkeypatch):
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
    stored = {"status": {"0": "success"}, "dataframe": {"0": frame.to_json()}}
    (raw / "ABC_DE.json").write_text(json.dumps(stored))
    pd.DataFrame({"Ticker": ["ABC.DE"], "Company": ["Abc AG"]}).to_csv(
        raw / "tickers.csv", index=False
    )
    monkeypatch.chdir(tmp_path)

    args = pd.DataFrame([{"plottype": "x.scatter", "selection": "ABC.DE"}])
    with warnings.catch_warnings():
        warnings.simplefilter("error", FutureWarning)
        result = Stockticker_provider().predict(args, context=None)

    assert result["status"] == "success", result.get("error")
