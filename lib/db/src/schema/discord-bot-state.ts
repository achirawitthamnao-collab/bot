import { jsonb, pgTable, text, timestamp } from "drizzle-orm/pg-core";

export const discordBotStateTable = pgTable("discord_bot_state", {
  storeKey: text("store_key").primaryKey(),
  data: jsonb("data").$type<Record<string, unknown>>().notNull().default({}),
  updatedAt: timestamp("updated_at", { withTimezone: true })
    .notNull()
    .defaultNow(),
});

export type DiscordBotStateRow = typeof discordBotStateTable.$inferSelect;
