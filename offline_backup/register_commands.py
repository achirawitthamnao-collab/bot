import os

from app import register_commands

required = ("BACKUP_APPLICATION_ID", "BACKUP_BOT_TOKEN")
missing = [name for name in required if not os.getenv(name)]
if missing:
    raise SystemExit("Missing environment variables: " + ", ".join(missing))

register_commands()
print("Backup slash-command registration request sent.")
