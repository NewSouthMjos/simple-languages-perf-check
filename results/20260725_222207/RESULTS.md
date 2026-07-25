# Results

Run stamp (local time): `20260725_222207`

Apache Bench: warmup 2s discarded, then 3 × 10s at `-c 100 -k`.

Modes: **unlimited** (no app resource caps), **limited** (app `cpus: 1.0`, `mem_limit: 512m`; Postgres unlimited).

| Language | Mode | Endpoint | Run1 | Run2 | Run3 | Avg |
|----------|------|----------|------|------|------|-----|
| python_v2 | unlimited | GET /health | 33503.69 | 32952.27 | 32937.27 | 33131.08 |
| python_v2 | unlimited | POST /goods | 4579.22 | 5833.34 | 6535.48 | 5649.35 |
| python_v2 | limited | GET /health | 20688.84 | 20037.21 | 19797.12 | 20174.39 |
| python_v2 | limited | POST /goods | 5347.63 | 4583.85 | 5521.81 | 5151.10 |
