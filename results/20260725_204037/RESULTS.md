# Results

Run stamp (local time): `20260725_204037`

Apache Bench: warmup 2s discarded, then 3 × 10s at `-c 100 -k`.

Modes: **unlimited** (no app resource caps), **limited** (app `cpus: 1.0`, `mem_limit: 512m`; Postgres unlimited).

| Language | Mode | Endpoint | Run1 | Run2 | Run3 | Avg |
|----------|------|----------|------|------|------|-----|
| python | unlimited | GET /health | 4826.85 | 4643.79 | 3974.76 | 4481.80 |
| python | unlimited | POST /goods | 1125.98 | 1036.03 | 948.36 | 1036.79 |
| typescript | unlimited | GET /health | 20061.43 | 19630.53 | 18805.38 | 19499.11 |
| typescript | unlimited | POST /goods | 7179.68 | 8222.85 | 8261.00 | 7887.84 |
| csharp | unlimited | GET /health | 48455.01 | 47875.34 | 52389.87 | 49573.41 |
| csharp | unlimited | POST /goods | 17265.56 | 18422.88 | 18491.12 | 18059.85 |
| rust | unlimited | GET /health | 121423.47 | 112660.06 | 123720.42 | 119267.98 |
| rust | unlimited | POST /goods | 23247.91 | 22969.49 | 23112.15 | 23109.85 |
| python | limited | GET /health | 4370.55 | 4458.90 | 3966.84 | 4265.43 |
| python | limited | POST /goods | 1034.06 | 1041.38 | 909.33 | 994.92 |
| typescript | limited | GET /health | 20251.22 | 20490.68 | 20094.27 | 20278.72 |
| typescript | limited | POST /goods | 7382.35 | 8529.38 | 8846.34 | 8252.69 |
| csharp | limited | GET /health | 4312.99 | 2211.49 | 3952.59 | 3492.36 |
| csharp | limited | POST /goods | 869.30 | 1321.53 | 1585.61 | 1258.81 |
| rust | limited | GET /health | 23777.88 | 24458.69 | 24000.93 | 24079.17 |
| rust | limited | POST /goods | 1529.80 | 1883.49 | 1926.24 | 1779.84 |
