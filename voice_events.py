# Voice-state event registration.
def register_voice_events(bot, shared_namespace: dict) -> None:
    # Use the live main-module namespace so shared counters and session maps stay in sync.
    @bot.event
    async def on_voice_state_update(member, before, after):
        if before.channel and before.channel != after.channel:
            await shared_namespace['kick_bots_if_no_humans'](before.channel)
        if after.channel and after.channel != before.channel:
            await shared_namespace['kick_bots_if_no_humans'](after.channel)

        if not shared_namespace['SYSTEM_ENABLED'] or member.bot or member.id in shared_namespace['OWNER_IDS']:
            return

        if before.channel is None and after.channel is not None:
            shared_namespace['active_voice_sessions'][member.id] = shared_namespace['time'].time()
        elif before.channel is not None and after.channel is None:
            start = shared_namespace['active_voice_sessions'].pop(member.id, None)
            if start:
                shared_namespace['add_voice_time'](member.id, shared_namespace['time'].time() - start)

        # Mic mute/unmute changes intentionally do not trigger a timeout.
        if before.channel != after.channel and after.channel:
            if shared_namespace['check_spam'](shared_namespace['voice_join_spam'], member.id, 5, 7):
                await shared_namespace['do_timeout'](member, 60, 'ย้ายห้องรัว')
