# Welcome/leave cards, member registration forms and their event handlers.
def register_member_commands(bot, shared_namespace: dict) -> None:
    # Keep all existing JSON stores and configuration dictionaries shared with main.py.
    globals().update({key: value for key, value in shared_namespace.items() if not key.startswith('__')})
    def _welcome_manager(interaction: discord.Interaction) -> bool:
        """Owner or Manage Server may configure welcome/leave cards."""
        return bool(
            interaction.guild
            and (
                interaction.user.id in OWNER_IDS
                or interaction.user.guild_permissions.manage_guild
            )
        )
    
    
    def _member_card_config(
        store: dict[str, dict], defaults: dict, guild_id: int
    ) -> dict | None:
        config = store.get(str(guild_id))
        if not config:
            return None
        merged = dict(defaults)
        merged.update(config)
        return merged
    
    
    def _welcome_config(guild_id: int) -> dict | None:
        return _member_card_config(WELCOME_CONFIGS, WELCOME_DEFAULTS, guild_id)
    
    
    def _leave_config(guild_id: int) -> dict | None:
        return _member_card_config(LEAVE_CONFIGS, LEAVE_DEFAULTS, guild_id)
    
    
    def _save_welcome_configs():
        cfg = load_config()
        cfg["welcome"] = WELCOME_CONFIGS
        save_config(cfg)
    
    
    def _save_leave_configs():
        cfg = load_config()
        cfg["leave"] = LEAVE_CONFIGS
        save_config(cfg)
    
    
    def _member_card_color(value: str, fallback_hex: str) -> int:
        raw = str(value or "").strip().lstrip("#")
        if len(raw) == 3:
            raw = "".join(char * 2 for char in raw)
        if len(raw) != 6 or not re.fullmatch(r"[0-9a-fA-F]{6}", raw):
            return int(fallback_hex, 16)
        return int(raw, 16)
    
    
    def _member_card_url(value: str) -> str:
        value = str(value or "").strip()
        if not value:
            return ""
        return value if re.match(r"^https?://", value, re.IGNORECASE) else ""
    
    
    def _member_card_text(
        template: str,
        member: discord.Member | discord.User,
        guild: discord.Guild,
    ) -> str:
        replacements = {
            "{mention}": getattr(member, "mention", f"<@{member.id}>"),
            "{user}": str(member),
            "{username}": getattr(member, "name", str(member)),
            "{display_name}": getattr(member, "display_name", str(member)),
            "{server}": guild.name,
            "{member_count}": str(guild.member_count or len(guild.members)),
            "{id}": str(member.id),
        }
        result = str(template or "")
        for key, value in replacements.items():
            result = result.replace(key, value)
        return result
    
    
    def _member_card_embed(
        config: dict,
        member: discord.Member | discord.User,
        guild: discord.Guild,
        *,
        default_title: str,
        default_description: str,
        fallback_color: str,
    ) -> discord.Embed:
        title = _member_card_text(config.get("title"), member, guild)[:256]
        description = _member_card_text(config.get("description"), member, guild)[:4096]
        embed = discord.Embed(
            title=title or default_title,
            description=description or default_description,
            color=_member_card_color(config.get("color", ""), fallback_color),
        )
    
        image_url = _member_card_url(config.get("image_url"))
        thumbnail_url = _member_card_url(config.get("thumbnail_url"))
        if image_url:
            embed.set_image(url=image_url)
    
        avatar_url = getattr(getattr(member, "display_avatar", None), "url", None)
        if thumbnail_url or avatar_url:
            embed.set_thumbnail(url=thumbnail_url or avatar_url)
    
        footer = _member_card_text(config.get("footer"), member, guild)[:2048]
        if footer:
            embed.set_footer(text=footer)
        if avatar_url:
            embed.set_author(
                name=getattr(member, "display_name", str(member)),
                icon_url=avatar_url,
            )
        return embed
    
    
    def _welcome_embed(
        config: dict, member: discord.Member | discord.User, guild: discord.Guild
    ) -> discord.Embed:
        return _member_card_embed(
            config,
            member,
            guild,
            default_title="ยินดีต้อนรับสมาชิกใหม่! 🎉",
            default_description=f"ยินดีต้อนรับ {getattr(member, 'mention', member)}!",
            fallback_color=WELCOME_DEFAULTS["color"],
        )
    
    
    def _leave_embed(
        config: dict, member: discord.Member | discord.User, guild: discord.Guild
    ) -> discord.Embed:
        return _member_card_embed(
            config,
            member,
            guild,
            default_title="ลาก่อนนะ 👋",
            default_description=(
                f"{getattr(member, 'mention', member)} ได้ออกจากเซิร์ฟเวอร์แล้ว"
            ),
            fallback_color=LEAVE_DEFAULTS["color"],
        )
    
    
    # Back-compat aliases used by older helpers / form code
    def _welcome_text(
        template: str, member: discord.Member | discord.User, guild: discord.Guild
    ) -> str:
        return _member_card_text(template, member, guild)
    
    
    def _leave_text(
        template: str, member: discord.Member | discord.User, guild: discord.Guild
    ) -> str:
        return _member_card_text(template, member, guild)
    
    
    async def _member_card_channel_is_ready(
        interaction: discord.Interaction, channel: discord.TextChannel
    ) -> bool:
        me = interaction.guild.me if interaction.guild else None
        if me is None:
            return False
        permissions = channel.permissions_for(me)
        return (
            permissions.view_channel
            and permissions.send_messages
            and permissions.embed_links
        )
    
    
    async def _send_member_card(
        *,
        guild: discord.Guild,
        member: discord.Member | discord.User,
        config: dict,
        embed_builder,
        log_tag: str,
    ):
        channel = guild.get_channel(config.get("channel_id"))
        if channel is None or not hasattr(channel, "send"):
            print(f"{log_tag}: channel not found in guild {guild.id}")
            return
        try:
            embed = embed_builder(config, member, guild)
            content = (
                _member_card_text("{mention}", member, guild)
                if config.get("mention", True)
                else None
            )
            await channel.send(
                content=content,
                embed=embed,
                allowed_mentions=discord.AllowedMentions(
                    users=True, roles=False, everyone=False
                ),
            )
        except discord.Forbidden:
            print(f"{log_tag}: missing permission in guild {guild.id}")
        except discord.HTTPException as error:
            print(f"{log_tag}: failed to send in guild {guild.id}: {error}")
    
    
    class MemberCardSetupModal(discord.ui.Modal):
        """Shared setup modal for welcome and leave cards."""
    
        def __init__(
            self,
            *,
            kind: str,
            channel: discord.TextChannel,
            existing: dict | None = None,
            uploaded_image_url: str = "",
            defaults: dict,
            store: dict,
            save_fn,
            modal_title: str,
            success_label: str,
            preview_command: str,
            color_hint: str,
        ):
            super().__init__(title=modal_title)
            existing = existing or defaults
            self.kind = kind
            self.channel = channel
            self.uploaded_image_url = uploaded_image_url
            self.defaults = defaults
            self.store = store
            self.save_fn = save_fn
            self.success_label = success_label
            self.preview_command = preview_command
            self.color_hint = color_hint
    
            self.title_input = discord.ui.TextInput(
                label="หัวข้อการ์ด",
                default=str(existing.get("title", ""))[:256],
                max_length=256,
                required=True,
            )
            self.description_input = discord.ui.TextInput(
                label="ข้อความหลัก",
                default=str(existing.get("description", ""))[:4000],
                max_length=4000,
                style=discord.TextStyle.paragraph,
                required=True,
            )
            self.color_input = discord.ui.TextInput(
                label=f"สี Embed เช่น {color_hint}",
                default=f"#{existing.get('color', defaults['color']).lstrip('#')}",
                max_length=7,
                required=True,
            )
            self.image_input = discord.ui.TextInput(
                label="URL รูปใหญ่ (ถ้าไม่ได้อัปโหลดภาพ)",
                default=""
                if uploaded_image_url
                else str(existing.get("image_url", ""))[:500],
                max_length=500,
                required=False,
            )
            self.footer_input = discord.ui.TextInput(
                label="ข้อความท้ายการ์ด (ไม่บังคับ)",
                default=str(existing.get("footer", ""))[:2048],
                max_length=2048,
                required=False,
            )
            for item in (
                self.title_input,
                self.description_input,
                self.color_input,
                self.image_input,
                self.footer_input,
            ):
                self.add_item(item)
    
        async def on_submit(self, interaction: discord.Interaction):
            color = self.color_input.value.strip().lstrip("#")
            if len(color) not in (3, 6) or not re.fullmatch(r"[0-9a-fA-F]+", color):
                return await interaction.response.send_message(
                    f"❌ สีไม่ถูกต้อง กรุณาใช้รูปแบบ `{self.color_hint}` หรือ `{self.color_hint.lstrip('#')}`",
                    ephemeral=True,
                )
    
            image_url = self.uploaded_image_url or self.image_input.value.strip()
            if (
                not self.uploaded_image_url
                and image_url
                and not re.match(r"^https?://", image_url, re.IGNORECASE)
            ):
                return await interaction.response.send_message(
                    "❌ URL รูปใหญ่ต้องขึ้นต้นด้วย `http://` หรือ `https://`",
                    ephemeral=True,
                )
    
            guild_id = str(interaction.guild.id)
            self.store[guild_id] = {
                "enabled": True,
                "channel_id": self.channel.id,
                "title": self.title_input.value.strip(),
                "description": self.description_input.value.strip(),
                "color": color.upper(),
                "image_url": image_url,
                "thumbnail_url": "",
                "footer": self.footer_input.value.strip(),
                "mention": True,
            }
            self.save_fn()
            image_note = (
                "ใช้ภาพที่คุณอัปโหลดแล้ว"
                if self.uploaded_image_url
                else "ใช้ URL รูปภาพที่กรอกไว้"
                if image_url
                else "ยังไม่ได้ตั้งภาพใหญ่"
            )
            await interaction.response.send_message(
                f"✅ ตั้งค่า{self.success_label}ใน {self.channel.mention} แล้ว\n"
                f"🖼️ {image_note}\n"
                "ตัวแปรที่ใช้ได้: `{mention}` `{username}` `{display_name}` "
                "`{server}` `{member_count}` `{id}`\n"
                f"ใช้ `{self.preview_command}` เพื่อดูตัวอย่างก่อนเปิดใช้งานจริง",
                ephemeral=True,
            )
    
    
    async def _run_member_card_setup(
        interaction: discord.Interaction,
        channel: discord.TextChannel,
        image: discord.Attachment | None,
        *,
        kind: str,
        existing: dict | None,
        defaults: dict,
        store: dict,
        save_fn,
        modal_title: str,
        success_label: str,
        preview_command: str,
        color_hint: str,
        permission_label: str,
    ):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ คำสั่งนี้ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        if not _welcome_manager(interaction):
            return await interaction.response.send_message(
                f"❌ ต้องมีสิทธิ์จัดการเซิร์ฟเวอร์จึงตั้งค่า{permission_label}ได้",
                ephemeral=True,
            )
        if not await _member_card_channel_is_ready(interaction, channel):
            return await interaction.response.send_message(
                "❌ บอทต้องมีสิทธิ์ดูห้อง, ส่งข้อความ และฝังลิงก์ในห้องนี้",
                ephemeral=True,
            )
    
        uploaded_image_url = ""
        if image:
            image_extensions = (".png", ".jpg", ".jpeg", ".webp", ".gif")
            is_image = (image.content_type or "").lower().startswith(
                "image/"
            ) or image.filename.lower().endswith(image_extensions)
            if not is_image:
                return await interaction.response.send_message(
                    "❌ ไฟล์ที่แนบต้องเป็นภาพ เช่น PNG, JPG, WEBP หรือ GIF",
                    ephemeral=True,
                )
            uploaded_image_url = image.url
    
        await interaction.response.send_modal(
            MemberCardSetupModal(
                kind=kind,
                channel=channel,
                existing=existing,
                uploaded_image_url=uploaded_image_url,
                defaults=defaults,
                store=store,
                save_fn=save_fn,
                modal_title=modal_title,
                success_label=success_label,
                preview_command=preview_command,
                color_hint=color_hint,
            )
        )
    
    
    @bot.tree.command(
        name="welcome_setup",
        description="ตั้งค่าการ์ดต้อนรับสมาชิกใหม่แบบปรับแต่งได้",
    )
    @app_commands.describe(
        channel="ห้องที่จะส่งข้อความต้อนรับ",
        image="อัปโหลดภาพจากเครื่องเพื่อใช้เป็นภาพใหญ่ในการ์ด (ไม่บังคับ)",
    )
    async def welcome_setup(
        interaction: discord.Interaction,
        channel: discord.TextChannel,
        image: discord.Attachment | None = None,
    ):
        await _run_member_card_setup(
            interaction,
            channel,
            image,
            kind="welcome",
            existing=_welcome_config(interaction.guild.id) if interaction.guild else None,
            defaults=WELCOME_DEFAULTS,
            store=WELCOME_CONFIGS,
            save_fn=_save_welcome_configs,
            modal_title="🎉 ตั้งค่าข้อความต้อนรับ",
            success_label="ข้อความต้อนรับ",
            preview_command="/welcome_preview",
            color_hint="#5865F2",
            permission_label="ข้อความต้อนรับ",
        )
    
    
    @bot.tree.command(name="welcome_preview", description="ดูตัวอย่างการ์ดต้อนรับ")
    async def welcome_preview(interaction: discord.Interaction):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ คำสั่งนี้ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        config = _welcome_config(interaction.guild.id)
        if not config:
            return await interaction.response.send_message(
                "ℹ️ ยังไม่ได้ตั้งค่าข้อความต้อนรับ ใช้ `/welcome_setup` ก่อน",
                ephemeral=True,
            )
        embed = _welcome_embed(config, interaction.user, interaction.guild)
        content = _member_card_text("{mention}", interaction.user, interaction.guild)
        await interaction.response.send_message(
            content=content,
            embed=embed,
            allowed_mentions=discord.AllowedMentions.none(),
            ephemeral=True,
        )
    
    
    @bot.tree.command(name="welcome_config", description="ดูการตั้งค่าข้อความต้อนรับปัจจุบัน")
    async def welcome_config(interaction: discord.Interaction):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ คำสั่งนี้ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        config = _welcome_config(interaction.guild.id)
        if not config:
            return await interaction.response.send_message(
                "ℹ️ ยังไม่ได้ตั้งค่าข้อความต้อนรับ ใช้ `/welcome_setup` ก่อน",
                ephemeral=True,
            )
        channel = interaction.guild.get_channel(config.get("channel_id"))
        status = "เปิดใช้งาน" if config.get("enabled", True) else "ปิดใช้งาน"
        await interaction.response.send_message(
            f"🎉 **ข้อความต้อนรับ: {status}**\n"
            f"ห้อง: {channel.mention if channel else '`ไม่พบห้องเดิม`'}\n"
            f"หัวข้อ: {config.get('title', '-')}\n"
            f"สี: `#{config.get('color', WELCOME_DEFAULTS['color'])}`",
            ephemeral=True,
        )
    
    
    @bot.tree.command(name="welcome_disable", description="ปิดข้อความต้อนรับสมาชิกใหม่")
    async def welcome_disable(interaction: discord.Interaction):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ คำสั่งนี้ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        if not _welcome_manager(interaction):
            return await interaction.response.send_message(
                "❌ ต้องมีสิทธิ์จัดการเซิร์ฟเวอร์จึงปิดระบบได้", ephemeral=True
            )
        config = _welcome_config(interaction.guild.id)
        if not config:
            return await interaction.response.send_message(
                "ℹ️ ยังไม่ได้ตั้งค่าข้อความต้อนรับ", ephemeral=True
            )
        config["enabled"] = False
        WELCOME_CONFIGS[str(interaction.guild.id)] = config
        _save_welcome_configs()
        await interaction.response.send_message(
            "✅ ปิดข้อความต้อนรับแล้ว (ข้อมูลการตกแต่งยังเก็บไว้ ใช้ `/welcome_setup` เพื่อเปิดใหม่)",
            ephemeral=True,
        )
    
    
    @bot.tree.command(
        name="leave_setup",
        description="ตั้งค่าการ์ดลาจากเซิร์ฟเวอร์เมื่อสมาชิกออก (เหมือน welcome)",
    )
    @app_commands.describe(
        channel="ห้องที่จะส่งข้อความลา",
        image="อัปโหลดภาพจากเครื่องเพื่อใช้เป็นภาพใหญ่ในการ์ด (ไม่บังคับ)",
    )
    async def leave_setup(
        interaction: discord.Interaction,
        channel: discord.TextChannel,
        image: discord.Attachment | None = None,
    ):
        await _run_member_card_setup(
            interaction,
            channel,
            image,
            kind="leave",
            existing=_leave_config(interaction.guild.id) if interaction.guild else None,
            defaults=LEAVE_DEFAULTS,
            store=LEAVE_CONFIGS,
            save_fn=_save_leave_configs,
            modal_title="👋 ตั้งค่าข้อความลาจากเซิร์ฟเวอร์",
            success_label="ข้อความลาจากเซิร์ฟเวอร์",
            preview_command="/leave_preview",
            color_hint="#ED4245",
            permission_label="ข้อความลา",
        )
    
    
    @bot.tree.command(name="leave_preview", description="ดูตัวอย่างการ์ดลาจากเซิร์ฟเวอร์")
    async def leave_preview(interaction: discord.Interaction):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ คำสั่งนี้ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        config = _leave_config(interaction.guild.id)
        if not config:
            return await interaction.response.send_message(
                "ℹ️ ยังไม่ได้ตั้งค่าข้อความลา ใช้ `/leave_setup` ก่อน",
                ephemeral=True,
            )
        embed = _leave_embed(config, interaction.user, interaction.guild)
        content = _member_card_text("{mention}", interaction.user, interaction.guild)
        await interaction.response.send_message(
            content=content,
            embed=embed,
            allowed_mentions=discord.AllowedMentions.none(),
            ephemeral=True,
        )
    
    
    @bot.tree.command(name="leave_config", description="ดูการตั้งค่าข้อความลาจากเซิร์ฟเวอร์ปัจจุบัน")
    async def leave_config(interaction: discord.Interaction):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ คำสั่งนี้ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        config = _leave_config(interaction.guild.id)
        if not config:
            return await interaction.response.send_message(
                "ℹ️ ยังไม่ได้ตั้งค่าข้อความลา ใช้ `/leave_setup` ก่อน",
                ephemeral=True,
            )
        channel = interaction.guild.get_channel(config.get("channel_id"))
        status = "เปิดใช้งาน" if config.get("enabled", True) else "ปิดใช้งาน"
        await interaction.response.send_message(
            f"👋 **ข้อความลาจากเซิร์ฟเวอร์: {status}**\n"
            f"ห้อง: {channel.mention if channel else '`ไม่พบห้องเดิม`'}\n"
            f"หัวข้อ: {config.get('title', '-')}\n"
            f"สี: `#{config.get('color', LEAVE_DEFAULTS['color'])}`",
            ephemeral=True,
        )
    
    
    @bot.tree.command(name="leave_disable", description="ปิดข้อความลาจากเซิร์ฟเวอร์เมื่อสมาชิกออก")
    async def leave_disable(interaction: discord.Interaction):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ คำสั่งนี้ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        if not _welcome_manager(interaction):
            return await interaction.response.send_message(
                "❌ ต้องมีสิทธิ์จัดการเซิร์ฟเวอร์จึงปิดระบบได้", ephemeral=True
            )
        config = _leave_config(interaction.guild.id)
        if not config:
            return await interaction.response.send_message(
                "ℹ️ ยังไม่ได้ตั้งค่าข้อความลา", ephemeral=True
            )
        config["enabled"] = False
        LEAVE_CONFIGS[str(interaction.guild.id)] = config
        _save_leave_configs()
        await interaction.response.send_message(
            "✅ ปิดข้อความลาแล้ว (ข้อมูลการตกแต่งยังเก็บไว้ ใช้ `/leave_setup` เพื่อเปิดใหม่)",
            ephemeral=True,
        )
    
    
    @bot.event
    async def on_member_join(member: discord.Member):
        config = _welcome_config(member.guild.id)
        if not config or not config.get("enabled", True):
            return
        await _send_member_card(
            guild=member.guild,
            member=member,
            config=config,
            embed_builder=_welcome_embed,
            log_tag="welcome",
        )
    
    
    @bot.event
    async def on_member_remove(member: discord.Member):
        config = _leave_config(member.guild.id)
        if not config or not config.get("enabled", True):
            return
        await _send_member_card(
            guild=member.guild,
            member=member,
            config=config,
            embed_builder=_leave_embed,
            log_tag="leave",
        )
    
    
    # ===== CUSTOM FORMS UI (multi-form, editable questions, auto-approve) =====
    # Commands:
    #   /form_create          สร้างฟอร์มใหม่
    #   /form_questions       เปลี่ยนคำถามของฟอร์ม
    #   /form_panel           โพสต์แผง + ห้องยืนยัน + role
    #   /form_list            รายการฟอร์ม
    #   /form_delete          ลบฟอร์ม
    #   /setup_form           สร้างฟอร์มครั้งเดียวจบ (เหมือน /setup_apply)
    #   /from_member          แผงต้อนรับ/ลงทะเบียนสมาชิก — ข้อความอิสระ + role ทันที
    #   /setcharacter_*       ทางลัดเก่า (character form) + alias ไป /from_member
    
    
    async def _post_form_application(
        guild: discord.Guild | None,
        member: discord.abc.User,
        form: dict,
        answers: list[tuple[str, str]],
        role_note: str,
    ):
        targets: list = []
        confirm_id = form.get("confirm_channel_id")
        if guild and confirm_id:
            ch = guild.get_channel(int(confirm_id))
            if ch is not None:
                targets.append(ch)
        if LOG_CHANNEL_ID:
            log_ch = bot.get_channel(LOG_CHANNEL_ID)
            if log_ch is not None and log_ch not in targets:
                targets.append(log_ch)
        if not targets:
            return
    
        role_id = form.get("role_id")
        role = guild.get_role(int(role_id)) if guild and role_id else None
        form_name = form.get("name") or form.get("form_id") or "ฟอร์ม"
        avatar_url = getattr(getattr(member, "display_avatar", None), "url", None)
    
        # Style close to the welcome/register screenshot:
        # content = @user ได้รับเรียบร้อยแล้ว
        # embed body lists each answer with ℹ️ / ↳ lines + user thumbnail
        lines = []
        for label, value in answers:
            lines.append(f"ℹ️ **{label}** :")
            lines.append(f"↳ {(value or '—')[:500]}")
        if role:
            lines.append(f"\n🏷️ Role: {role.mention}")
        if role_note:
            lines.append(str(role_note)[:200])
    
        embed = discord.Embed(
            description="\n".join(lines)[:4096],
            color=discord.Color.green(),
            timestamp=datetime.now(timezone.utc),
        )
        embed.set_author(name=str(member), icon_url=avatar_url)
        if avatar_url:
            embed.set_thumbnail(url=avatar_url)
        # Optional panel image as small accent if set
        panel_img = _panel_image_url(form)
        if panel_img and panel_img != avatar_url:
            embed.set_image(url=panel_img)
        embed.set_footer(text=f"ID: {member.id} • {form_name} • อนุมัติอัตโนมัติ ✅")
    
        content = f"{member.mention} ได้รับเรียบร้อยแล้ว"
        for target in targets:
            try:
                await target.send(
                    content=content,
                    embed=embed,
                    allowed_mentions=discord.AllowedMentions(
                        users=True, roles=False, everyone=False
                    ),
                )
            except Exception as exc:
                print(f"form confirm post failed ({target}): {exc}")
    
    
    def _build_form_modal(guild_id: int | None, form_id: str):
        form = _get_form(guild_id, form_id) if guild_id else None
        if form is None:
            form = {
                "form_id": form_id,
                "name": form_id,
                "title": "📋 ฟอร์ม",
                "questions": [dict(q) for q in DEFAULT_FORM_QUESTIONS],
                "role_id": None,
                "confirm_channel_id": None,
            }
        questions = form["questions"][:5]
        modal_title = str(form.get("title") or "📋 ฟอร์ม")[:45]
    
        class DynamicFormModal(discord.ui.Modal, title=modal_title):
            def __init__(self):
                super().__init__(title=modal_title)
                self._form = form
                self._question_meta = questions
                self._inputs: list[discord.ui.TextInput] = []
                for idx, q in enumerate(questions):
                    style = (
                        discord.TextStyle.paragraph
                        if q.get("paragraph")
                        else discord.TextStyle.short
                    )
                    field = discord.ui.TextInput(
                        label=q["label"][:45],
                        placeholder=q.get("placeholder", "พิมพ์คำตอบ...")[:100],
                        required=bool(q.get("required", True)),
                        max_length=400 if q.get("paragraph") else 100,
                        style=style,
                        custom_id=f"form_q_{idx}",
                    )
                    self._inputs.append(field)
                    self.add_item(field)
    
            async def on_submit(self, interaction: discord.Interaction):
                await interaction.response.defer(ephemeral=True)
                answers: list[tuple[str, str]] = []
                for q, field in zip(self._question_meta, self._inputs):
                    answers.append((q["label"], (field.value or "").strip()))
    
                # Map common labels for AI character name support
                char_name = ""
                description = ""
                for label, value in answers:
                    low = label.lower()
                    if not char_name and (
                        "ชื่อ" in label or "name" in low or "หัวข้อ" in label
                    ):
                        char_name = value
                    elif not description and (
                        "อธิบาย" in label
                        or "desc" in low
                        or "รายละเอียด" in label
                        or "detail" in low
                    ):
                        description = value
                if not char_name and answers:
                    char_name = answers[0][1]
                if not description and len(answers) > 1:
                    description = answers[1][1]
    
                uid_str = str(interaction.user.id)
                # Always store latest answers; character fields updated when relevant
                entry = characters_data.get(uid_str, {})
                entry.update(
                    {
                        "discord_id": interaction.user.id,
                        "discord_name": str(interaction.user),
                        "answers": {label: value for label, value in answers},
                        "form_id": self._form.get("form_id"),
                        "registered_at": datetime.now(timezone.utc).isoformat(),
                    }
                )
                if char_name:
                    entry["character_name"] = char_name
                if description:
                    entry["description"] = description
                characters_data[uid_str] = entry
                save_characters(characters_data)
                pending_character.discard(interaction.user.id)
    
                role_note = ""
                if interaction.guild is not None and self._form.get("role_id"):
                    role_note = await assign_role_on_submit(
                        interaction.guild,
                        interaction.user,
                        self._form.get("role_id"),
                        reason=f"ส่งฟอร์ม {self._form.get('name')} — อนุมัติอัตโนมัติ",
                    )
    
                await _post_form_application(
                    interaction.guild,
                    interaction.user,
                    self._form,
                    answers,
                    role_note,
                )
    
                embed = discord.Embed(
                    title="✅ อนุมัติแล้ว — ส่งฟอร์มสำเร็จ!",
                    description=f"ฟอร์ม **{self._form.get('name')}** ถูกอนุมัติอัตโนมัติแล้ว",
                    color=discord.Color.green(),
                )
                for label, value in answers:
                    embed.add_field(
                        name=label[:256], value=(value or "—")[:1024], inline=False
                    )
                if role_note:
                    embed.add_field(name="ผลลัพธ์ Role", value=role_note, inline=False)
                await interaction.followup.send(embed=embed, ephemeral=True)
    
        return DynamicFormModal()
    
    
    class FormRegisterView(discord.ui.View):
        """Persistent button bound to one form_id via custom_id.
    
        button_label / button_style are only used when *sending* a new panel
        message. On restart, Discord keeps the label that was on the message;
        add_view only needs the matching custom_id for the callback.
        """
    
        def __init__(
            self,
            form_id: str,
            button_label: str | None = None,
            button_style: discord.ButtonStyle | None = None,
        ):
            super().__init__(timeout=None)
            self.form_id = str(form_id)
            label = (button_label or "ยืนยันตัวตนตรงนี้นา, click ✅")[:80]
            style = button_style or discord.ButtonStyle.success
            button = discord.ui.Button(
                label=label,
                style=style,
                custom_id=f"form_register:{self.form_id}",
            )
            button.callback = self._on_click
            self.add_item(button)
    
        async def _on_click(self, interaction: discord.Interaction):
            pending_character.add(interaction.user.id)
            guild_id = interaction.guild.id if interaction.guild else None
            if guild_id and _get_form(guild_id, self.form_id) is None:
                return await interaction.response.send_message(
                    "❌ ฟอร์มนี้ถูกลบหรือยังไม่ได้ตั้งค่า", ephemeral=True
                )
            await interaction.response.send_modal(_build_form_modal(guild_id, self.form_id))
    
    
    # Back-compat alias used by older code paths
    class CharacterRegisterView(FormRegisterView):
        def __init__(self, form_id: str = "character"):
            super().__init__(form_id)
    
    
    class FormQuestionsModal(discord.ui.Modal, title="📝 ตั้งคำถามในฟอร์ม"):
        q1 = discord.ui.TextInput(
            label="คำถามที่ 1 (ต้องมี)",
            placeholder="เช่น ชื่อตัวละคร / ชื่อจริง / หัวข้อ",
            max_length=45,
            required=True,
        )
        q2 = discord.ui.TextInput(
            label="คำถามที่ 2 (ว่าง = ไม่ใช้)",
            placeholder="เช่น รายละเอียด / อายุ",
            max_length=45,
            required=False,
        )
        q3 = discord.ui.TextInput(
            label="คำถามที่ 3 (ว่าง = ไม่ใช้)",
            placeholder="เช่น ที่มา / เหตุผลที่สมัคร",
            max_length=45,
            required=False,
        )
        q4 = discord.ui.TextInput(
            label="คำถามที่ 4 (ว่าง = ไม่ใช้)",
            placeholder="เช่น ประสบการณ์",
            max_length=45,
            required=False,
        )
        q5 = discord.ui.TextInput(
            label="คำถามที่ 5 (ว่าง = ไม่ใช้)",
            placeholder="เช่น หมายเหตุ",
            max_length=45,
            required=False,
        )
    
        def __init__(self, form_id: str, existing: list[dict] | None = None):
            super().__init__()
            self.form_id = form_id
            if existing:
                fields = [self.q1, self.q2, self.q3, self.q4, self.q5]
                for i, q in enumerate(existing[:5]):
                    fields[i].default = str(q.get("label") or "")[:45]
    
        async def on_submit(self, interaction: discord.Interaction):
            if not interaction.guild:
                return await interaction.response.send_message(
                    "❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
                )
            labels = [
                self.q1.value.strip(),
                (self.q2.value or "").strip(),
                (self.q3.value or "").strip(),
                (self.q4.value or "").strip(),
                (self.q5.value or "").strip(),
            ]
            questions = []
            for i, label in enumerate(labels):
                if not label:
                    continue
                questions.append(
                    {
                        "label": label[:45],
                        "placeholder": "พิมพ์คำตอบ...",
                        "required": i == 0,
                        "paragraph": i > 0,
                    }
                )
            if not questions:
                return await interaction.response.send_message(
                    "❌ ต้องมีอย่างน้อย 1 คำถาม", ephemeral=True
                )
    
            guild_key = str(interaction.guild.id)
            forms = CUSTOM_FORMS.setdefault(guild_key, {})
            current = forms.get(self.form_id) or {"name": self.form_id}
            current["questions"] = questions
            forms[self.form_id] = current
            _save_custom_forms()
    
            preview = "\n".join(f"{i + 1}. {q['label']}" for i, q in enumerate(questions))
            refresh_note = await _refresh_form_panel(interaction.guild, self.form_id)
            extra = (
                f"\n🔄 {refresh_note}"
                if refresh_note
                else "\nℹ️ ยังไม่มีแผง — ใช้ `/form_panel` หรือ `/setup_form` เพื่อโพสต์"
            )
            await interaction.response.send_message(
                f"✅ อัปเดตคำถามฟอร์ม **{current.get('name', self.form_id)}** แล้ว "
                f"({len(questions)} ข้อ)\n{preview}{extra}",
                ephemeral=True,
            )
    
    
    async def _form_autocomplete(interaction: discord.Interaction, current: str):
        if not interaction.guild:
            return []
        choices = []
        for fid, data in _list_forms(interaction.guild.id):
            name = data.get("name") or fid
            label = f"{name} ({fid})"
            if current.lower() in label.lower() or current.lower() in fid.lower():
                choices.append(app_commands.Choice(name=label[:100], value=fid))
        return choices[:25]
    
    
    # ----- setup_form: one-shot wizard like /setup_apply -----
    class SetupFormDetailsModal(discord.ui.Modal, title="📋 ตั้งค่าฟอร์ม"):
        """Step 2 of /setup_form — name, description, and up to 5 questions."""
    
        form_name = discord.ui.TextInput(
            label="ชื่อฟอร์ม",
            placeholder="เช่น ตัวละคร / สมัครสตาฟ / ลงทะเบียนอีเวนต์",
            max_length=80,
            required=True,
        )
        form_title = discord.ui.TextInput(
            label="หัวข้อบนแผง",
            placeholder="เช่น  ลงทะเบียน",
            max_length=100,
            required=False,
        )
        form_description = discord.ui.TextInput(
            label="คำอธิบายบนแผง",
            placeholder="ข้อความแนะนำด้านบนแผงฟอร์ม",
            style=discord.TextStyle.paragraph,
            max_length=500,
            required=False,
            default="กดปุ่มด้านล่างเพื่อกรอกฟอร์ม — ส่งแล้วได้ role ทันที",
        )
        questions_raw = discord.ui.TextInput(
            label="คำถาม (1 บรรทัด = 1 ข้อ, สูงสุด 5)",
            placeholder="ชื่อตัวละคร\nคำอธิบาย\nที่มา",
            style=discord.TextStyle.paragraph,
            max_length=400,
            required=True,
            default="ชื่อ / หัวข้อ\nรายละเอียด",
        )
    
        def __init__(
            self,
            channel: discord.TextChannel,
            confirm_channel: discord.TextChannel,
            role: discord.Role,
            image_url: str = "",
        ):
            super().__init__()
            self.channel = channel
            self.confirm_channel = confirm_channel
            self.role = role
            self.image_url = image_url
    
        async def on_submit(self, interaction: discord.Interaction):
            await interaction.response.defer(ephemeral=True)
            if not interaction.guild:
                return await interaction.followup.send(
                    "❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
                )
    
            name = self.form_name.value.strip()[:80]
            title = (self.form_title.value or "").strip() or f"📋 {name}"
            description = (self.form_description.value or "").strip() or (
                "กดปุ่มด้านล่างเพื่อกรอกฟอร์ม — ส่งแล้วระบบอนุมัติอัตโนมัติ"
            )
            q_lines = [
                ln.strip()
                for ln in (self.questions_raw.value or "").splitlines()
                if ln.strip()
            ][:5]
            if not name:
                return await interaction.followup.send("❌ ต้องมีชื่อฟอร์ม", ephemeral=True)
            if not q_lines:
                return await interaction.followup.send(
                    "❌ ต้องมีอย่างน้อย 1 คำถาม", ephemeral=True
                )
    
            questions = []
            for i, label in enumerate(q_lines):
                questions.append(
                    {
                        "label": label[:45],
                        "placeholder": "พิมพ์คำตอบ...",
                        "required": i == 0,
                        "paragraph": i > 0,
                    }
                )
    
            guild_key = str(interaction.guild.id)
            forms = CUSTOM_FORMS.setdefault(guild_key, {})
            form_id = _slugify_form_id(name)
            base = form_id
            n = 2
            while form_id in forms:
                form_id = f"{base}-{n}"
                n += 1
    
            # delete nothing yet — brand new form
            forms[form_id] = {
                "name": name,
                "title": title[:256],
                "description": description[:2000],
                "questions": questions,
                "role_id": self.role.id,
                "confirm_channel_id": self.confirm_channel.id,
                "panel_channel_id": None,
                "panel_message_id": None,
                "image_url": self.image_url or "",
                "button_label": "ยืนยันตัวตนตรงนี้นา, click ✅",
                "free_text": True,
            }
    
            data = _get_form(interaction.guild.id, form_id)
            embed = _build_panel_embed(data, self.role, self.confirm_channel)
            view = FormRegisterView(form_id, button_label=data.get("button_label"))
            try:
                msg = await self.channel.send(embed=embed, view=view)
            except discord.Forbidden:
                forms.pop(form_id, None)
                return await interaction.followup.send(
                    f"❌ ส่งแผงใน {self.channel.mention} ไม่ได้", ephemeral=True
                )
            except discord.HTTPException as exc:
                forms.pop(form_id, None)
                return await interaction.followup.send(
                    f"❌ ส่งแผงไม่สำเร็จ: {exc}", ephemeral=True
                )
    
            forms[form_id]["panel_channel_id"] = self.channel.id
            forms[form_id]["panel_message_id"] = msg.id
            _save_custom_forms()
            try:
                bot.add_view(view)
            except Exception:
                pass
    
            q_preview = "\n".join(f"{i + 1}. {q['label']}" for i, q in enumerate(questions))
            await interaction.followup.send(
                f"✅ สร้างฟอร์ม **{name}** สำเร็จ (แบบ `/setup_apply` ครั้งเดียวจบ)\n"
                f"🆔 `{form_id}`\n"
                f"📌 แผง: {self.channel.mention}\n"
                f"📋 ห้องยืนยัน: {self.confirm_channel.mention}\n"
                f"🏷️ Role: **{self.role.name}** (ให้อัตโนมัติ)\n"
                f"🖼️ รูป: {'มี' if self.image_url else 'ไม่มี'}\n"
                f"📝 คำถาม:\n{q_preview}\n\n"
                f"แก้คำถามทีหลัง: `/form_questions form:{form_id}`\n"
                f"แก้หัวข้อ/คำอธิบาย/รูป: `/form_edit form:{form_id}`",
                ephemeral=True,
            )
    
    
    @bot.tree.command(
        name="setup_form",
        description="สร้างฟอร์มแบบครั้งเดียวจบ (เหมือน /setup_apply) — เลือกห้อง+role+รูป แล้วตั้งคำถาม",
    )
    @app_commands.describe(
        channel="ห้องที่จะโพสต์แผงฟอร์ม",
        confirm_channel="ห้องที่ยืนยัน/แสดงข้อมูลที่คนกรอก",
        role="role ที่จะให้ทันทีเมื่อส่งฟอร์ม",
        image="อัปโหลดรูปประกอบแผง (ไม่บังคับ)",
        image_url="หรือใส่ URL รูปภาพ (ไม่บังคับ)",
    )
    async def setup_form(
        interaction: discord.Interaction,
        channel: discord.TextChannel,
        confirm_channel: discord.TextChannel,
        role: discord.Role,
        image: discord.Attachment | None = None,
        image_url: str = "",
    ):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        if not _welcome_manager(interaction):
            return await interaction.response.send_message(
                "❌ ต้องมีสิทธิ์ Manage Server หรือเป็นเจ้าของบอท", ephemeral=True
            )
    
        me = interaction.guild.me or interaction.guild.get_member(bot.user.id)
        if role.is_default() or role.managed:
            return await interaction.response.send_message(
                "❌ ใช้ @everyone หรือ role ของบอท/integration ไม่ได้", ephemeral=True
            )
        if me is None or not me.guild_permissions.manage_roles:
            return await interaction.response.send_message(
                "❌ บอทยังไม่มีสิทธิ์ Manage Roles", ephemeral=True
            )
        if role >= me.top_role:
            return await interaction.response.send_message(
                f"❌ role **{role.name}** อยู่สูงกว่าหรือเท่ากับ role ของบอท",
                ephemeral=True,
            )
        for ch, label in ((channel, "ห้องแผง"), (confirm_channel, "ห้องยืนยัน")):
            perms = ch.permissions_for(me)
            if not (perms.view_channel and perms.send_messages and perms.embed_links):
                return await interaction.response.send_message(
                    f"❌ บอทต้องมีสิทธิ์ใน {label} {ch.mention}", ephemeral=True
                )
    
        resolved_image = ""
        if image is not None:
            image_extensions = (".png", ".jpg", ".jpeg", ".webp", ".gif")
            is_image = (image.content_type or "").lower().startswith(
                "image/"
            ) or image.filename.lower().endswith(image_extensions)
            if not is_image:
                return await interaction.response.send_message(
                    "❌ ไฟล์ที่แนบต้องเป็นภาพ เช่น PNG, JPG, WEBP หรือ GIF",
                    ephemeral=True,
                )
            resolved_image = image.url
        elif image_url and image_url.strip():
            url = image_url.strip()
            if not re.match(r"^https?://", url, re.IGNORECASE):
                return await interaction.response.send_message(
                    "❌ URL รูปต้องขึ้นต้นด้วย http:// หรือ https://", ephemeral=True
                )
            resolved_image = url
    
        await interaction.response.send_modal(
            SetupFormDetailsModal(channel, confirm_channel, role, resolved_image)
        )
    
    
    class FormEditModal(discord.ui.Modal, title="✏️ แก้ไขฟอร์ม"):
        form_title = discord.ui.TextInput(
            label="หัวข้อบนแผง",
            max_length=100,
            required=True,
        )
        form_description = discord.ui.TextInput(
            label="คำอธิบายบนแผง",
            style=discord.TextStyle.paragraph,
            max_length=500,
            required=False,
        )
        button_label_input = discord.ui.TextInput(
            label="ข้อความบนปุ่ม",
            placeholder="เช่น ยืนยันตัวตนตรงนี้นา, click ✅",
            max_length=80,
            required=False,
        )
        image_url_input = discord.ui.TextInput(
            label="URL รูปภาพ (ว่าง = ลบรูป)",
            placeholder="https://...",
            max_length=300,
            required=False,
        )
    
        def __init__(self, form_id: str, data: dict):
            super().__init__()
            self.form_id = form_id
            self.form_title.default = str(data.get("title") or "")[:100]
            self.form_description.default = str(data.get("description") or "")[:500]
            self.button_label_input.default = str(
                data.get("button_label") or "ยืนยันตัวตนตรงนี้นา, click ✅"
            )[:80]
            self.image_url_input.default = str(data.get("image_url") or "")[:300]
    
        async def on_submit(self, interaction: discord.Interaction):
            if not interaction.guild:
                return await interaction.response.send_message(
                    "❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
                )
            guild_key = str(interaction.guild.id)
            raw = CUSTOM_FORMS.get(guild_key, {}).get(self.form_id)
            if not raw:
                return await interaction.response.send_message(
                    "❌ ไม่พบฟอร์มนี้", ephemeral=True
                )
            title = self.form_title.value.strip()
            if not title:
                return await interaction.response.send_message(
                    "❌ หัวข้อห้ามว่าง", ephemeral=True
                )
            img = (self.image_url_input.value or "").strip()
            if img and not re.match(r"^https?://", img, re.IGNORECASE):
                return await interaction.response.send_message(
                    "❌ URL รูปต้องขึ้นต้นด้วย http:// หรือ https://", ephemeral=True
                )
            btn = (self.button_label_input.value or "").strip() or "ยืนยันตัวตนตรงนี้นา, click ✅"
            raw["title"] = title[:256]
            raw["description"] = (self.form_description.value or "").strip()[:2000]
            raw["button_label"] = btn[:80]
            raw["image_url"] = img
            CUSTOM_FORMS[guild_key][self.form_id] = raw
            _save_custom_forms()
            refresh_note = await _refresh_form_panel(interaction.guild, self.form_id)
            await interaction.response.send_message(
                f"✅ แก้ไขฟอร์ม **{raw.get('name', self.form_id)}** แล้ว"
                + (f"\n🔄 {refresh_note}" if refresh_note else ""),
                ephemeral=True,
            )
    
    
    @bot.tree.command(
        name="form_edit",
        description="แก้ไขหัวข้อ / คำอธิบาย / รูปภาพของฟอร์ม (อัปเดตแผงอัตโนมัติ)",
    )
    @app_commands.describe(form="ฟอร์มที่จะแก้ไข")
    async def form_edit(interaction: discord.Interaction, form: str):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        if not _welcome_manager(interaction):
            return await interaction.response.send_message(
                "❌ ต้องมีสิทธิ์ Manage Server หรือเป็นเจ้าของบอท", ephemeral=True
            )
        data = _get_form(interaction.guild.id, form)
        if data is None:
            return await interaction.response.send_message("❌ ไม่พบฟอร์มนี้", ephemeral=True)
        await interaction.response.send_modal(FormEditModal(form, data))
    
    
    @form_edit.autocomplete("form")
    async def form_edit_autocomplete(interaction: discord.Interaction, current: str):
        return await _form_autocomplete(interaction, current)
    
    
    @bot.tree.command(
        name="form_create",
        description="สร้างฟอร์มใหม่ (ใช้ได้หลายกรณี เช่น ตัวละคร / สมัครทีม / อีเวนต์)",
    )
    @app_commands.describe(
        name="ชื่อฟอร์ม เช่น ตัวละคร, สมัครสตาฟ, ลงทะเบียนอีเวนต์",
        title="หัวข้อบนแผง (ไม่ใส่ = ใช้ชื่อฟอร์ม)",
    )
    async def form_create(
        interaction: discord.Interaction,
        name: str,
        title: str = "",
    ):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        if not _welcome_manager(interaction):
            return await interaction.response.send_message(
                "❌ ต้องมีสิทธิ์ Manage Server หรือเป็นเจ้าของบอท", ephemeral=True
            )
    
        name = name.strip()[:80]
        if not name:
            return await interaction.response.send_message("❌ ใส่ชื่อฟอร์มด้วย", ephemeral=True)
    
        guild_key = str(interaction.guild.id)
        forms = CUSTOM_FORMS.setdefault(guild_key, {})
        form_id = _slugify_form_id(name)
        # ensure unique
        base = form_id
        n = 2
        while form_id in forms:
            form_id = f"{base}-{n}"
            n += 1
    
        forms[form_id] = {
            "name": name,
            "title": (title.strip() or f"📋 {name}")[:256],
            "description": "กดปุ่มด้านล่างเพื่อกรอกฟอร์ม — ส่งแล้วระบบอนุมัติอัตโนมัติ",
            "questions": [dict(q) for q in DEFAULT_FORM_QUESTIONS],
            "role_id": None,
            "panel_channel_id": None,
            "panel_message_id": None,
            "confirm_channel_id": None,
        }
        _save_custom_forms()
        try:
            bot.add_view(FormRegisterView(form_id))
        except Exception:
            pass
    
        await interaction.response.send_message(
            f"✅ สร้างฟอร์ม **{name}** แล้ว (`{form_id}`)\n\n"
            f"ขั้นตอนถัดไป:\n"
            f"1. `/form_questions form:{form_id}` ตั้งคำถามเอง\n"
            f"2. `/form_panel form:{form_id}` เลือกห้องแผง + ห้องยืนยัน + role",
            ephemeral=True,
        )
    
    
    @bot.tree.command(
        name="form_questions",
        description="เปลี่ยนคำถามของฟอร์ม (สูงสุด 5 ข้อ ตามข้อจำกัด Discord)",
    )
    @app_commands.describe(form="เลือกฟอร์มที่ต้องการแก้คำถาม")
    async def form_questions(interaction: discord.Interaction, form: str):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        if not _welcome_manager(interaction):
            return await interaction.response.send_message(
                "❌ ต้องมีสิทธิ์ Manage Server หรือเป็นเจ้าของบอท", ephemeral=True
            )
        data = _get_form(interaction.guild.id, form)
        if data is None:
            return await interaction.response.send_message(
                "❌ ไม่พบฟอร์มนี้ ใช้ `/form_list` ดูรายการ หรือ `/form_create` สร้างใหม่",
                ephemeral=True,
            )
        await interaction.response.send_modal(
            FormQuestionsModal(form, data.get("questions"))
        )
    
    
    @form_questions.autocomplete("form")
    async def form_questions_autocomplete(interaction: discord.Interaction, current: str):
        return await _form_autocomplete(interaction, current)
    
    
    @bot.tree.command(
        name="form_panel",
        description="โพสต์แผงฟอร์ม + เลือกห้องยืนยัน + role + รูปภาพประกอบ (อนุมัติอัตโนมัติ)",
    )
    @app_commands.describe(
        form="ฟอร์มที่จะโพสต์",
        channel="ห้องที่สมาชิกกดกรอกฟอร์ม",
        confirm_channel="ห้องที่ยืนยัน/แสดงข้อมูลที่คนกรอกมา",
        role="role ที่จะให้ทันทีเมื่อส่งฟอร์ม",
        image="อัปโหลดรูปประกอบแผง (ไม่บังคับ)",
        image_url="หรือใส่ URL รูปภาพแทน (ไม่บังคับ)",
    )
    async def form_panel(
        interaction: discord.Interaction,
        form: str,
        channel: discord.TextChannel,
        confirm_channel: discord.TextChannel,
        role: discord.Role,
        image: discord.Attachment | None = None,
        image_url: str = "",
    ):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        if not _welcome_manager(interaction):
            return await interaction.response.send_message(
                "❌ ต้องมีสิทธิ์ Manage Server หรือเป็นเจ้าของบอท", ephemeral=True
            )
    
        data = _get_form(interaction.guild.id, form)
        if data is None:
            return await interaction.response.send_message(
                "❌ ไม่พบฟอร์มนี้ ใช้ `/form_create` สร้างก่อน", ephemeral=True
            )
    
        me = interaction.guild.me or interaction.guild.get_member(bot.user.id)
        if role.is_default() or role.managed:
            return await interaction.response.send_message(
                "❌ ใช้ @everyone หรือ role ของบอท/integration ไม่ได้", ephemeral=True
            )
        if me is None or not me.guild_permissions.manage_roles:
            return await interaction.response.send_message(
                "❌ บอทยังไม่มีสิทธิ์ Manage Roles", ephemeral=True
            )
        if role >= me.top_role:
            return await interaction.response.send_message(
                f"❌ role **{role.name}** อยู่สูงกว่าหรือเท่ากับ role ของบอท",
                ephemeral=True,
            )
        for ch, label in ((channel, "ห้องแผง"), (confirm_channel, "ห้องยืนยัน")):
            perms = ch.permissions_for(me)
            if not (perms.view_channel and perms.send_messages and perms.embed_links):
                return await interaction.response.send_message(
                    f"❌ บอทต้องมีสิทธิ์ใน {label} {ch.mention}", ephemeral=True
                )
    
        # resolve image (attachment wins over URL)
        resolved_image = ""
        if image is not None:
            image_extensions = (".png", ".jpg", ".jpeg", ".webp", ".gif")
            is_image = (image.content_type or "").lower().startswith(
                "image/"
            ) or image.filename.lower().endswith(image_extensions)
            if not is_image:
                return await interaction.response.send_message(
                    "❌ ไฟล์ที่แนบต้องเป็นภาพ เช่น PNG, JPG, WEBP หรือ GIF",
                    ephemeral=True,
                )
            resolved_image = image.url
        elif image_url and image_url.strip():
            url = image_url.strip()
            if not re.match(r"^https?://", url, re.IGNORECASE):
                return await interaction.response.send_message(
                    "❌ URL รูปต้องขึ้นต้นด้วย http:// หรือ https://", ephemeral=True
                )
            resolved_image = url
        else:
            # keep previously saved image if any
            resolved_image = str(data.get("image_url") or "").strip()
    
        guild_key = str(interaction.guild.id)
        raw = CUSTOM_FORMS.setdefault(guild_key, {}).setdefault(form, {})
    
        # delete old panel
        old_msg_id = raw.get("panel_message_id")
        old_ch_id = raw.get("panel_channel_id")
        if old_msg_id and old_ch_id:
            try:
                old_ch = interaction.guild.get_channel(int(old_ch_id))
                if old_ch:
                    await (await old_ch.fetch_message(int(old_msg_id))).delete()
            except Exception:
                pass
    
        # persist image + role channels into working data for embed builder
        data["image_url"] = resolved_image
        data["role_id"] = role.id
        data["confirm_channel_id"] = confirm_channel.id
        panel_embed = _build_panel_embed(data, role, confirm_channel)
    
        view = FormRegisterView(form, button_label=data.get("button_label"))
        try:
            bot.add_view(view)
            msg = await channel.send(embed=panel_embed, view=view)
        except discord.Forbidden:
            return await interaction.response.send_message(
                f"❌ ส่งข้อความใน {channel.mention} ไม่ได้", ephemeral=True
            )
        except discord.HTTPException as exc:
            return await interaction.response.send_message(
                f"❌ ส่งแผงไม่สำเร็จ: {exc}", ephemeral=True
            )
    
        questions = data["questions"]
        raw.update(
            {
                "name": data["name"],
                "title": data["title"],
                "description": data["description"],
                "questions": questions,
                "image_url": resolved_image,
                "role_id": role.id,
                "panel_channel_id": channel.id,
                "panel_message_id": msg.id,
                "confirm_channel_id": confirm_channel.id,
            }
        )
        CUSTOM_FORMS[guild_key][form] = raw
        _save_custom_forms()
    
        img_note = (
            "มีรูปประกอบแล้ว" if resolved_image else "ยังไม่มีรูป (ใส่ได้ตอนโพสต์หรือใช้ `/form_edit`)"
        )
        await interaction.response.send_message(
            f"✅ โพสต์แผงฟอร์ม **{data['name']}** แล้ว\n"
            f"📌 แผง: {channel.mention}\n"
            f"📋 ห้องยืนยัน: {confirm_channel.mention}\n"
            f"🏷️ Role: **{role.name}**\n"
            f"🖼️ {img_note}\n"
            f"📝 คำถาม {len(questions)} ข้อ — เปลี่ยนได้ด้วย `/form_questions`\n"
            f"🎨 แก้หัวข้อ/คำอธิบาย/รูป → `/form_edit`",
            ephemeral=True,
        )
    
    
    @form_panel.autocomplete("form")
    async def form_panel_autocomplete(interaction: discord.Interaction, current: str):
        return await _form_autocomplete(interaction, current)
    
    
    @bot.tree.command(name="form_list", description="ดูรายการฟอร์มทั้งหมดในเซิร์ฟเวอร์")
    async def form_list(interaction: discord.Interaction):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        forms = _list_forms(interaction.guild.id)
        if not forms:
            return await interaction.response.send_message(
                "ℹ️ ยังไม่มีฟอร์ม ใช้ `/form_create` เพื่อสร้าง", ephemeral=True
            )
        lines = []
        for fid, data in forms:
            qn = len(data.get("questions") or [])
            role_id = data.get("role_id")
            role = interaction.guild.get_role(int(role_id)) if role_id else None
            conf = data.get("confirm_channel_id")
            conf_ch = interaction.guild.get_channel(int(conf)) if conf else None
            lines.append(
                f"• **{data.get('name')}** (`{fid}`) — {qn} คำถาม"
                + (f" | role: {role.mention}" if role else " | ยังไม่ตั้ง role")
                + (f" | ยืนยัน: {conf_ch.mention}" if conf_ch else "")
            )
        await interaction.response.send_message(
            "**📋 รายการฟอร์ม**\n" + "\n".join(lines), ephemeral=True
        )
    
    
    @bot.tree.command(name="form_delete", description="ลบฟอร์มและแผงของมัน")
    @app_commands.describe(form="ฟอร์มที่จะลบ")
    async def form_delete(interaction: discord.Interaction, form: str):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        if not _welcome_manager(interaction):
            return await interaction.response.send_message(
                "❌ ต้องมีสิทธิ์ Manage Server หรือเป็นเจ้าของบอท", ephemeral=True
            )
        guild_key = str(interaction.guild.id)
        forms = CUSTOM_FORMS.get(guild_key, {})
        raw = forms.pop(form, None)
        if raw is None:
            return await interaction.response.send_message("❌ ไม่พบฟอร์มนี้", ephemeral=True)
        _save_custom_forms()
        msg_id, ch_id = raw.get("panel_message_id"), raw.get("panel_channel_id")
        if msg_id and ch_id:
            try:
                ch = interaction.guild.get_channel(int(ch_id))
                if ch:
                    await (await ch.fetch_message(int(msg_id))).delete()
            except Exception:
                pass
        await interaction.response.send_message(
            f"✅ ลบฟอร์ม **{raw.get('name', form)}** แล้ว", ephemeral=True
        )
    
    
    @form_delete.autocomplete("form")
    async def form_delete_autocomplete(interaction: discord.Interaction, current: str):
        return await _form_autocomplete(interaction, current)
    
    
    # ----- Back-compat shortcuts for character form -----
    @bot.tree.command(
        name="setcharacter_questions",
        description="[ทางลัด] เปลี่ยนคำถามฟอร์มตัวละคร — เทียบเท่า /form_questions",
    )
    async def setcharacter_questions(interaction: discord.Interaction):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        if not _welcome_manager(interaction):
            return await interaction.response.send_message(
                "❌ ต้องมีสิทธิ์ Manage Server หรือเป็นเจ้าของบอท", ephemeral=True
            )
        guild_key = str(interaction.guild.id)
        forms = CUSTOM_FORMS.setdefault(guild_key, {})
        if "character" not in forms:
            forms["character"] = {
                "name": "แนะนำตัว",
                "title": "แนะนำตัวหน่อยย",
                "description": "กดปุ่มด้านล่างเพื่อกรอกฟอร์ม ",
                "questions": [
    
                    {
                        "label": "อธิบายตัวเอง",
                        "placeholder": "เช่น เป็นเกย์จากกัมพูชา",
                        "required": False,
                        "paragraph": True,
                    },
                ],
            }
            _save_custom_forms()
            try:
                bot.add_view(FormRegisterView("character"))
            except Exception:
                pass
        data = _get_form(interaction.guild.id, "character")
        await interaction.response.send_modal(
            FormQuestionsModal("character", data.get("questions") if data else None)
        )
    
    
    @bot.tree.command(
        name="setcharacter",
        description="เปิดฟอร์มตัวละคร (ใช้เองได้ทุกคน)",
    )
    async def setcharacter(interaction: discord.Interaction):
        view = discord.ui.View(timeout=600)
    
        async def _open(inter: discord.Interaction):
            pending_character.add(inter.user.id)
            gid = inter.guild.id if inter.guild else None
            # ensure character form exists
            if gid and _get_form(gid, "character") is None:
                CUSTOM_FORMS.setdefault(str(gid), {})["character"] = {
                    "name": "ชื่อของคุณ",
                    "title": "อธิบายเป็น",
                    "questions": [
                        {
                            "label": "ชื่อตัวละคร",
                            "placeholder": "ใส่ชื่อตัวละคร...",
                            "required": True,
                            "paragraph": False,
                        },
                        {
                            "label": "คำอธิบาย",
                            "placeholder": "รายละเอียด...",
                            "required": False,
                            "paragraph": True,
                        },
                    ],
                }
                _save_custom_forms()
            await inter.response.send_modal(_build_form_modal(gid, "character"))
    
        btn = discord.ui.Button(label="กรอกฟอร์ม", style=discord.ButtonStyle.primary)
        btn.callback = _open
        view.add_item(btn)
        await interaction.response.send_message(
            embed=discord.Embed(
                title="ลงทะเบียน",
                description="กดปุ่มเพื่อกรอกฟอร์ม (อนุมัติอัตโนมัติ)",
                color=discord.Color.blurple(),
            ),
            view=view,
            ephemeral=True,
        )
    
    
    # ----- /from_member : ต้อนรับ/ลงทะเบียนสมาชิก (แทน /setcharacter_role) -----
    # เหมือน /setup_apply — คิดข้อความได้อิสระ, ส่งฟอร์มแล้วได้ role ทันที
    class FromMemberDetailsModal(discord.ui.Modal, title="👋 ตั้งค่าฟอร์มต้อนรับสมาชิก"):
        """Modal ให้แอดมินเขียนหัวข้อ / คำอธิบาย / คำถาม / ปุ่ม เองได้เต็มที่"""
    
        form_title = discord.ui.TextInput(
            label="หัวข้อบนแผง (title)",
            placeholder="เช่น แนะนำตัวกันด้วยค่ายน 🎉 introduce yourself",
            max_length=100,
            required=True,
            default="แนะนำตัวกันด้วยค่ายน 🎉 introduce yourself",
        )
        form_description = discord.ui.TextInput(
            label="ข้อความบนแผง (ว่างได้ — จะโชว์แค่หัวข้อ+รูป+ปุ่ม)",
            placeholder="เขียนอะไรก็ได้ หรือเว้นว่างให้แผงดูสะอาด",
            style=discord.TextStyle.paragraph,
            max_length=500,
            required=False,
            default="",
        )
        button_label = discord.ui.TextInput(
            label="ข้อความบนปุ่ม",
            placeholder="เช่น ยืนยันตัวตนตรงนี้นา, click ✅",
            max_length=80,
            required=False,
            default="ยืนยันตัวตนตรงนี้นา, click ✅",
        )
        questions_raw = discord.ui.TextInput(
            label="คำถาม (1 บรรทัด = 1 ข้อ, สูงสุด 5)",
            placeholder="ชื่ออะไรคับ, Are your Nick name?\nอายุเท่าไหร่คับ, How old are you?",
            style=discord.TextStyle.paragraph,
            max_length=500,
            required=True,
            default=(
                "ชื่ออะไรคับ, Are your Nick name?\n"
                "อายุเท่าไหร่คับ, How old are you?\n"
                "ชอบอะไรเป็นพิเศษ, what do you like?\n"
                "ชอบทำอะไรเวลาว่าง, What your free time?\n"
                "เพศอะไรคับ, What Gender?"
            ),
        )
    
        def __init__(
            self,
            channel: discord.TextChannel,
            confirm_channel: discord.TextChannel,
            role: discord.Role,
            image_url: str = "",
        ):
            super().__init__()
            self.channel = channel
            self.confirm_channel = confirm_channel
            self.role = role
            self.image_url = image_url
    
        async def on_submit(self, interaction: discord.Interaction):
            await interaction.response.defer(ephemeral=True)
            if not interaction.guild:
                return await interaction.followup.send(
                    "❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
                )
    
            title = (self.form_title.value or "").strip() or "แนะนำตัวกันด้วยค่ายน 🎉"
            description = (self.form_description.value or "").strip()
            btn_label = (self.button_label.value or "").strip() or "ยืนยันตัวตนตรงนี้นา, click ✅"
            q_lines = [
                ln.strip()
                for ln in (self.questions_raw.value or "").splitlines()
                if ln.strip()
            ][:5]
            if not q_lines:
                return await interaction.followup.send(
                    "❌ ต้องมีอย่างน้อย 1 คำถาม", ephemeral=True
                )
    
            # Default placeholders matching the screenshot modal
            default_placeholders = [
                "ใส่ชื่อของคุณ, tell me Nick name",
                "ใส่อายุของคุณ, tell age",
                "ใส่ความชอบของคุณ, what is you like",
                "ใส่สิ่งที่ชอบทำ, your free time",
                "ใส่เพศของคุณ, your Gender",
            ]
            questions = []
            for i, label in enumerate(q_lines):
                questions.append(
                    {
                        "label": label[:45],
                        "placeholder": default_placeholders[i]
                        if i < len(default_placeholders)
                        else "พิมพ์คำตอบ...",
                        "required": True,
                        "paragraph": False,
                    }
                )
    
            form_id = "member"  # fixed id สำหรับฟอร์มต้อนรับสมาชิก
            guild_key = str(interaction.guild.id)
            forms = CUSTOM_FORMS.setdefault(guild_key, {})
    
            # ลบแผงเก่าถ้ามี
            old = forms.get(form_id) or {}
            old_msg_id = old.get("panel_message_id")
            old_ch_id = old.get("panel_channel_id")
            if old_msg_id and old_ch_id:
                try:
                    old_ch = interaction.guild.get_channel(int(old_ch_id))
                    if old_ch:
                        await (await old_ch.fetch_message(int(old_msg_id))).delete()
                except Exception:
                    pass
    
            forms[form_id] = {
                "name": "ต้อนรับสมาชิก",
                "title": title[:256],
                "description": description[:2000],
                "questions": questions,
                "role_id": self.role.id,
                "confirm_channel_id": self.confirm_channel.id,
                "panel_channel_id": self.channel.id,
                "panel_message_id": None,
                "image_url": self.image_url or "",
                "button_label": btn_label[:80],
                "free_text": True,  # แผงสะอาด — โชว์ข้อความที่เขียนเองเท่านั้น
            }
    
            data = _get_form(interaction.guild.id, form_id)
            embed = _build_panel_embed(data, self.role, self.confirm_channel)
            view = FormRegisterView(form_id, button_label=btn_label)
    
            try:
                bot.add_view(view)
                msg = await self.channel.send(embed=embed, view=view)
            except discord.Forbidden:
                forms.pop(form_id, None)
                return await interaction.followup.send(
                    f"❌ ส่งแผงใน {self.channel.mention} ไม่ได้", ephemeral=True
                )
            except discord.HTTPException as exc:
                forms.pop(form_id, None)
                return await interaction.followup.send(
                    f"❌ ส่งแผงไม่สำเร็จ: {exc}", ephemeral=True
                )
    
            forms[form_id]["panel_message_id"] = msg.id
            _save_custom_forms()
    
            q_preview = "\n".join(f"{i + 1}. {q['label']}" for i, q in enumerate(questions))
            await interaction.followup.send(
                f"✅ ตั้งแผงต้อนรับสมาชิกแล้ว (สมัครแล้วได้ role ทันที)\n"
                f"📌 แผง: {self.channel.mention}\n"
                f"📋 ห้องแจ้งเมื่อมีคนสมัคร: {self.confirm_channel.mention}\n"
                f"🏷️ Role ที่ได้ทันที: **{self.role.name}**\n"
                f"🖼️ รูป: {'มี' if self.image_url else 'ไม่มี'}\n"
                f"🔘 ปุ่ม: `{btn_label}`\n"
                f"📝 คำถาม:\n{q_preview}\n\n"
                f"แก้ทีหลัง: `/form_questions form:member` หรือ `/form_edit form:member`",
                ephemeral=True,
            )
    
    
    @bot.tree.command(
        name="from_member",
        description="ตั้งแผงต้อนรับ/ลงทะเบียนสมาชิก — คิดข้อความได้อิสระ แบบ /setup_apply, ส่งแล้วได้ role ทันที",
    )
    @app_commands.describe(
        channel="ห้องที่จะโพสต์แผงให้สมาชิกกดกรอก",
        confirm_channel="ห้องที่จะแจ้งว่าใครสมัครแล้ว (พร้อมคำตอบ)",
        role="role ที่ให้ทันทีเมื่อส่งฟอร์ม (ไม่ต้องรออนุมัติ)",
        image="อัปโหลดรูปประกอบแผง (ไม่บังคับ)",
        image_url="หรือใส่ URL รูปภาพแทน (ไม่บังคับ)",
    )
    async def from_member(
        interaction: discord.Interaction,
        channel: discord.TextChannel,
        confirm_channel: discord.TextChannel,
        role: discord.Role,
        image: discord.Attachment | None = None,
        image_url: str = "",
    ):
        """ฟอร์มต้อนรับสมาชิก — เขียนข้อความ/คำถาม/ปุ่มได้อิสระ, auto-role ทันที"""
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        if not _welcome_manager(interaction):
            return await interaction.response.send_message(
                "❌ ต้องมีสิทธิ์ Manage Server หรือเป็นเจ้าของบอท", ephemeral=True
            )
    
        me = interaction.guild.me or interaction.guild.get_member(bot.user.id)
        if role.is_default() or role.managed:
            return await interaction.response.send_message(
                "❌ ใช้ @everyone หรือ role ของบอท/integration ไม่ได้", ephemeral=True
            )
        if me is None or not me.guild_permissions.manage_roles:
            return await interaction.response.send_message(
                "❌ บอทยังไม่มีสิทธิ์ Manage Roles", ephemeral=True
            )
        if role >= me.top_role:
            return await interaction.response.send_message(
                f"❌ role **{role.name}** อยู่สูงกว่าหรือเท่ากับ role ของบอท",
                ephemeral=True,
            )
        for ch, label in ((channel, "ห้องแผง"), (confirm_channel, "ห้องยืนยัน/แจ้งสมัคร")):
            perms = ch.permissions_for(me)
            if not (perms.view_channel and perms.send_messages and perms.embed_links):
                return await interaction.response.send_message(
                    f"❌ บอทต้องมีสิทธิ์ใน {label} {ch.mention}", ephemeral=True
                )
    
        resolved_image = ""
        if image is not None:
            image_extensions = (".png", ".jpg", ".jpeg", ".webp", ".gif")
            is_image = (image.content_type or "").lower().startswith(
                "image/"
            ) or image.filename.lower().endswith(image_extensions)
            if not is_image:
                return await interaction.response.send_message(
                    "❌ ไฟล์ที่แนบต้องเป็นภาพ เช่น PNG, JPG, WEBP หรือ GIF",
                    ephemeral=True,
                )
            resolved_image = image.url
        elif image_url and image_url.strip():
            url = image_url.strip()
            if not re.match(r"^https?://", url, re.IGNORECASE):
                return await interaction.response.send_message(
                    "❌ URL รูปต้องขึ้นต้นด้วย http:// หรือ https://", ephemeral=True
                )
            resolved_image = url
    
        await interaction.response.send_modal(
            FromMemberDetailsModal(channel, confirm_channel, role, resolved_image)
        )
    
    
    # เก็บชื่อเก่าไว้เป็น alias (redirect ไป /from_member)
    @bot.tree.command(
        name="setcharacter_role",
        description="[เก่า] ใช้ /from_member แทน — ตั้งแผงลงทะเบียนสมาชิกได้ role ทันที",
    )
    @app_commands.describe(
        channel="ห้องที่จะโพสต์แผงให้สมาชิกกดกรอก",
        confirm_channel="ห้องที่จะแจ้งว่าใครสมัครแล้ว (พร้อมคำตอบ)",
        role="role ที่ให้ทันทีเมื่อส่งฟอร์ม (ไม่ต้องรออนุมัติ)",
        image="อัปโหลดรูปประกอบแผง (ไม่บังคับ)",
        image_url="หรือใส่ URL รูปภาพแทน (ไม่บังคับ)",
    )
    async def setcharacter_role_alias(
        interaction: discord.Interaction,
        channel: discord.TextChannel,
        confirm_channel: discord.TextChannel,
        role: discord.Role,
        image: discord.Attachment | None = None,
        image_url: str = "",
    ):
        """Alias ไปยัง /from_member เพื่อไม่ให้คำสั่งเก่าพัง"""
        await from_member.callback(
            interaction, channel, confirm_channel, role, image, image_url
        )
    
    
    @bot.tree.command(
        name="removecharacter_panel",
        description="[ทางลัด] ลบแผงฟอร์มตัวละคร",
    )
    async def removecharacter_panel(interaction: discord.Interaction):
        if not interaction.guild:
            return await interaction.response.send_message(
                "❌ ใช้ได้เฉพาะในเซิร์ฟเวอร์", ephemeral=True
            )
        if not _welcome_manager(interaction):
            return await interaction.response.send_message(
                "❌ ต้องมีสิทธิ์ Manage Server หรือเป็นเจ้าของบอท", ephemeral=True
            )
        guild_key = str(interaction.guild.id)
        forms = CUSTOM_FORMS.get(guild_key, {})
        raw = forms.pop("character", None)
        if raw is None:
            return await interaction.response.send_message(
                "❌ ยังไม่มีแผงฟอร์มตัวละคร", ephemeral=True
            )
        _save_custom_forms()
        msg_id, ch_id = raw.get("panel_message_id"), raw.get("panel_channel_id")
        if msg_id and ch_id:
            try:
                ch = interaction.guild.get_channel(int(ch_id))
                if ch:
                    await (await ch.fetch_message(int(msg_id))).delete()
            except Exception:
                pass
        await interaction.response.send_message("✅ ลบแผงฟอร์มตัวละครแล้ว", ephemeral=True)
    
    
    
    # The startup hook in main.py registers persistent form views after setup.
    shared_namespace['FormRegisterView'] = FormRegisterView
    shared_namespace['CharacterRegisterView'] = CharacterRegisterView
