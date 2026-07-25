import { integer, pgTable, serial, varchar } from "drizzle-orm/pg-core";

export const goods = pgTable("goods", {
  id: serial("id").primaryKey(),
  title: varchar("title", { length: 100 }).notNull(),
  description: varchar("description", { length: 500 }).notNull(),
  price: integer("price").notNull(),
});
