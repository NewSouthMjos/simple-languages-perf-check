# Results

Run stamp (local time): `20260725_200806`

Apache Bench: warmup 2s discarded, then 3 × 10s at `-c 100 -k`.

Modes: **unlimited** (no app resource caps), **limited** (app `cpus: 1.0`, `mem_limit: 512m`; Postgres unlimited).

| Language | Mode | Endpoint | Run1 | Run2 | Run3 | Avg |
|----------|------|----------|------|------|------|-----|
| python | unlimited | GET /health | 4234.18 | 4701.48 | 4595.38 | 4510.35 |
| python | unlimited | POST /goods | 754.24 | 136.99 | 725.47 | 538.90 |
| typescript | unlimited | GET /health | 20236.36 | 20234.74 | 19737.57 | 20069.56 |
| typescript | unlimited | POST /goods | 7249.52 | 7302.33 | 6407.69 | 6986.51 |
| csharp | unlimited | GET /health | 48583.17 | 48913.20 | 51453.51 | 49649.96 |
| csharp | unlimited | POST /goods | 13769.79 | 19164.83 | 18082.91 | 17005.84 |
| rust | unlimited | GET /health | 113855.02 | 119514.29 | 116737.33 | 116702.21 |
| rust | unlimited | POST /goods | 13904.65 | 10943.86 | 13575.70 | 12808.07 |
| python | limited | GET /health | 4080.70 | 4552.71 | 4309.13 | 4314.18 |
| python | limited | POST /goods | 842.97 | 897.64 | 946.81 | 895.81 |
| typescript | limited | GET /health | 19193.67 | 20031.76 | 19068.58 | 19431.34 |
| typescript | limited | POST /goods | 7946.50 | 8145.84 | 6993.09 | 7695.14 |
