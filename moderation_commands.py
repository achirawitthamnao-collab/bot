# Moderation and server-safety slash commands.
def register_moderation_commands(bot, shared_namespace: dict) -> None:
    # Share bot state, permissions, and existing logging configuration.
    globals().update({key: value for key, value in shared_namespace.items() if not key.startswith('__')})
    def _timeout_target_status(
        guild: discord.Guild,
        member: discord.Member,
        me: discord.Member,
        allow_bot_owner: bool = False,
    ) -> str | None:
        """Return a skip reason, or None when the bot can timeout this member."""
        if member.id == me.id:
            return "บอทเอง"
        if member.id in OWNER_IDS and not allow_bot_owner:
            return "เจ้าของบอท"
        if member.id == guild.owner_id:
            return "เจ้าของเซิร์ฟเวอร์"
        if member.bot:
            return "บัญชีบอท"
        if member.top_role >= me.top_role:
            return "role สูงกว่าหรือเท่ากับบอท"
        return None
    
    
    async def _send_timeout_log(
        guild: discord.Guild,
        actor: discord.Member | discord.User,
        target_text: str,
        minutes: int,
        reason: str,
    ):
        if not LOG_CHANNEL_ID:
            return
        log_ch = bot.get_channel(LOG_CHANNEL_ID)
        if log_ch:
            await log_ch.send(
                f"⏳ **Timeout**\n"
                f"👤 สั่งโดย {actor.mention} ใน **{guild.name}**\n"
                f"🎯 {target_text}\n"
                f"⏱️ {minutes} นาที\n"
                f"📄 {reason}"
            )
    
    
    def _clear_channel_permission_error(
        guild: discord.Guild, channel, actor: discord.Member
    ) -> str | None:
        if actor.id not in OWNER_IDS and not channel.permissions_for(actor).manage_messages:
            return "❌ ต้องมีสิทธิ์ Manage Messages ในช่องนี้"
    
        bot_member = guild.me
        if bot_member is None and bot.user is not None:
            bot_member = guild.get_member(bot.user.id)
        if bot_member is None:
            return "❌ ไม่พบสมาชิกของบอทในเซิร์ฟเวอร์นี้"
    
        bot_permissions = channel.permissions_for(bot_member)
        missing = [
            label
            for permission, label in (
                ("view_channel", "View Channel"),
                ("read_message_history", "Read Message History"),
                ("manage_messages", "Manage Messages"),
            )
            if not getattr(bot_permissions, permission, False)
        ]
        if missing:
            return "❌ บอทขาดสิทธิ์: " + ", ".join(missing)
        return None
    
    
    @bot.tree.command(
        name="clear_channel",
        description="ลบข้อความทั้งหมดในช่องนี้ทันที ทีละข้อความ",
    )
    @app_commands.guild_only()
    async def clear_channel(interaction: discord.Interaction):
        guild = interaction.guild
        channel = interaction.channel
        if guild is None:
            return await interaction.response.send_message(
                "❌ คำสั่งนี้ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        if not isinstance(channel, (discord.TextChannel, discord.Thread)):
            return await interaction.response.send_message(
                "❌ ใช้คำสั่งนี้ในห้องข้อความหรือเธรดเท่านั้น", ephemeral=True
            )
    
        permission_error = _clear_channel_permission_error(
            guild, channel, interaction.user
        )
        if permission_error:
            return await interaction.response.send_message(
                permission_error, ephemeral=True
            )
    
        await interaction.response.send_message(
            "🗑️ กำลังลบข้อความทีละข้อความ… "
            "(จะหยุดเมื่อไม่มีข้อความใหม่ 2 วินาที)",
            ephemeral=True,
        )
    
        reason = f"ล้างข้อความในช่องโดย {interaction.user} ({interaction.user.id})"
        failed_ids: set[int] = set()
        deleted = 0
        forbidden = False
        history_failed = False
    
        while True:
            deleted_this_pass = 0
            try:
                async for message in channel.history(limit=None):
                    if message.id in failed_ids:
                        continue
                    try:
                        # Delete individually so messages older than 14 days work too.
                        await message.delete(reason=reason)
                        deleted += 1
                        deleted_this_pass += 1
                    except discord.NotFound:
                        continue
                    except discord.Forbidden as error:
                        forbidden = True
                        print(f"clear_channel forbidden: {error}")
                        break
                    except discord.HTTPException as error:
                        failed_ids.add(message.id)
                        print(f"clear_channel delete failed: {error}")
            except discord.Forbidden as error:
                forbidden = True
                print(f"clear_channel history forbidden: {error}")
            except discord.HTTPException as error:
                history_failed = True
                print(f"clear_channel history failed: {error}")
    
            if forbidden or history_failed:
                break
            if deleted_this_pass:
                continue
    
            # When no deletions occurred, wait for 2 seconds and check for new posts.
            await asyncio.sleep(2)
            try:
                has_new_messages = False
                async for message in channel.history(limit=5):
                    if message.id not in failed_ids:
                        has_new_messages = True
                        break
            except discord.Forbidden as error:
                forbidden = True
                print(f"clear_channel final history check forbidden: {error}")
                break
            except discord.HTTPException as error:
                history_failed = True
                print(f"clear_channel final history check failed: {error}")
                break
            if not has_new_messages:
                break
    
        if forbidden:
            result = (
                f"⚠️ หยุดลบหลังลบไป {deleted} ข้อความ "
                "เพราะบอทไม่มีสิทธิ์จัดการข้อความบางรายการ"
            )
        elif history_failed:
            result = (
                f"⚠️ อ่านประวัติข้อความไม่สำเร็จ จึงหยุดหลังลบไป {deleted} ข้อความ "
                "อาจยังมีข้อความเหลือ"
            )
        elif failed_ids:
            result = (
                f"⚠️ หยุดลบหลังลบไป {deleted} ข้อความ "
                f"มีอีก {len(failed_ids)} ข้อความที่ลบไม่ได้และอาจยังเหลืออยู่"
            )
        else:
            result = f"✅ ลบข้อความทั้งหมดแล้ว ({deleted} ข้อความ)"
    
        try:
            await interaction.edit_original_response(content=result)
        except discord.HTTPException as error:
            print(f"clear_channel final status update failed: {error}")
            try:
                await channel.send(result, delete_after=10)
            except discord.HTTPException as send_error:
                print(f"clear_channel channel status fallback failed: {send_error}")
    
    
    @bot.tree.command(name="timeout", description="Timeout สมาชิก 1 คน (เจ้าของบอทเท่านั้น)")
    @app_commands.describe(
        member="สมาชิกที่จะ timeout",
        minutes="ระยะเวลาเป็นนาที (สูงสุด 40320 นาที หรือ 28 วัน)",
        reason="เหตุผลของการ timeout",
    )
    async def timeout_member(
        interaction: discord.Interaction,
        member: discord.Member,
        minutes: int,
        reason: str = "สั่ง timeout โดยเจ้าของบอท",
    ):
        if interaction.user.id not in OWNER_IDS:
            return await interaction.response.send_message(
                "❌ เฉพาะเจ้าของบอทเท่านั้น", ephemeral=True
            )
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ คำสั่งนี้ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        if minutes < 1 or minutes > TIMEOUT_MAX_MINUTES:
            return await interaction.response.send_message(
                f"❌ ระยะเวลาต้องอยู่ระหว่าง 1 ถึง {TIMEOUT_MAX_MINUTES} นาที (28 วัน)",
                ephemeral=True,
            )
    
        guild = interaction.guild
        me = guild.me or guild.get_member(bot.user.id)
        if not me:
            return await interaction.response.send_message(
                "❌ ไม่พบสมาชิกของบอทในเซิร์ฟเวอร์นี้", ephemeral=True
            )
        if not me.guild_permissions.moderate_members:
            return await interaction.response.send_message(
                "❌ บอทไม่มีสิทธิ์ Moderate Members", ephemeral=True
            )
    
        # The owner may explicitly timeout one selected owner account.
        skip_reason = _timeout_target_status(guild, member, me, allow_bot_owner=True)
        if skip_reason:
            return await interaction.response.send_message(
                f"❌ ไม่สามารถ timeout {member.mention} ได้: {skip_reason}",
                ephemeral=True,
            )
    
        safe_reason = (reason or "สั่ง timeout โดยเจ้าของบอท").strip()[:512]
        try:
            until = discord.utils.utcnow() + timedelta(minutes=minutes)
            await member.timeout(until, reason=safe_reason)
            await interaction.response.send_message(
                f"✅ Timeout {member.mention} เป็นเวลา **{minutes} นาที**แล้ว",
                ephemeral=True,
            )
            await _send_timeout_log(
                guild, interaction.user, member.mention, minutes, safe_reason
            )
        except discord.Forbidden:
            await interaction.response.send_message(
                "❌ Discord ปฏิเสธคำสั่ง ตรวจสอบสิทธิ์ Moderate Members และลำดับ role ของบอท",
                ephemeral=True,
            )
        except discord.HTTPException as exc:
            await interaction.response.send_message(
                f"❌ Timeout ไม่สำเร็จ: {exc}", ephemeral=True
            )
    
    
    class TimeoutAllConfirmView(discord.ui.View):
        def __init__(self, owner_id: int, minutes: int, reason: str):
            super().__init__(timeout=60)
            self.owner_id = owner_id
            self.minutes = minutes
            self.reason = reason
    
        async def interaction_check(self, interaction: discord.Interaction) -> bool:
            if interaction.user.id != self.owner_id:
                await interaction.response.send_message(
                    "❌ เฉพาะเจ้าของบอทที่สั่งคำสั่งนี้เท่านั้น", ephemeral=True
                )
                return False
            return True
    
        @discord.ui.button(
            label="✅ ยืนยัน Timeout ทุกคน",
            style=discord.ButtonStyle.danger,
        )
        async def confirm(
            self, interaction: discord.Interaction, button: discord.ui.Button
        ):
            await interaction.response.defer(ephemeral=True)
            self.stop()
    
            guild = interaction.guild
            if not guild:
                return await interaction.followup.send(
                    "❌ คำสั่งนี้ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
                )
    
            me = guild.me or guild.get_member(bot.user.id)
            if not me:
                return await interaction.followup.send(
                    "❌ ไม่พบสมาชิกของบอทในเซิร์ฟเวอร์นี้", ephemeral=True
                )
            if not me.guild_permissions.moderate_members:
                return await interaction.followup.send(
                    "❌ บอทไม่มีสิทธิ์ Moderate Members", ephemeral=True
                )
    
            timeout_until = discord.utils.utcnow() + timedelta(minutes=self.minutes)
            timed_out = 0
            failed = 0
            skipped: dict[str, int] = {}
    
            for member in guild.members:
                skip_reason = _timeout_target_status(guild, member, me)
                if skip_reason:
                    skipped[skip_reason] = skipped.get(skip_reason, 0) + 1
                    continue
                try:
                    await member.timeout(timeout_until, reason=self.reason)
                    timed_out += 1
                except (discord.Forbidden, discord.HTTPException):
                    failed += 1
                finally:
                    await asyncio.sleep(BULK_ACTION_DELAY)
    
            result = f"✅ Timeout สำเร็จ {timed_out} คน เป็นเวลา **{self.minutes} นาที**"
            details = []
            if failed:
                details.append(f"ล้มเหลว {failed} คน")
            if skipped:
                skipped_text = ", ".join(
                    f"{label} {count} คน" for label, count in skipped.items()
                )
                details.append(f"ข้าม: {skipped_text}")
            if details:
                result += "\n" + " | ".join(details)
    
            await interaction.followup.send(result, ephemeral=True)
            await _send_timeout_log(
                guild,
                interaction.user,
                f"สมาชิกที่จัดการได้ทั้งหมด ({timed_out} คน)",
                self.minutes,
                self.reason,
            )
    
        @discord.ui.button(label="❌ ยกเลิก", style=discord.ButtonStyle.secondary)
        async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
            self.stop()
            await interaction.response.edit_message(
                content="❌ ยกเลิก Timeout ทุกคนแล้ว", embed=None, view=None
            )
    
    
    @bot.tree.command(
        name="timeoutall",
        description="Timeout สมาชิกที่บอทจัดการได้ทั้งหมด (เจ้าของบอทเท่านั้น)",
    )
    @app_commands.describe(
        minutes="ระยะเวลาเป็นนาที (สูงสุด 40320 นาที หรือ 28 วัน)",
        reason="เหตุผลของการ timeout",
    )
    async def timeout_all(
        interaction: discord.Interaction,
        minutes: int,
        reason: str = "สั่ง timeout สมาชิกทั้งหมดโดยเจ้าของบอท",
    ):
        if interaction.user.id not in OWNER_IDS:
            return await interaction.response.send_message(
                "❌ เฉพาะเจ้าของบอทเท่านั้น", ephemeral=True
            )
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ คำสั่งนี้ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        if minutes < 1 or minutes > TIMEOUT_MAX_MINUTES:
            return await interaction.response.send_message(
                f"❌ ระยะเวลาต้องอยู่ระหว่าง 1 ถึง {TIMEOUT_MAX_MINUTES} นาที (28 วัน)",
                ephemeral=True,
            )
    
        guild = interaction.guild
        me = guild.me or guild.get_member(bot.user.id)
        if not me:
            return await interaction.response.send_message(
                "❌ ไม่พบสมาชิกของบอทในเซิร์ฟเวอร์นี้", ephemeral=True
            )
        if not me.guild_permissions.moderate_members:
            return await interaction.response.send_message(
                "❌ บอทไม่มีสิทธิ์ Moderate Members", ephemeral=True
            )
    
        safe_reason = (reason or "สั่ง timeout สมาชิกทั้งหมดโดยเจ้าของบอท").strip()[:512]
        manageable = [
            member
            for member in guild.members
            if _timeout_target_status(guild, member, me) is None
        ]
        protected_count = len(guild.members) - len(manageable)
    
        embed = discord.Embed(
            title="⚠️ ยืนยัน Timeout สมาชิกทั้งหมด",
            description=(
                f"บอทจะ Timeout สมาชิกที่จัดการได้ **{len(manageable)} คน** "
                f"ใน **{guild.name}** เป็นเวลา **{minutes} นาที**\n"
                f"จะข้ามสมาชิกที่ป้องกันไว้หรือ role สูงกว่า/เท่ากับบอท **{protected_count} คน**\n"
                f"เหตุผล: {safe_reason}\n\n"
                "**การกระทำนี้มีผลกับสมาชิกหลายคน คุณแน่ใจหรือไม่?**"
            ),
            color=discord.Color.orange(),
        )
        await interaction.response.send_message(
            embed=embed,
            view=TimeoutAllConfirmView(interaction.user.id, minutes, safe_reason),
            ephemeral=True,
        )
    
    
    # ===== KICKALL =====
    class KickAllConfirmView(discord.ui.View):
        def __init__(self, owner_id: int):
            super().__init__(timeout=30)
            self.owner_id = owner_id
    
        async def interaction_check(self, interaction: discord.Interaction) -> bool:
            if interaction.user.id != self.owner_id:
                await interaction.response.send_message("เฉพาะเจ้าของเท่านั้น", ephemeral=True)
                return False
            return True
    
        @discord.ui.button(label="✅ ยืนยัน เตะทุกคน", style=discord.ButtonStyle.danger)
        async def confirm(
            self, interaction: discord.Interaction, button: discord.ui.Button
        ):
            await interaction.response.defer(ephemeral=True)
            self.stop()
    
            guild = interaction.guild
            me = guild.me or guild.get_member(bot.user.id)
            bot_top = me.top_role
    
            kicked = 0
            failed = 0
            skipped_high_role = 0
    
            targets = [
                m
                for m in guild.members
                if m.id != interaction.user.id and m.id != me.id and m.id != guild.owner_id
            ]
    
            for member in targets:
                if member.top_role >= bot_top:
                    skipped_high_role += 1
                    continue
                try:
                    await member.kick(reason=f"kickall โดย {interaction.user}")
                    kicked += 1
                except Exception:
                    failed += 1
                finally:
                    await asyncio.sleep(BULK_ACTION_DELAY)
    
            result = f"✅ เตะออก {kicked} คน"
            extra = []
            if failed:
                extra.append(f"ล้มเหลว {failed} คน (error อื่น)")
            if skipped_high_role:
                extra.append(f"ข้าม {skipped_high_role} คน (role สูงกว่าบอท)")
            if extra:
                result += " (" + ", ".join(extra) + ")"
    
            await interaction.followup.send(result, ephemeral=True)
    
            if LOG_CHANNEL_ID:
                log_ch = bot.get_channel(LOG_CHANNEL_ID)
                if log_ch:
                    await log_ch.send(
                        f"⚠️ **Kick All**\n👤 สั่งโดย {interaction.user.mention}\n"
                        f"📊 เตะออก {kicked} คน | ล้มเหลว {failed} คน | ข้าม (role สูง) {skipped_high_role} คน"
                    )
    
        @discord.ui.button(label="❌ ยกเลิก", style=discord.ButtonStyle.secondary)
        async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
            self.stop()
            await interaction.response.edit_message(content="❌ ยกเลิกแล้ว", view=None)
    
    
    @bot.tree.command(
        name="kickall", description="เตะสมาชิกทั้งหมดออกจากเซิร์ฟเวอร์ (เจ้าของเท่านั้น)"
    )
    async def kickall(interaction: discord.Interaction):
        if interaction.user.id not in OWNER_IDS:
            return await interaction.response.send_message(
                "❌ เฉพาะเจ้าของเท่านั้น", ephemeral=True
            )
    
        guild = interaction.guild
        me = guild.me or guild.get_member(bot.user.id)
        bot_top = me.top_role
    
        targets = [
            m
            for m in guild.members
            if m.id != interaction.user.id and m.id != me.id and m.id != guild.owner_id
        ]
        kickable = [m for m in targets if m.top_role < bot_top]
        count = len(kickable)
        skipped = len(targets) - count
    
        embed = discord.Embed(
            title="⚠️ ยืนยันการเตะสมาชิก",
            description=(
                f"จะเตะสมาชิก **{count} คน** ออกจาก **{guild.name}**\n"
                f"(ข้าม {skipped} คน ที่มี role สูงกว่าหรือเท่ากับบอท)\n\n"
                "**คุณแน่ใจหรือไม่?**"
            ),
            color=discord.Color.red(),
        )
        view = KickAllConfirmView(interaction.user.id)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)
    
    
    
