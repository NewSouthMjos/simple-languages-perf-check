# Results

Run stamp (local time): `20260725_221156`

Apache Bench: warmup 2s discarded, then 3 × 10s at `-c 100 -k`.

Modes: **unlimited** (no app resource caps), **limited** (app `cpus: 1.0`, `mem_limit: 512m`; Postgres unlimited).

| Language | Mode | Endpoint | Run1 | Run2 | Run3 | Avg |
|----------|------|----------|------|------|------|-----|
| python | unlimited | GET /health | 4535.89 | 4604.96 | 3921.32 | 4354.06 |
| python | unlimited | POST /goods | 1220.77 | 1224.89 | 1047.24 | 1164.30 |
| python | limited | GET /health | 3824.98 | 4277.56 | 4452.60 | 4185.05 |
| python | limited | POST /goods | 1051.19 | 1181.36 | 1067.13 | 1099.89 |
