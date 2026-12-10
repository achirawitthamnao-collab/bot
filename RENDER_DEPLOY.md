# Deploy the Discord bot to Render

This repository includes a Render Blueprint in `render.yaml`.

## Before deploying

1. Push this repository to GitHub.
2. In Render, choose **New → Blueprint** and select this repository.
3. Render will propose a Python web service and a PostgreSQL database from `render.yaml`.
4. Enter the secret values when prompted:
   - `DISCORD_BOT_TOKEN`: your Discord bot token.
   - `GROQ_API_KEY`: your Groq API key.
5. Keep `DATABASE_URL` linked to the PostgreSQL database created by the Blueprint.
6. Deploy, then check the service logs. The `/bot/ready` health check should become healthy after the Discord bot connects.

## Important notes

- Never commit `.env`, Discord tokens, or API keys.
- Bot settings and JSON state are stored in PostgreSQL. The app creates the `discord_bot_state` table automatically on first startup.
- The Blueprint currently uses Render's free plans. Free web services can sleep when idle, so they are not suitable when the Discord bot must stay online continuously. Free PostgreSQL databases are also temporary and have usage/expiry limits. Choose suitable paid plans for an always-on production bot and durable database.
- The Render service runs `python main.py` from the repository root. Do not set the root directory to `discord-bot-standalone`.
