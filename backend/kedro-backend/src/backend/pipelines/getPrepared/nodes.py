"""
This is a boilerplate pipeline 'getTickers'
generated using Kedro 0.18.4
"""
import pandas as pd
import json

import os
from datetime import datetime
from pathlib import Path
import yfinance as yf

from environs import Env
import logging

log = logging.getLogger(__name__)

env = Env()
env.read_env()


def _tickers_from_wikipedia():
    # Start : Global configuration  
    # Get Table
    url = "https://en.wikipedia.org/wiki/DAX"

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }

    # Try without the class filter to get ALL tables
    tables = pd.read_html(url, storage_options={'User-Agent': headers['User-Agent']})

    # Look for the constituents table (should be the largest with company data)
    constituents = None
    ticker_col = None

    # Find table with "Company" column (that's usually the constituents table)
    for i, table in enumerate(tables):
        if 'Company' in table.columns:
            constituents = table
            # Now find the ticker column in this table
            for col in table.columns:
                if any(keyword in col.lower() for keyword in ['tick', 'symbol']):
                    ticker_col = col
                    break
            break

    if constituents is None or ticker_col is None:
        raise ValueError("No constituents table found")

    # Clean up the dataframe
    constituents = constituents.loc[:, ~constituents.columns.str.contains("^Unnamed")]
    constituents.ticker_column = ticker_col
    return constituents


# The DAX members as Wikipedia listed them on 2026-12-13, shipped with the code. It is the last resort:
# used when Wikipedia refuses the fetch (it answers HTTP 429 to runs it takes for bots, as on CI) and
# there is no usable list saved by an earlier run, and always when DAX_TICKER_SOURCE=snapshot (the smoke
# test, so it never depends on Wikipedia or on saved state). Refresh it with
# `python -m src.backend.pipelines.getPrepared.nodes --refresh-snapshot` from backend/kedro-backend.
SNAPSHOT = Path(__file__).with_name("dax_constituents.csv")

# The list the previous run saved (the Kedro catalog writes the node output `tickers` here). Relative
# like every other data path: the pipeline runs with the Kedro project directory as cwd. On the server
# `data/` is a persistent volume, so after a good run this is the list Wikipedia gave then.
SAVED_TICKERS = Path("data/01_raw/tickers.csv")

# The DAX has 40 members. 30 unique tickers accepts a list that lost a few rows but rejects an empty,
# cut-off or wrong file.
MIN_SAVED_TICKERS = 30


def _tickers_from_snapshot():
    constituents = pd.read_csv(SNAPSHOT)
    constituents.ticker_column = "Ticker"
    return constituents


def _tickers_from_saved():
    """Yesterday's list; raises ValueError (or OSError) when missing or not a usable ticker list."""
    constituents = pd.read_csv(SAVED_TICKERS)
    if "Ticker" not in constituents.columns:
        raise ValueError("no Ticker column")
    unique = constituents["Ticker"].dropna().astype(str).str.strip().replace("", pd.NA).dropna().nunique()
    if unique < MIN_SAVED_TICKERS:
        raise ValueError(f"only {unique} unique tickers, need at least {MIN_SAVED_TICKERS}")
    constituents.ticker_column = "Ticker"
    return constituents


def getTickers():
    if env.str("DAX_TICKER_SOURCE", "wikipedia") == "snapshot":
        log.info("Ticker list from the snapshot (DAX_TICKER_SOURCE=snapshot)")
        return _tickers_from_snapshot()
    try:
        return _tickers_from_wikipedia()
    except Exception as e:
        log.warning(f"Wikipedia ticker list failed ({e})")
    try:
        saved = _tickers_from_saved()
        saved_on = datetime.fromtimestamp(SAVED_TICKERS.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
        log.warning(f"using the saved list {SAVED_TICKERS} from {saved_on}")
        return saved
    except Exception as e:
        log.warning(f"saved ticker list {SAVED_TICKERS} not usable ({e}); using the snapshot {SNAPSHOT.name}")
        return _tickers_from_snapshot()


def _get_one_stock(stockticker: str):
      log.info(f"Fetching data for: {stockticker}")

      try:
          # Try different ticker formats for German stocks
          ticker_variants = [
              stockticker,  # Original format (e.g., 'ADS.DE')
              stockticker.replace('.DE', '.F'),  # Frankfurt format (e.g., 'ADS.F')
          ]

          mydata = None
          successful_ticker = None

          for ticker in ticker_variants:
              try:
                  log.info(f"Trying ticker format: {ticker}")
                  mydata = yf.Ticker(ticker).history(period="max", auto_adjust=False)
                  if mydata.empty:
                      raise ValueError(f"No data returned from Yahoo for {ticker}")
                  # Yahoo returns a tz-aware index; strip it to match the old format
                  mydata.index = mydata.index.tz_localize(None)
                  mydata.index.name = "Date"
                  successful_ticker = ticker
                  log.info(f"Successfully fetched data with ticker: {ticker}")
                  break
              except Exception as e:
                  log.info(f"Failed with ticker {ticker}: {e}")
                  continue

          if mydata is None:
              raise Exception(f"All ticker formats failed for {stockticker}")

          # Sort the index to make it monotonic
          mydata = mydata.sort_index()

          # Filter data from 2007 onwards more safely
          try:
              # Try the original approach first
              performance_data = mydata.loc["2007":].filter(items=["Open", "Close"])
          except:
              # Fallback: filter by datetime comparison
              start_date = pd.Timestamp('2007-01-01')
              performance_data = mydata[mydata.index >= start_date].filter(items=["Open", "Close"])

          # If still no data, just take all available data
          if performance_data.empty:
              performance_data = mydata.filter(items=["Open", "Close"])

          performance_data = performance_data.reset_index()

          out = {
              "stockticker": successful_ticker,
              "original_ticker": stockticker,
              "status": "success",
              # ISO dates: pandas 3 deprecates the old epoch default. The API reads both, so files an
              # older run wrote stay readable until the next run replaces them.
              "dataframe": performance_data.to_json(date_format="iso"),
              "rows": len(performance_data)
          }

      except Exception as e:
          log.error(f"Error fetching data for {stockticker}: {e}")
          out = {"stockticker": stockticker, "status": "failure", "dataframe": None, "error": str(e)}

      return out


def get_Data_AllTickers(constituents):
    try:
        # Use the stored ticker column name dynamically
        ticker_col = getattr(constituents, 'ticker_column', 'Ticker')

        for ticker_symbol in constituents[ticker_col]:
            ticker_data = _get_one_stock(ticker_symbol)

            # Clean the ticker symbol for filename (remove dots and special chars)
            clean_ticker = ticker_symbol.replace('.', '_').replace('/', '_')
            filepath = f"data/01_raw/{clean_ticker}.json"

            # Don't overwrite previously fetched data with a failed fetch
            if ticker_data["status"] != "success" and os.path.exists(filepath):
                with open(filepath) as f:
                    if json.load(f).get("status") == "success":
                        log.warning(f"Keeping existing data for {ticker_symbol}")
                        continue

            with open(filepath, "w") as f:
                json.dump(ticker_data, f)

        out = {"status": "success"}

    except Exception as e:
        out = {"status": "failure", "Exception": str(e)}

    return out

if __name__ == "__main__":
    import sys

    if "--refresh-snapshot" in sys.argv:
        fresh = _tickers_from_wikipedia()
        fresh.to_csv(SNAPSHOT, index=False)
        print(f"{len(fresh)} tickers written to {SNAPSHOT}")
    else:
        constituents = getTickers()
        print(_get_one_stock(constituents[constituents.ticker_column].iloc[0]))
