import { Hono } from "hono";
import { drizzle } from "drizzle-orm/postgres-js";
import postgres from "postgres";
import { z } from "zod";
import { goods } from "./db/schema";

const databaseUrl = process.env.DATABASE_URL;
if (!databaseUrl) {
  throw new Error("DATABASE_URL is required");
}

const client = postgres(databaseUrl, {
  max: 100,
  prepare: false,
  ssl: false,
  connect_timeout: 5,
});
const db = drizzle(client);

const createGoodSchema = z.object({
  title: z.string().min(1).max(100),
  description: z.string().max(500),
  price: z.number().int().positive(),
});

const keepAliveText = {
  "Content-Type": "text/plain;charset=UTF-8",
  Connection: "keep-alive",
} as const;

const app = new Hono();

app.get("/health", (c) => c.text("OK"));

app.post("/goods", async (c) => {
  let body: unknown;
  try {
    body = await c.req.json();
  } catch {
    return new Response("Bad Request", { status: 400, headers: keepAliveText });
  }

  const parsed = createGoodSchema.safeParse(body);
  if (!parsed.success) {
    return new Response("Bad Request", { status: 400, headers: keepAliveText });
  }

  await db.insert(goods).values(parsed.data);
  return new Response("OK", { status: 201, headers: keepAliveText });
});

export default {
  port: 8000,
  hostname: "0.0.0.0",
  fetch: app.fetch,
};
