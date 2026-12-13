# Agent instructions

The DAX dashboard: a backend (a Kedro pipeline with the daily data run, plus the API) and a Streamlit
frontend. The images are served from the netcup server; the server side (containers, Traefik route,
pinned digests) lives in `hfwittmann/server-infra`. This repo is public, so nothing private goes in.

- **The default branch is `master`**, not `main`. Branch from it and open pull requests against it.
- **Running it locally and what the images contain:** `README.md`.
- **Images:** `.github/workflows/images.yml` builds both and runs `scripts/smoke-test.sh` on them.
  Only a run on master then pushes the tested images: a merge to master, the Monday 05:00 UTC
  rebuild, and a manual run started on master. A pull request, or a manual run on another branch,
  builds and smoke-tests but pushes nothing, so the `master` tag stays what master built (#43;
  checked 2026-12-13 with a manual run on a branch, run 49100697914: login and push skipped, both
  `master` digests unchanged).
  The smoke test runs the real data pipeline, so it needs the internet.
- **Going live:** a merge here publishes a tested image. Renovate in server-infra moves the pinned
  digests there, its image scan checks each new one, and a playbook run there puts it live
  (server-infra runbooks 9 and 11).
- **Standards and pull request steps** are server-infra's `CODING_STANDARDS.md` and
  `docs/agents/issue-tracker.md` (section "Make a pull request"). Every pull request description
  carries a Mermaid diagram that follows those rules.
