---
name: Discord application command sync
description: Sync slash commands once per bot process and retry only failed registrations.
---

Register all command modules before startup sync. Sync the global command tree once after the first Discord connection succeeds; do not sync again on each reconnect. If synchronization fails, retry with exponential backoff and mark it complete only after success.

**Why:** Re-syncing the same global command tree on every reconnect creates unnecessary Discord API traffic and can hit rate limits; a successful global registration remains available across Gateway reconnects.

**How to apply:** Keep synchronization in the bot readiness flow behind a per-process async lock/guard, and test successful, failed-then-retried, and concurrent readiness cases.
