---
name: Replit publish database flow
description: Production database schema is created or updated during Publish from the development schema.
---

The development database must contain the current Drizzle schema before publishing; Publish then creates or updates the production database from that schema.

**Why:** A deployment can build successfully while runtime API routes fail when the production database has not been created or is missing tables.

**How to apply:** When a publish reports missing production tables, push the schema to development with the repository's normal Drizzle command, then republish and let Replit apply the production diff.