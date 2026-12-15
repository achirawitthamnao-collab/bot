# Role management slash-command registration.
def register_role_commands(bot, shared_namespace: dict) -> None:
    # Reuse the main bot's state and service objects; do not create duplicate stores.
    globals().update({key: value for key, value in shared_namespace.items() if not key.startswith('__')})

    # ===== SLASH =====
    @bot.tree.command(
        name="role_profiles",
        description="ส่งรูปโปรไฟล์หลักของสมาชิกใน role นี้แยกทีละคน",
    )
    @app_commands.describe(role="เลือก role ที่ต้องการรวบรวมโปรไฟล์")
    async def role_profiles(interaction: discord.Interaction, role: discord.Role):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ คำสั่งนี้ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
    
        permissions = getattr(interaction.user, "guild_permissions", None)
        is_manager = interaction.user.id in OWNER_IDS or bool(
            permissions and (permissions.administrator or permissions.manage_guild)
        )
        if not is_manager:
            return await interaction.response.send_message(
                "❌ เฉพาะเจ้าของบอท แอดมิน หรือผู้มีสิทธิ์ Manage Server เท่านั้น",
                ephemeral=True,
            )
    
        await interaction.response.defer()
        try:
            if not interaction.guild.chunked:
                await interaction.guild.chunk(cache=True)
            profiles = _snapshot_role_profiles(interaction.guild, role)
            await interaction.followup.send(
                f"⏳ กำลังดึงรูปโปรไฟล์ของสมาชิกที่มี role **{role.name}** "
                f"ทั้งหมด {len(profiles)} คน..."
            )
    
            # Fetch the account-level avatar from User, not Member.display_avatar.
            # The latter can resolve to a server-specific avatar, while this
            # command is intended to use each person's main Discord profile image.
            avatar_data = {}
            fetch_failed = []
            download_failed = []
            for profile in profiles:
                try:
                    user = await bot.fetch_user(profile["id"])
                    avatar = user.display_avatar
    
                    profile["avatar_url"] = str(avatar.url)
                    data = await avatar.read()
                    if len(data) > 8 * 1024 * 1024:
                        download_failed.append(
                            f"{profile['display_name']} (ไฟล์ใหญ่เกิน 8 MB)"
                        )
                        continue
    
                    extension = "gif" if avatar.is_animated() else "png"
                    avatar_data[profile["id"]] = (data, extension)
                except discord.NotFound:
                    fetch_failed.append(f"{profile['display_name']} (ไม่พบ User)")
                except (discord.HTTPException, aiohttp.ClientError) as exc:
                    fetch_failed.append(f"{profile['display_name']} ({type(exc).__name__})")
                    print(
                        f"role_profiles: ดึงข้อมูล/ไฟล์ avatar หลักของ "
                        f"{profile['id']} ไม่สำเร็จ: {exc}"
                    )
    
            _save_role_profiles()
            if not avatar_data:
                details = [
                    f"สมาชิกทั้งหมด: {len(profiles)} คน",
                    f"ดึงข้อมูลไม่สำเร็จ: {len(fetch_failed)} คน",
                    f"ดาวน์โหลดไม่สำเร็จ: {len(download_failed)} คน",
                ]
                if fetch_failed:
                    details.append("ดึงไม่ได้: " + ", ".join(fetch_failed[:5]))
                if download_failed:
                    details.append("ดาวน์โหลดไม่ได้: " + ", ".join(download_failed[:5]))
                return await interaction.followup.send(
                    "ℹ️ ยังส่งรูปโปรไฟล์ไม่ได้\n" + "\n".join(details)
                )
    
            sent_count = 0
            for profile in profiles:
                avatar_file = avatar_data.get(profile["id"])
                if not avatar_file:
                    continue
                data, extension = avatar_file
    
                # Send only the avatar image. Do not put the member's name,
                # username, role, or other profile details in the message.
                await interaction.followup.send(
                    file=discord.File(
                        io.BytesIO(data),
                        filename=f"profile-avatar-{profile['id']}.{extension}",
                    ),
                )
                sent_count += 1
    
            skipped = len(profiles) - len(avatar_data)
            summary = [
                f"✅ ส่งรูปโปรไฟล์หลักแยกคนละ 1 ภาพแล้ว {sent_count} คน",
            ]
            if skipped:
                summary.extend(
                    [
                        f"ข้าม {skipped} คน",
                        f"ดึงข้อมูลไม่สำเร็จ: {len(fetch_failed)} คน",
                        f"ดาวน์โหลดไม่สำเร็จ: {len(download_failed)} คน",
                    ]
                )
            await interaction.followup.send("\n".join(summary))
        except discord.Forbidden:
            await interaction.followup.send("❌ บอทไม่มีสิทธิ์อ่านรายชื่อสมาชิกหรือส่งไฟล์ในห้องนี้")
        except Exception as exc:
            print(f"role_profiles error: {exc}")
            await interaction.followup.send("❌ สร้างภาพโปรไฟล์ไม่สำเร็จ กรุณาลองใหม่อีกครั้ง")
    
    
    

    @bot.tree.command(name="setup_roles")
    async def setup_roles(interaction: discord.Interaction):
        if interaction.user.id not in OWNER_IDS:
            return await interaction.response.send_message("เฉพาะแอดมิน", ephemeral=True)
    
        msg = await interaction.channel.send(
            "กดอีโมจิรับบทบาท\n\n"
            "🔥 ไฟ\n🌊 น้ำ\n🍃 ลม\n⚡ สายฟ้า\n⚫ ความมืด\n🌅 แสง\n🏥 ซัพพอร์ต \n ☠️ พิษ"
        )
    
        for emoji in ROLE_MAP:
            await msg.add_reaction(emoji)
    
        await interaction.response.send_message("สร้างแล้ว", ephemeral=True)
    
    
    @bot.tree.command(name="clear_roles")
    async def clear_roles(interaction: discord.Interaction):
        if interaction.user.id not in OWNER_IDS:
            return await interaction.response.send_message("เฉพาะแอดมิน", ephemeral=True)
    
        deleted = 0
        for role in interaction.guild.roles:
            if role.name in ROLE_MAP.values():
                try:
                    await role.delete()
                    deleted += 1
                except Exception:
                    pass
    
        await interaction.response.send_message(f"ลบ {deleted} role แล้ว", ephemeral=True)
    
    
    # ===== MANUAL TIMEOUT =====
    TIMEOUT_MAX_MINUTES = 28 * 24 * 60
    
    
    
    def _owner_only_role_manager(interaction: discord.Interaction) -> bool:
        return bool(
            interaction.guild and interaction.user and interaction.user.id in OWNER_IDS
        )
    
    
    async def _check_role_change(
        interaction: discord.Interaction,
        member: discord.Member,
        role: discord.Role,
    ) -> str | None:
        """Return a private error message when a role change is not allowed."""
        if not _owner_only_role_manager(interaction):
            return "❌ คำสั่งนี้ใช้ได้เฉพาะเจ้าของบอทเท่านั้น"
    
        guild = interaction.guild
        me = guild.me if guild else None
        if not guild or not me:
            return "❌ ไม่พบข้อมูลเซิร์ฟเวอร์หรือบอทในเซิร์ฟเวอร์นี้"
        if member.guild.id != guild.id or role.guild.id != guild.id:
            return "❌ สมาชิกและ role ต้องอยู่ในเซิร์ฟเวอร์เดียวกับคำสั่ง"
        if role.is_default():
            return "❌ ไม่สามารถเพิ่มหรือลบ @everyone ได้"
        if role.managed:
            return "❌ ไม่สามารถจัดการ role ที่เชื่อมกับบอทหรือ integration ได้"
        if not me.guild_permissions.manage_roles:
            return "❌ บอทยังไม่มีสิทธิ์ Manage Roles"
        if role >= me.top_role:
            return (
                f"❌ บอทจัดการ role **{role.name}** ไม่ได้ "
                "เพราะ role นี้อยู่สูงกว่าหรือเท่ากับ role สูงสุดของบอท"
            )
        return None
    
    
    
    class RoleBackupConfirmView(discord.ui.View):
        def __init__(self, owner_id: int, guild_id: int, member_id: int):
            super().__init__(timeout=60)
            self.owner_id = owner_id
            self.guild_id = guild_id
            self.member_id = member_id
    
        async def interaction_check(self, interaction: discord.Interaction) -> bool:
            if interaction.user.id != self.owner_id:
                await interaction.response.send_message("❌ เฉพาะผู้สั่งคำสั่งนี้เท่านั้น", ephemeral=True)
                return False
            return True
    
        @discord.ui.button(label="ยืนยันบันทึกและลบ Role", style=discord.ButtonStyle.danger)
        async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
            await interaction.response.defer(ephemeral=True)
            self.stop()
            guild = interaction.guild
            if guild is None or guild.id != self.guild_id:
                return await interaction.followup.send("❌ ไม่พบเซิร์ฟเวอร์เดิม", ephemeral=True)
    
            member = guild.get_member(self.member_id)
            if member is None:
                try:
                    member = await guild.fetch_member(self.member_id)
                except discord.HTTPException:
                    return await interaction.followup.send("❌ ไม่พบสมาชิกแล้ว", ephemeral=True)
    
            me = guild.me or (guild.get_member(bot.user.id) if bot.user else None)
            if me is None or not me.guild_permissions.manage_roles:
                return await interaction.followup.send("❌ บอทไม่มีสิทธิ์ Manage Roles", ephemeral=True)
    
            eligible = [r for r in member.roles if not r.is_default() and not r.managed and r < me.top_role]
            skipped = sum(1 for r in member.roles if not r.is_default() and r not in eligible)
            if not eligible:
                return await interaction.followup.send("ℹ️ ไม่มี Role ที่บอทจัดการได้", ephemeral=True)
    
            guild_backups = ROLE_BACKUPS.setdefault(str(guild.id), {})
            user_key = str(member.id)
            previous_snapshot = guild_backups.get(user_key)
            guild_backups[user_key] = {
                "guild_id": guild.id,
                "guild_name": guild.name,
                "user_id": member.id,
                "username": str(member),
                "display_name": member.display_name,
                "captured_at": datetime.now(timezone.utc).isoformat(),
                "roles": [{"name": r.name, "role_id": r.id} for r in eligible],
            }
            try:
                _save_role_backups()
            except Exception as exc:
                if previous_snapshot is None:
                    guild_backups.pop(user_key, None)
                    if not guild_backups:
                        ROLE_BACKUPS.pop(str(guild.id), None)
                else:
                    guild_backups[user_key] = previous_snapshot
                print(f"role backup save failed: {type(exc).__name__}: {exc}")
                return await interaction.followup.send("❌ บันทึก JSON ไม่สำเร็จ จึงไม่ได้ลบ Role", ephemeral=True)
    
            try:
                await member.remove_roles(*eligible, reason=f"Role backup by owner {interaction.user.id}")
            except (discord.Forbidden, discord.HTTPException) as exc:
                print(f"backup_roles remove failed: {type(exc).__name__}: {exc}")
                return await interaction.followup.send(
                    "⚠️ Backup ถูกบันทึกแล้ว แต่ลบ Role ได้ไม่ครบ ข้อมูลสำรองยังอยู่",
                    ephemeral=True,
                )
    
            result = f"✅ สำรอง {len(eligible)} Role และลบออกจาก {member.mention} แล้ว"
            if skipped:
                result += f"\nℹ️ ข้าม {skipped} Role ที่บอทจัดการไม่ได้"
            await interaction.followup.send(result, ephemeral=True)
    
        @discord.ui.button(label="ยกเลิก", style=discord.ButtonStyle.secondary)
        async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
            self.stop()
            await interaction.response.edit_message(content="ยกเลิกแล้ว ไม่มีการเปลี่ยนแปลง", view=None)
    
    
    @bot.tree.command(name="backup_roles", description="สำรอง Role ของสมาชิกลง JSON แล้วลบ Role ที่จัดการได้")
    @app_commands.describe(member="สมาชิกที่ต้องการสำรองและลบ Role")
    async def backup_roles(interaction: discord.Interaction, member: discord.Member):
        if not _owner_only_role_manager(interaction):
            return await interaction.response.send_message("❌ เฉพาะเจ้าของบอทเท่านั้น", ephemeral=True)
        guild = interaction.guild
        if guild is None:
            return await interaction.response.send_message("❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True)
        if member.bot:
            return await interaction.response.send_message("❌ ไม่อนุญาตให้สำรองและลบ Role ของบัญชีบอท", ephemeral=True)
        me = guild.me or (guild.get_member(bot.user.id) if bot.user else None)
        if me is None or not me.guild_permissions.manage_roles:
            return await interaction.response.send_message("❌ บอทไม่มีสิทธิ์ Manage Roles", ephemeral=True)
        eligible = [r for r in member.roles if not r.is_default() and not r.managed and r < me.top_role]
        if not eligible:
            return await interaction.response.send_message("ℹ️ ไม่มี Role ที่บอทจัดการได้", ephemeral=True)
        old = ROLE_BACKUPS.get(str(guild.id), {}).get(str(member.id))
        warning = "\n⚠️ Backup เดิมจะถูกเขียนทับ" if old else ""
        names = "\n".join("• " + discord.utils.escape_markdown(r.name) for r in eligible[:20])
        if len(eligible) > 20:
            names += f"\n• และอีก {len(eligible) - 20} Role"
        await interaction.response.send_message(
            f"⚠️ ยืนยันสำรองและลบ Role ของ {member.mention}\n{names}{warning}\n"
            "จะไม่ลบ @everyone หรือ Role ที่บอทจัดการไม่ได้",
            view=RoleBackupConfirmView(interaction.user.id, guild.id, member.id),
            ephemeral=True,
        )
    
    
    @bot.tree.command(name="restore_roles", description="คืน Role จาก JSON โดยค้นหาชื่อ Role")
    @app_commands.describe(member="สมาชิกที่ต้องการคืน Role")
    async def restore_roles(interaction: discord.Interaction, member: discord.Member):
        if not _owner_only_role_manager(interaction):
            return await interaction.response.send_message("❌ เฉพาะเจ้าของบอทเท่านั้น", ephemeral=True)
        guild = interaction.guild
        if guild is None:
            return await interaction.response.send_message("❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True)
        me = guild.me or (guild.get_member(bot.user.id) if bot.user else None)
        if me is None or not me.guild_permissions.manage_roles:
            return await interaction.response.send_message("❌ บอทไม่มีสิทธิ์ Manage Roles", ephemeral=True)
        snapshot = ROLE_BACKUPS.get(str(guild.id), {}).get(str(member.id))
        if not isinstance(snapshot, dict) or not isinstance(snapshot.get("roles"), list):
            return await interaction.response.send_message("❌ ไม่พบข้อมูลสำรอง", ephemeral=True)
    
        await interaction.response.defer(ephemeral=True)
        restored, missing, skipped, already = [], [], [], []
        for entry in snapshot["roles"]:
            if not isinstance(entry, dict) or not entry.get("name"):
                continue
            name = str(entry["name"])
            matches = [r for r in guild.roles if r.name == name]
            if not matches:
                missing.append(name)
                continue
            if len(matches) > 1:
                skipped.append(name + " (ชื่อซ้ำ)")
                continue
            role = matches[0]
            if role.is_default() or role.managed or role >= me.top_role:
                skipped.append(name)
                continue
            if role in member.roles:
                already.append(name)
                continue
            try:
                await member.add_roles(role, reason=f"Restore roles by owner {interaction.user.id}")
                restored.append(name)
                await asyncio.sleep(0.15)
            except (discord.Forbidden, discord.HTTPException) as exc:
                print(f"restore_roles failed for {name}: {type(exc).__name__}: {exc}")
                skipped.append(name)
    
        result = [
            f"📦 ผลการคืน Role ให้ {member.mention}",
            f"✅ คืนสำเร็จ: {len(restored)}",
            f"ℹ️ มีอยู่แล้ว: {len(already)}",
            f"⚠️ ไม่พบชื่อ: {len(missing)}",
            f"⏭️ ข้าม/จัดการไม่ได้: {len(skipped)}",
        ]
        if missing:
            result.append("ไม่พบ: " + ", ".join(missing[:15]))
        if skipped:
            result.append("ข้าม: " + ", ".join(skipped[:15]))
        await interaction.followup.send("\n".join(result), ephemeral=True)
    
    
    @bot.tree.command(name="check_roles", description="ตรวจสอบข้อมูลสำรอง Role ของสมาชิก")
    @app_commands.describe(member="สมาชิกที่ต้องการตรวจสอบ")
    async def check_roles(interaction: discord.Interaction, member: discord.Member):
        if not _owner_only_role_manager(interaction):
            return await interaction.response.send_message("❌ เฉพาะเจ้าของบอทเท่านั้น", ephemeral=True)
        if interaction.guild is None:
            return await interaction.response.send_message("❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True)
        snapshot = ROLE_BACKUPS.get(str(interaction.guild.id), {}).get(str(member.id))
        if not isinstance(snapshot, dict):
            return await interaction.response.send_message("❌ ยังไม่มีข้อมูลสำรองของสมาชิกนี้", ephemeral=True)
        names = [str(r.get("name")) for r in snapshot.get("roles", []) if isinstance(r, dict) and r.get("name")]
        listing = "\n".join("• " + discord.utils.escape_markdown(n) for n in names[:30]) or "ไม่มี Role"
        if len(names) > 30:
            listing += f"\nและอีก {len(names) - 30} Role"
        await interaction.response.send_message(
            f"📦 ข้อมูลสำรอง Role\nสมาชิก: {member.mention}\n"
            f"วันที่: {snapshot.get('captured_at', 'ไม่ทราบเวลา')}\n"
            f"จำนวน: {len(names)}\n{listing}",
            ephemeral=True,
        )
    
    
    
    BULK_ACTION_DELAY = 0.25
    
    
    @bot.tree.command(
        name="role_add",
        description="เพิ่ม role ให้สมาชิก (เจ้าของบอทเท่านั้น)",
    )
    @app_commands.describe(
        member="เลือกสมาชิกที่จะเพิ่ม role ให้",
        role="เลือก role ที่ต้องการเพิ่ม",
    )
    async def role_add(
        interaction: discord.Interaction,
        member: discord.Member,
        role: discord.Role,
    ):
        if not _owner_only_role_manager(interaction):
            return await interaction.response.send_message(
                "❌ คำสั่งนี้ใช้ได้เฉพาะเจ้าของบอทเท่านั้น",
                ephemeral=True,
            )
    
        await interaction.response.defer(ephemeral=True)
        try:
            error = await _check_role_change(interaction, member, role)
            if error:
                return await interaction.followup.send(error, ephemeral=True)
            if role in member.roles:
                return await interaction.followup.send(
                    f"ℹ️ **{member.display_name}** มี role **{role.name}** อยู่แล้ว",
                    ephemeral=True,
                )
    
            await member.add_roles(
                role,
                reason=f"เพิ่ม role โดย bot owner {interaction.user} ({interaction.user.id})",
            )
            await interaction.followup.send(
                f"✅ เพิ่ม role **{role.name}** ให้ **{member.display_name}** แล้ว",
                ephemeral=True,
            )
        except discord.Forbidden:
            await interaction.followup.send(
                "❌ Discord ไม่อนุญาตให้บอทเพิ่ม role นี้ ตรวจลำดับ role และสิทธิ์ Manage Roles",
                ephemeral=True,
            )
        except discord.HTTPException as exc:
            print(f"role_add error: {exc}")
            await interaction.followup.send(
                "❌ เพิ่ม role ไม่สำเร็จ กรุณาลองใหม่อีกครั้ง",
                ephemeral=True,
            )
    
    
    @bot.tree.command(
        name="role_remove",
        description="ลบ role จากสมาชิก (เจ้าของบอทเท่านั้น)",
    )
    @app_commands.describe(
        member="เลือกสมาชิกที่จะลบ role ออก",
        role="เลือก role ที่ต้องการลบ",
    )
    async def role_remove(
        interaction: discord.Interaction,
        member: discord.Member,
        role: discord.Role,
    ):
        if not _owner_only_role_manager(interaction):
            return await interaction.response.send_message(
                "❌ คำสั่งนี้ใช้ได้เฉพาะเจ้าของบอทเท่านั้น",
                ephemeral=True,
            )
    
        await interaction.response.defer(ephemeral=True)
        try:
            error = await _check_role_change(interaction, member, role)
            if error:
                return await interaction.followup.send(error, ephemeral=True)
            if role not in member.roles:
                return await interaction.followup.send(
                    f"ℹ️ **{member.display_name}** ไม่มี role **{role.name}** อยู่แล้ว",
                    ephemeral=True,
                )
    
            await member.remove_roles(
                role,
                reason=f"ลบ role โดย bot owner {interaction.user} ({interaction.user.id})",
            )
            await interaction.followup.send(
                f"✅ ลบ role **{role.name}** จาก **{member.display_name}** แล้ว",
                ephemeral=True,
            )
        except discord.Forbidden:
            await interaction.followup.send(
                "❌ Discord ไม่อนุญาตให้บอทลบ role นี้ ตรวจลำดับ role และสิทธิ์ Manage Roles",
                ephemeral=True,
            )
        except discord.HTTPException as exc:
            print(f"role_remove error: {exc}")
            await interaction.followup.send(
                "❌ ลบ role ไม่สำเร็จ กรุณาลองใหม่อีกครั้ง",
                ephemeral=True,
            )
    
    
    class RoleAllConfirmView(discord.ui.View):
        def __init__(
            self,
            owner_id: int,
            role_id: int,
            add_role: bool,
            reason: str,
        ):
            super().__init__(timeout=60)
            self.owner_id = owner_id
            self.role_id = role_id
            self.add_role = add_role
            self.reason = reason
    
        async def interaction_check(self, interaction: discord.Interaction) -> bool:
            if interaction.user.id != self.owner_id:
                await interaction.response.send_message(
                    "❌ เฉพาะเจ้าของบอทที่สั่งคำสั่งนี้เท่านั้น",
                    ephemeral=True,
                )
                return False
            return True
    
        @discord.ui.button(
            label="✅ ยืนยันให้ role ทุกคน",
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
                    "❌ คำสั่งนี้ใช้ได้เฉพาะในเซิร์ฟเวอร์",
                    ephemeral=True,
                )
    
            role = guild.get_role(self.role_id)
            me = guild.me or guild.get_member(bot.user.id)
            if not role or not me:
                return await interaction.followup.send(
                    "❌ ไม่พบ role หรือข้อมูลบอทในเซิร์ฟเวอร์นี้",
                    ephemeral=True,
                )
    
            error = await _check_role_change(interaction, me, role)
            if error:
                return await interaction.followup.send(error, ephemeral=True)
    
            changed = 0
            unchanged = 0
            failed = 0
            action = "เพิ่ม" if self.add_role else "ลบ"
    
            for member in guild.members:
                if member.id == me.id:
                    unchanged += 1
                    continue
    
                already_has_role = role in member.roles
                if (self.add_role and already_has_role) or (
                    not self.add_role and not already_has_role
                ):
                    unchanged += 1
                    continue
    
                try:
                    if self.add_role:
                        await member.add_roles(role, reason=self.reason)
                    else:
                        await member.remove_roles(role, reason=self.reason)
                    changed += 1
                except (discord.Forbidden, discord.HTTPException):
                    failed += 1
                finally:
                    # Process bulk changes one member at a time and leave a small
                    # gap between API requests to reduce Discord rate-limit hits.
                    await asyncio.sleep(BULK_ACTION_DELAY)
    
            result = f"✅ {action} role **{role.name}** ให้สมาชิกที่จัดการได้แล้ว **{changed} คน**"
            details = []
            if unchanged:
                details.append(f"ไม่ต้องเปลี่ยนแปลง {unchanged} คน")
            if failed:
                details.append(f"ล้มเหลว {failed} คน")
            if details:
                result += "\n" + " | ".join(details)
            await interaction.followup.send(result, ephemeral=True)
    
            if LOG_CHANNEL_ID:
                log_ch = bot.get_channel(LOG_CHANNEL_ID)
                if log_ch:
                    await log_ch.send(
                        f"🏷️ **Role {action} All**\n"
                        f"👤 สั่งโดย {interaction.user.mention}\n"
                        f"🎯 Role: **{role.name}**\n"
                        f"📊 สำเร็จ {changed} คน | ไม่เปลี่ยน {unchanged} คน"
                        + (f" | ล้มเหลว {failed} คน" if failed else "")
                    )
    
        @discord.ui.button(
            label="❌ ยกเลิก",
            style=discord.ButtonStyle.secondary,
        )
        async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
            self.stop()
            await interaction.response.edit_message(
                content="❌ ยกเลิกการจัดการ role แล้ว",
                embed=None,
                view=None,
            )
    
    
    async def _prepare_role_all(
        interaction: discord.Interaction,
        role: discord.Role,
        add_role: bool,
        reason: str,
    ):
        if not _owner_only_role_manager(interaction):
            return await interaction.response.send_message(
                "❌ คำสั่งนี้ใช้ได้เฉพาะเจ้าของบอทเท่านั้น",
                ephemeral=True,
            )
    
        guild = interaction.guild
        me = guild.me or guild.get_member(bot.user.id)
        if not me:
            return await interaction.response.send_message(
                "❌ ไม่พบข้อมูลบอทในเซิร์ฟเวอร์นี้",
                ephemeral=True,
            )
    
        await interaction.response.defer(ephemeral=True)
        error = await _check_role_change(interaction, me, role)
        if error:
            return await interaction.followup.send(error, ephemeral=True)
    
        safe_reason = (
            reason.strip()
            if reason and reason.strip()
            else f"{'เพิ่ม' if add_role else 'ลบ'} role ให้สมาชิกทั้งหมดโดยเจ้าของบอท"
        )[:512]
        members = [member for member in guild.members if member.id != me.id]
        if add_role:
            actionable = [member for member in members if role not in member.roles]
            unchanged = len(members) - len(actionable)
            title = "ยืนยันการให้ role สมาชิกทั้งหมด"
            action_text = "ให้"
            button_text = "✅ ยืนยันให้ role ทุกคน"
        else:
            actionable = [member for member in members if role in member.roles]
            unchanged = len(members) - len(actionable)
            title = "ยืนยันการลบ role จากสมาชิกทั้งหมด"
            action_text = "ลบ"
            button_text = "✅ ยืนยันลบ role ทุกคน"
    
        embed = discord.Embed(
            title=f"⚠️ {title}",
            description=(
                f"จะ{action_text} role **{role.name}** ให้สมาชิก **{len(actionable)} คน** "
                f"ใน **{guild.name}**\n"
                f"สมาชิกที่ไม่ต้องเปลี่ยนแปลง: **{unchanged} คน**\n"
                f"เหตุผล: {safe_reason}\n\n"
                "**การกระทำนี้มีผลกับสมาชิกจำนวนมาก คุณแน่ใจหรือไม่?**"
            ),
            color=discord.Color.orange(),
        )
        view = RoleAllConfirmView(
            interaction.user.id,
            role.id,
            add_role,
            safe_reason,
        )
        view.children[0].label = button_text
        await interaction.followup.send(embed=embed, view=view, ephemeral=True)
    
    
    @bot.tree.command(
        name="role_add_all",
        description="เพิ่ม role ให้สมาชิกทุกคน (เจ้าของบอทเท่านั้น)",
    )
    @app_commands.describe(
        role="เลือก role ที่ต้องการเพิ่มให้สมาชิกทุกคน",
        reason="เหตุผลของการเพิ่ม role",
    )
    async def role_add_all(
        interaction: discord.Interaction,
        role: discord.Role,
        reason: str = "",
    ):
        await _prepare_role_all(interaction, role, True, reason)
    
    
    @bot.tree.command(
        name="role_remove_all",
        description="ลบ role จากสมาชิกทุกคน (เจ้าของบอทเท่านั้น)",
    )
    @app_commands.describe(
        role="เลือก role ที่ต้องการลบจากสมาชิกทุกคน",
        reason="เหตุผลของการลบ role",
    )
    async def role_remove_all(
        interaction: discord.Interaction,
        role: discord.Role,
        reason: str = "",
    ):
        await _prepare_role_all(interaction, role, False, reason)
    
    
    
