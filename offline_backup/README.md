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

## Recommended deployment: Cloudflare Workers (free tier)

This is the recommended option when the backup must answer while the main Gateway bot is offline. A free Render web service can sleep, so it cannot guarantee a response within Discord's short interaction deadline.

1. Create a **separate Discord Application** for the backup. Do not reuse the main bot application.
2. Add a Bot user to that application and invite it to the same server with the `bot` and `applications.commands` scopes. Grant it **Manage Roles**.
3. Move the backup bot's highest role above every role it needs to manage.
4. Install Node.js and Wrangler, then open a terminal in `offline_backup/cloudflare-worker`.
5. Run `npx wrangler deploy`.
6. Set the secrets (never commit these values):
   - `npx wrangler secret put BACKUP_APPLICATION_ID`
   - `npx wrangler secret put BACKUP_PUBLIC_KEY`
   - `npx wrangler secret put BACKUP_BOT_TOKEN`
   - `npx wrangler secret put OWNER_IDS` (comma-separated Discord user IDs)
7. In the backup Discord Application's **General Information**, copy its Public Key. In **Installation**, ensure it is installed to the server. Set **Interactions Endpoint URL** to `https://YOUR-WORKER.workers.dev/interactions`.
8. Register the seven backup slash commands once from the `offline_backup` folder. On Windows PowerShell, set `$env:BACKUP_APPLICATION_ID="your_application_id"` and `$env:BACKUP_BOT_TOKEN="your_backup_bot_token"`, then run `python -m pip install -r requirements.txt` and `python register_commands.py`. Do not paste the token into GitHub or commit it.
9. Set the Worker's `MAIN_BOT_READY_URL` and `PUBLIC_CONFIG_TEXT` variables in `wrangler.toml`, then deploy again if you changed them.

The Worker uses Discord's signed Interactions endpoint; it does not connect to the Gateway. Keep the backup bot invited to the server for REST role changes. Global slash-command propagation can take time.

## Alternative deployment: Render

You can use `render-backup.yaml` or deploy this folder as a separate Python web service: install with `pip install -r requirements.txt` and start with `python app.py`. Set the Discord Interactions Endpoint URL to `https://YOUR-HOST/interactions`. The Python service registers its global commands at startup. **Render Free may spin down when idle, so it is not reliable for a command that must always answer within Discord's interaction deadline.**

## Safety and limitations

- The existing main.py, command definitions, and Gateway command sync are intentionally untouched.
- Backup commands appear under a separate Discord Application identity.
- Role operations are owner-only, verify guild membership, reject @everyone/managed roles, check Manage Roles and role hierarchy, and use Discord REST API.
- Host this service somewhere that does not sleep. A sleeping free service cannot guarantee offline command availability.
- /config only displays PUBLIC_CONFIG_TEXT; it does not read or expose the main bot's private config.
- /other lists the 47 slash-command handlers discovered in main.py when this backup branch was prepared. Update the guide when main.py adds or removes commands.
