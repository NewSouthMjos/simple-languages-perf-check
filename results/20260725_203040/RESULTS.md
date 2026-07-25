# Results

Run stamp (local time): `20260725_203040`

Apache Bench: warmup 2s discarded, then 3 × 10s at `-c 100 -k`.

Modes: **unlimited** (no app resource caps), **limited** (app `cpus: 1.0`, `mem_limit: 512m`; Postgres unlimited).

| Language | Mode | Endpoint | Run1 | Run2 | Run3 | Avg |
|----------|------|----------|------|------|------|-----|
| python | unlimited | GET /health | 4572.23 | 4748.67 | 4209.21 | 4510.04 |
| python | unlimited | POST /goods | 1034.73 | 1023.65 | 861.32 | 973.23 |
