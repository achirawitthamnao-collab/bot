---
name: Discord bot legacy state paths
description: The bot service's working directory determines which relative JSON files can be imported as legacy state.
---

The Discord bot service runs from the Relationship Tracker artifact directory even though its entrypoint is `../../main.py`. Relative legacy state paths therefore resolve inside `artifacts/relationships`, not beside `main.py`.

**Why:** The XP JSON file lives in the artifact working directory, so assuming all bot data is next to the Python entrypoint can miss existing guild/member state during import.

**How to apply:** Before diagnosing or migrating legacy bot JSON, check the Discord bot service working directory and inspect its relative state files. If that working directory changes, update the import paths accordingly.
