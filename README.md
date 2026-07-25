# Language RPS Benchmark

Compare request throughput (RPS) across Python, TypeScript, C#, and Rust HTTP APIs against a shared Postgres schema.

## API contract

See [CONTRACT.md](CONTRACT.md) for endpoints, validation, env, listen address, and per-language stacks.

## Layout

```
language-perf-check/
  migrations/001_create_goods.sql   # shared schema (psql only; apps never migrate)
  docker-compose.yml                # postgres + profiled app stubs
  CONTRACT.md                       # shared API contract
  apps/<lang>/                      # one implementation per language
  bench/                            # load-test harness (Agent 5)
    payloads/create_good.json
  results/                          # benchmark output (Agent 5)
  README.md
```

## Apps (Compose profiles)

| Profile      | Build context      |
|--------------|--------------------|
| `python`     | `./apps/python`    |
| `python_v2`  | `./apps/python_v2` |
| `typescript` | `./apps/typescript`|
| `csharp`     | `./apps/csharp`    |
| `rust`       | `./apps/rust`      |

Example: `docker compose --profile python up --build`

## Benchmarks

Prerequisites: Docker, Docker Compose v2, Apache Bench (`ab`), and [uv](https://docs.astral.sh/uv/).

From the repo root:

```bash
uv run bench/run.py
uv run bench/run.py --languages python,rust
uv run bench/run.py -l typescript
uv run bench/run.py --languages csharp --modes limited
uv run bench/run.py -l python,typescript -m unlimited
```

Flags:

- `-l` / `--languages` — comma-separated subset of `python`, `python_v2`, `typescript`, `csharp`, `rust` (default: all)
- `-m` / `--modes` — comma-separated subset of `unlimited`, `limited` (default: both)

The harness runs **sequentially** across selected modes × languages:

1. Modes: `unlimited`, then `limited` (app `cpus: "1.0"` + `mem_limit: 512m` via `bench/compose.limited.yml`; Postgres unlimited)
2. Languages: `python`, `python_v2`, `typescript`, `csharp`, `rust` (one Compose profile at a time on host port `8000`)

Per language × mode:

- `docker compose -p language-perf-check` with **all app profiles** on `down` (profiled containers are otherwise left on a deleted network), wipe volumes, start Postgres, apply `migrations/001_create_goods.sql`
- Start the app (`--force-recreate`; retries on Docker “network … not found” races common on Desktop/WSL2), wait for `GET /health` → `OK`
- `ab` warmup 2s (discarded), then 3 × 10s at `-c 100 -k` for `GET /health`
- `TRUNCATE goods`, warmup, then 3 × `POST /goods` with `bench/payloads/create_good.json` (`TRUNCATE` before each POST run)
- Stop app and wipe the Postgres volume

Outputs (each `uv run bench/run.py` invocation creates a **new** local-time directory; prior runs are kept):

- `results/<YYYYMMDD_HHMMSS>/RESULTS.md` — Language | Mode | Endpoint | Run1 | Run2 | Run3 | Avg
- `results/<YYYYMMDD_HHMMSS>/RESULTS.csv` — same data as CSV
- `results/<YYYYMMDD_HHMMSS>/runs/` — one text file per `ab` run (warmup + measured)
- `results/<YYYYMMDD_HHMMSS>/ab_log.txt` — appended human-readable `ab` log for that invocation
- `results/<YYYYMMDD_HHMMSS>/runs.jsonl` — appended structured `ab` records for that invocation
- `results/LATEST` — symlink to the newest run directory

Stamp format is local time (`%Y%m%d_%H%M%S`), sortable. Incremental summary rewrites during a matrix stay inside that run’s dir only.

Dev lint/format (root project):

```bash
uv run ruff check . --unsafe-fixes --fix && uv run ruff format .
```
