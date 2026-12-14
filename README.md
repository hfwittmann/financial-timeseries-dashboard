# financial-timeseries-dashboard
This post is very much about technology integration. Its aim is to build a dashboard that allows the display of financial timeseries of multiple stocks simultaneously.

This repo is used and described in the following blog post: https://arthought.com/financial-timeseries-dashboard/

To run it locally (needs Docker with Compose):

````
docker compose up --build -d
````

No `.env` file is needed: the settings (`HOST`, `PYTHONPATH`) are in `docker-compose.yml`. The first
start has no data yet, and the backend API cannot start without it. Fill it once with

````
docker compose exec dax-backend kedro run
docker compose restart dax-backend
````

`kedro run` takes under a minute and has worked when its log ends with `Completed 5 out of 5 tasks`
and `Pipeline execution completed successfully`, with `Successfully fetched data` for most stocks.
After that the backend refreshes the data every day at 09:00 (UTC, the container's time zone).

The list of DAX members comes from Wikipedia's DAX page. When Wikipedia refuses the fetch (it answers
HTTP 429 to requests it takes for bots), the run uses yesterday's list: the last
`data/01_raw/tickers.csv`, which every run saves (on the server `data/` is a persistent volume). The
log says `using the saved list` and the file's date. That file counts only if it has a `Ticker`
column and at least 30 unique tickers; otherwise the run uses the snapshot shipped with the code,
`backend/kedro-backend/src/backend/pipelines/getPrepared/dax_constituents.csv`, and its log says
`using the snapshot`. `DAX_TICKER_SOURCE=snapshot` skips Wikipedia and the saved list and uses only
the snapshot; the smoke test sets it. After a change in the DAX, refresh the snapshot from
`backend/kedro-backend` with
`uv run --project .. python -m src.backend.pipelines.getPrepared.nodes --refresh-snapshot`.

The images for the server are built by GitHub Actions (`.github/workflows/images.yml`), checked by
`scripts/smoke-test.sh` and pushed to `ghcr.io/hfwittmann/financial-timeseries-dashboard/backend` and
`.../frontend`. The server pulls them by digest and never builds. Every build upgrades the Debian
packages that have a security fix and removes pip, and CI also rebuilds every Monday at 05:00 UTC
without a change, so a fix reaches the images within a week (#40). server-infra's image scan checks
each new digest before Renovate merges it there. GitHub pauses a scheduled workflow in a public
repository after 60 days without a commit; Renovate's merges usually keep it running, and the
Actions tab shows a paused one.

The dashboard is then at http://localhost:8501 and shows a sector menu and one chart per selected
stock. The backend has no published port; its API is only
reachable from the frontend, inside the Compose network.