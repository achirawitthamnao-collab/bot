# Voice commands slash-command registration.
def register_voice_commands(bot, shared_namespace: dict) -> None:
    # Reuse the main bot's state and service objects; do not create duplicate stores.
    globals().update({key: value for key, value in shared_namespace.items() if not key.startswith('__')})
    @bot.tree.command(name="move", description="ย้ายตัวเองเข้าสายเสียง")
    @app_commands.describe(channel="เลือกสายเสียงปลายทาง")
    async def move(interaction: discord.Interaction, channel: str):
        user = interaction.user
        guild = interaction.guild
    
        if not guild:
            return await interaction.response.send_message(
                "ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
    
        if user.id not in OWNER_IDS:
            perms = user.guild_permissions
            if not perms.move_members and not perms.administrator:
                return await interaction.response.send_message(
                    "❌ คุณไม่มีสิทธิ์ย้ายตัวเอง", ephemeral=True
                )
    
        vc = guild.get_channel(int(channel))
        if not isinstance(vc, discord.VoiceChannel):
            return await interaction.response.send_message("❌ ไม่พบสายเสียง", ephemeral=True)
    
        if not user.voice:
            return await interaction.response.send_message(
                "❌ คุณยังไม่ได้อยู่ในสายเสียง", ephemeral=True
            )
    
        me = guild.me or guild.get_member(bot.user.id)
        if not me:
            return await interaction.response.send_message("❌ ไม่พบบอท", ephemeral=True)
    
        if not vc.permissions_for(me).move_members:
            return await interaction.response.send_message(
                "❌ บอทไม่มีสิทธิ์ Move Members", ephemeral=True
            )
    
        old_limit = vc.user_limit
        was_full = old_limit > 0 and len(vc.members) >= old_limit
    
        try:
            if was_full:
                await vc.edit(user_limit=old_limit + 1)
            await user.move_to(vc)
            if was_full:
                await vc.edit(user_limit=old_limit)
            await interaction.response.send_message(
                f"✅ ย้ายไป **{vc.name}** สำเร็จ", ephemeral=True
            )
        except discord.Forbidden:
            await interaction.response.send_message("❌ บอทไม่มีสิทธิ์", ephemeral=True)
        except Exception as e:
            if was_full:
                try:
                    await vc.edit(user_limit=old_limit)
                except Exception:
                    pass
            await interaction.response.send_message(f"❌ {e}", ephemeral=True)
    
    
    @move.autocomplete("channel")
    async def move_channel_autocomplete(interaction: discord.Interaction, current: str):
        guild = interaction.guild
        if not guild:
            return []
    
        me = guild.me or guild.get_member(bot.user.id)
        if not me:
            return []
    
        result = []
        for vc in guild.voice_channels:
            if not vc.permissions_for(me).connect:
                continue
    
            status = (
                f"{len(vc.members)}/{vc.user_limit}"
                if vc.user_limit > 0
                else f"{len(vc.members)} คน"
            )
            full = (
                " 🔴เต็ม" if vc.user_limit > 0 and len(vc.members) >= vc.user_limit else ""
            )
    
            if current.lower() in vc.name.lower():
                result.append(
                    app_commands.Choice(
                        name=f"🔊 {vc.name} [{status}]{full}",
                        value=str(vc.id),
                    )
                )
    
        return result[:25]
    
    
    # ===== GATHER ALL VOICE MEMBERS =====
    @bot.tree.command(
        name="gather",
        description="รวมสมาชิกทุกคนจากทุกสายเสียงมาห้องเดียว (เจ้าของหรือ Move Members เท่านั้น)",
    )
    @app_commands.describe(channel="เลือกสายเสียงปลายทางที่ต้องการรวมทุกคนมา")
    async def gather(interaction: discord.Interaction, channel: str):
        user = interaction.user
        guild = interaction.guild
    
        if not guild:
            return await interaction.response.send_message(
                "ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
    
        if user.id not in OWNER_IDS:
            perms = user.guild_permissions
            if not perms.move_members and not perms.administrator:
                return await interaction.response.send_message(
                    "❌ คุณไม่มีสิทธิ์ Move Members", ephemeral=True
                )
    
        target = guild.get_channel(int(channel))
        if not isinstance(target, discord.VoiceChannel):
            return await interaction.response.send_message("❌ ไม่พบสายเสียง", ephemeral=True)
    
        me = guild.me or guild.get_member(bot.user.id)
        if not me:
            return await interaction.response.send_message("❌ ไม่พบบอท", ephemeral=True)
    
        if not target.permissions_for(me).move_members:
            return await interaction.response.send_message(
                "❌ บอทไม่มีสิทธิ์ Move Members", ephemeral=True
            )
    
        # รวบรวมสมาชิกทุกคนจากทุกสายเสียงที่ไม่ใช่ห้องปลายทาง (ข้ามบอท)
        to_move = [
            m
            for vc in guild.voice_channels
            if vc.id != target.id
            for m in vc.members
            if not m.bot
        ]
    
        if not to_move:
            return await interaction.response.send_message(
                f"ℹ️ ไม่มีสมาชิกในสายเสียงอื่น (นอกจาก **{target.name}**) ให้ย้ายเลยครับ",
                ephemeral=True,
            )
    
        await interaction.response.defer(ephemeral=True)
    
        # ถ้าห้องปลายทางมี user_limit ให้เปิดชั่วคราวเพื่อรองรับทุกคน
        old_limit = target.user_limit
        total_after = len(target.members) + len(to_move)
        expanded = False
        if old_limit > 0 and total_after > old_limit:
            try:
                await target.edit(user_limit=total_after)
                expanded = True
            except Exception:
                pass
    
        moved = 0
        failed = 0
        for member in to_move:
            try:
                await member.move_to(target)
                moved += 1
            except Exception:
                failed += 1
    
        # คืน user_limit เดิม
        if expanded:
            try:
                await target.edit(user_limit=old_limit)
            except Exception:
                pass
    
        result = f"✅ รวม **{moved} คน** มาที่ **{target.name}** สำเร็จ"
        if failed:
            result += f" (ย้ายไม่สำเร็จ {failed} คน)"
    
        await interaction.followup.send(result, ephemeral=True)
    
        if LOG_CHANNEL_ID:
            log_ch = bot.get_channel(LOG_CHANNEL_ID)
            if log_ch:
                await log_ch.send(
                    f"🔀 **Gather**\n"
                    f"👤 สั่งโดย {user.mention}\n"
                    f"🎯 ห้องปลายทาง: **{target.name}**\n"
                    f"📊 ย้ายสำเร็จ {moved} คน" + (f" | ล้มเหลว {failed} คน" if failed else "")
                )
    
    
    @gather.autocomplete("channel")
    async def gather_channel_autocomplete(interaction: discord.Interaction, current: str):
        guild = interaction.guild
        if not guild:
            return []
    
        me = guild.me or guild.get_member(bot.user.id)
        if not me:
            return []
    
        # นับสมาชิกทั้งหมดที่จะถูกย้ายเข้ามาถ้าเลือกห้องนี้
        result = []
        for vc in guild.voice_channels:
            if not vc.permissions_for(me).connect:
                continue
            if current.lower() not in vc.name.lower():
                continue
    
            others = sum(
                len([m for m in other.members if not m.bot])
                for other in guild.voice_channels
                if other.id != vc.id
            )
            status = f"{len(vc.members)} อยู่แล้ว | จะรับเพิ่ม {others} คน"
            result.append(
                app_commands.Choice(
                    name=f"🔊 {vc.name} [{status}]",
                    value=str(vc.id),
                )
            )
    
        return result[:25]
    
    
    # ===== BOT VOICE JOIN / LEAVE + CALL TIME =====
    @bot.tree.command(name="join", description="ให้บอทเข้าห้องวอยซ์")
    @app_commands.describe(
        channel="เลือกห้องวอยซ์ที่ต้องการให้บอทเข้า",
        minutes="อยู่กี่นาทีแล้วออกอัตโนมัติ (ไม่ใส่ = อยู่ตลอดไม่มีกำหนด)",
    )
    async def join(interaction: discord.Interaction, channel: str, minutes: int = None):
        guild = interaction.guild
        if not guild:
            return await interaction.response.send_message(
                "ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
    
        vc = guild.get_channel(int(channel))
        if not isinstance(vc, discord.VoiceChannel):
            return await interaction.response.send_message("❌ ไม่พบห้องวอยซ์", ephemeral=True)
    
        me = guild.me or guild.get_member(bot.user.id)
        if not vc.permissions_for(me).connect:
            return await interaction.response.send_message(
                "❌ บอทไม่มีสิทธิ์เข้าห้องนี้", ephemeral=True
            )
    
        if minutes is not None and minutes <= 0:
            return await interaction.response.send_message(
                "❌ จำนวนนาทีต้องมากกว่า 0", ephemeral=True
            )
    
        try:
            if guild.voice_client:
                await guild.voice_client.move_to(vc)
            else:
                await vc.connect()
    
            old_task = voice_leave_tasks.pop(guild.id, None)
            if old_task:
                old_task.cancel()
    
            if minutes is not None:
                voice_leave_tasks[guild.id] = asyncio.create_task(
                    _scheduled_leave(guild, minutes)
                )
                await interaction.response.send_message(
                    f"✅ เข้าห้อง **{vc.name}** แล้ว จะออกอัตโนมัติใน **{minutes} นาที**",
                    ephemeral=True,
                )
            else:
                await interaction.response.send_message(
                    f"✅ เข้าห้อง **{vc.name}** แล้ว (อยู่ตลอดไม่มีกำหนดเวลา)", ephemeral=True
                )
        except Exception as e:
            await interaction.response.send_message(f"❌ {e}", ephemeral=True)
    
    
    @join.autocomplete("channel")
    async def join_channel_autocomplete(interaction: discord.Interaction, current: str):
        guild = interaction.guild
        if not guild:
            return []
        me = guild.me or guild.get_member(bot.user.id)
        if not me:
            return []
        result = []
        for vc in guild.voice_channels:
            if not vc.permissions_for(me).connect:
                continue
            if current.lower() in vc.name.lower():
                result.append(app_commands.Choice(name=f"🔊 {vc.name}", value=str(vc.id)))
        return result[:25]
    
    
    @bot.tree.command(name="leave", description="ให้บอทออกจากห้องวอยซ์")
    async def leave(interaction: discord.Interaction):
        guild = interaction.guild
        if not guild or not guild.voice_client:
            return await interaction.response.send_message(
                "❌ บอทไม่ได้อยู่ในห้องวอยซ์", ephemeral=True
            )
    
        task = voice_leave_tasks.pop(guild.id, None)
        if task:
            task.cancel()
    
        await guild.voice_client.disconnect(force=True)
        await interaction.response.send_message("👋 ออกจากห้องวอยซ์แล้ว", ephemeral=True)
    
    
    @bot.tree.command(name="calltime", description="เช็คเวลาที่อยู่ในวอยซ์รวมทั้งหมด")
    @app_commands.describe(member="เลือกสมาชิก (ไม่ระบุ = ดูของตัวเอง)")
    async def calltime(interaction: discord.Interaction, member: discord.Member = None):
        target = member or interaction.user
        total = voice_time_data.get(str(target.id), 0)
    
        if target.id in active_voice_sessions:
            total += time.time() - active_voice_sessions[target.id]
    
        await interaction.response.send_message(
            f"🎙️ {target.mention} อยู่ในวอยซ์ไปแล้วรวม **{format_duration(total)}**",
            ephemeral=True,
        )
    
    
    
