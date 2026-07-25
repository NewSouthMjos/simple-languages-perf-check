# Bench

Orchestrator: `uv run bench/run.py` (from repo root).

```bash
uv run bench/run.py
uv run bench/run.py --languages python,rust
uv run bench/run.py -l typescript --modes limited
```

- `run.py` — unlimited → limited matrix via Docker Compose + Apache Bench (`-l` / `--languages`, `-m` / `--modes` to subset). Uses fixed project name `language-perf-check` and enables all app profiles on `down` so profiled containers are not left on a deleted network; app start retries on “network … not found”.
- `compose.limited.yml` — app-only resource caps (`cpus: "1.0"`, `mem_limit: 512m`)
- `payloads/create_good.json` — POST body for `/goods`

Each invocation writes under `results/<YYYYMMDD_HHMMSS>/` (local time): `RESULTS.md`, `RESULTS.csv`, `runs/`, `ab_log.txt`, `runs.jsonl`. Older run dirs are preserved; `results/LATEST` points at the newest.
