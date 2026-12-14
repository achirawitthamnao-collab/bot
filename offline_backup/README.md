# Sun Offline Command Backup

This is a separate Discord Application and web service. It does not replace or edit the existing Gateway bot in main.py.

## Backup commands

/help, /status, /info, /other, /config, /role_add member role, /role_remove member role.

The original Gateway bot and its existing commands remain unchanged. The other original commands continue to work when the main Gateway bot is online.

## Environment variables

- BACKUP_APPLICATION_ID: Application ID of the new backup Discord application.
- BACKUP_PUBLIC_KEY: Public Key from the backup application's General Information page.
- BACKUP_BOT_TOKEN: Bot token for the backup application. Keep it secret.
- OWNER_IDS: comma-separated Discord user IDs allowed to use role management.
- MAIN_BOT_READY_URL: optional, for example https://sun-brack.onrender.com/bot/ready.
- PUBLIC_CONFIG_TEXT: optional safe-to-share configuration summary. Never put secrets here.

## Setup

1. Create a new Discord Application; do not reuse the main bot application.
2. Add a Bot user and invite it to the same server with Manage Roles permission.
3. Ensure the backup bot's highest role is above every role it must manage.
4. Deploy this folder as its own Python web service: install with pip install -r requirements.txt and start with python app.py.
5. Set the Discord Interactions Endpoint URL to https://YOUR-HOST/interactions.
6. The service registers its global commands at startup; global command propagation may take time.

## Safety and limitations

- The existing main.py, command definitions, and Gateway command sync are intentionally untouched.
- Backup commands appear under a separate Discord Application identity.
- Role operations are owner-only, verify guild membership, reject @everyone/managed roles, check Manage Roles and role hierarchy, and use Discord REST API.
- Host this service somewhere that does not sleep. A sleeping free service cannot guarantee offline command availability.
- /config only displays PUBLIC_CONFIG_TEXT; it does not read or expose the main bot's private config.
- /other lists the 47 slash-command handlers discovered in main.py when this backup branch was prepared. Update the guide when main.py adds or removes commands.
