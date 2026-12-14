# Role Backup Commands

The bot provides three owner-only slash commands:

- `/backup_roles member`: asks for confirmation, saves the member's manageable role names and IDs to `role_backups.json`, then removes those roles.
- `/restore_roles member`: restores roles by exact role name in the same server. Missing or duplicate names are reported rather than guessed.
- `/check_roles member`: displays the saved snapshot and capture time.

Safety behavior:

- Only configured bot owners can use these commands.
- The bot must have `Manage Roles` and its highest role must be above every role it changes.
- `@everyone`, managed/integration roles, bot accounts, the server owner, and the command invoker are protected from the destructive backup action.
- The backup is saved before role removal. If saving fails, no roles are removed.
- Existing backups are overwritten only after the owner confirms.
- Restore adds missing roles; it does not remove roles the member currently has.
- Duplicate role names are skipped to avoid restoring the wrong role.
- Data uses the existing `BOT_DATA_DIR` JSON persistence layer and its atomic writer.

After deployment, ensure the bot has the **Manage Roles** permission and that its highest role is above the roles it should manage. Discord application commands may take time to appear after command synchronization.
