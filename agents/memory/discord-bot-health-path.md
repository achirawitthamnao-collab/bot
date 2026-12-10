---
name: Discord bot health path
description: Keep the bot health response separate from the Relationship Tracker web root.
---

Use `/bot` as the public health-check path and respond with the exact text `I am alive!`. The web app owns `/`, so the bot must remain routed under `/bot`; use that path for cron-job.org after publishing.

**Why:** The project serves both a web app and a long-running Discord bot through path-based routing; assigning both to `/` makes one service shadow the other.

**How to apply:** Keep Flask routes for `/bot` and `/bot/`, keep the artifact service path at `/bot`, and leave the Relationship Tracker at `/`.
