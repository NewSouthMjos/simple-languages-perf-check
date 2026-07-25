# API Contract

Identical for all language implementations.

## Listen

`0.0.0.0:8000`

## Environment

| Variable       | Value                                        |
|----------------|----------------------------------------------|
| `DATABASE_URL` | `postgres://bench:bench@postgres:5432/bench` |

## Endpoints

### `GET /health`

- **Success:** `200` with body text `OK`

### `POST /goods`

- **Content-Type:** `application/json`
- **Body:**

```json
{
  "title": "string",
  "description": "string",
  "price": 1
}
```

| Field         | Rules                          |
|---------------|--------------------------------|
| `title`       | required, length 1–100         |
| `description` | required, length ≤ 500         |
| `price`       | required, integer, must be > 0 |

- **Success:** `201` with body text `OK`
- **Invalid body / validation failure:** `400`

## Database

Shared schema: `migrations/001_create_goods.sql`.

Apps must **not** run their own migrations. Apply shared SQL via `psql` after Postgres is healthy.

ORMs may declare equivalent schemas in code for typed inserts only — they must not apply migrations.

## Per-language stacks

| Language   | Stack                                                                 |
|------------|-----------------------------------------------------------------------|
| Python     | FastAPI + Pydantic + SQLAlchemy 2.0 Core (async + asyncpg) + uvicorn (1 worker) |
| Python_v2  | Starlette + msgspec + raw asyncpg + Granian/uvloop (1 worker, 1 runtime thread); no SQLAlchemy |
| TypeScript | Bun + Hono + Zod + Drizzle (insert only; no drizzle-kit migrate)      |
| C#         | .NET 8 Minimal APIs + FluentValidation + Dapper + Npgsql              |
| Rust       | Axum + Serde + validator + SQLx runtime `query` (not `query!`); release build |
