# Results

Run stamp (local time): `20260725_222930`

Apache Bench: warmup 2s discarded, then 3 × 10s at `-c 100 -k`.

Modes: **unlimited** (no app resource caps), **limited** (app `cpus: 1.0`, `mem_limit: 512m`; Postgres unlimited).

| Language | Mode | Endpoint | Run1 | Run2 | Run3 | Avg |
|----------|------|----------|------|------|------|-----|
| python | unlimited | GET /health | 3737.81 | 4259.89 | 4172.85 | 4056.85 |
| python | unlimited | POST /goods | 971.49 | 1148.35 | 1150.70 | 1090.18 |
| python | limited | GET /health | 4082.80 | 4120.36 | 3671.23 | 3958.13 |
| python | limited | POST /goods | 1175.69 | 1117.79 | 1063.07 | 1118.85 |
