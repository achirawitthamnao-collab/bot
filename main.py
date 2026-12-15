import discord
from discord.ext import commands, tasks
from discord import app_commands
import os
import csv
import time
import re
import random
import json
import asyncio
import aiohttp
import html as html_lib
import io
from dotenv import load_dotenv
load_dotenv()
from datetime import datetime, timedelta, timezone, time as dtime
from groq import Groq
from bot_persistence import load_document, save_document
from command_sync import ApplicationCommandSync
try:
    from keep_alive import keep_alive, set_readiness_check
except ImportError:
    def keep_alive():
        """No-op when keep_alive.py is not present (e.g. not running on Replit)."""
        pass

    def set_readiness_check(check):
        """No-op when the optional health server is unavailable."""
        pass
keep_alive()

try:
    import apply_system
except ImportError:
    apply_system = None  # optional — bot still runs without apply_system
from PIL import Image, ImageDraw, ImageFont, ImageOps

load_dotenv()

# ===== PERSISTENT CONFIG =====
CONFIG_FILE = "bot_config.json"


def load_config() -> dict:
    return load_document("bot_config", CONFIG_FILE, {})


def save_config(cfg: dict) -> None:
    save_document("bot_config", cfg)


_cfg = load_config()

from scam_image_guard import scan_message
from ai_text_utils import (
    _extract_code_blocks, _strip_code_blocks, _smart_split,
    _extract_json_php, _fence_lang_for,
)
from voice_tracking import (
    voice_time_data, active_voice_sessions, add_voice_time, format_duration,
)
from moderation_utils import (
    normalize, contains_bad_word, detect_reply_lang, log_violation,
    is_spam_exempt, check_spam,
)
from role_profile_render import (
    _profile_font, _profile_text, _render_role_profile_images,
)

# ===== CONFIG =====
# Bot owners are configured through OWNER_IDS (comma-separated) or OWNER_ID.
# Keep the original owner as a safe fallback so a missing Render variable
# never locks the bot owner out of the bot.
_DEFAULT_OWNER_ID = "1418784476196110359"
_raw_owner_ids = os.getenv("OWNER_IDS") or os.getenv("OWNER_ID") or _DEFAULT_OWNER_ID
OWNER_IDS: list[int] = []
for _owner_id in _raw_owner_ids.split(","):
    try:
        _parsed_owner_id = int(_owner_id.strip())
        if _parsed_owner_id > 0 and _parsed_owner_id not in OWNER_IDS:
            OWNER_IDS.append(_parsed_owner_id)
    except ValueError:
        print(f"⚠️ Ignoring invalid owner ID: {_owner_id!r}")
if not OWNER_IDS:
    OWNER_IDS = [int(_DEFAULT_OWNER_ID)]
SYSTEM_ENABLED = True
LOG_CHANNEL_ID: int | None = _cfg.get("log_channel_id")

# AI_CHANNELS: { channel_id: "th" | "en" | "study" }
_ai_channels_cfg = _cfg.get("ai_channels")
if _ai_channels_cfg is not None:
    AI_CHANNELS: dict[int, str] = {int(k): v for k, v in _ai_channels_cfg.items()}
else:
    _legacy_ai_channel = _cfg.get("ai_channel_id")
    AI_CHANNELS: dict[int, str] = (
        {_legacy_ai_channel: "en"} if _legacy_ai_channel else {}
    )

# Welcome cards are stored per guild so each server can have its own channel
# and visual style. Values are edited through the /welcome_setup modal.
WELCOME_CONFIGS: dict[str, dict] = _cfg.get("welcome", {})

# Leave (goodbye) cards — mirror of welcome, configured via /leave_setup.
LEAVE_CONFIGS: dict[str, dict] = _cfg.get("leave", {})


# FEATURE: multi-purpose custom forms (หลายฟอร์มต่อเซิร์ฟเวอร์)
# CUSTOM_FORMS[guild_id][form_id] = {
#   name, title, description, questions[],
#   role_id, panel_channel_id, panel_message_id, confirm_channel_id
# }
# Discord modals = max 5 questions per form.
CUSTOM_FORMS: dict[str, dict[str, dict]] = {}
_raw_forms = _cfg.get("custom_forms") or {}
for _gid, _forms in _raw_forms.items():
    if isinstance(_forms, dict):
        CUSTOM_FORMS[str(_gid)] = {str(fid): fdata for fid, fdata in _forms.items()}

# Migrate legacy single character form → form id "character" if present
_legacy_cf = _cfg.get("character_forms") or {}
for _gid, _fdata in _legacy_cf.items():
    gkey = str(_gid)
    CUSTOM_FORMS.setdefault(gkey, {})
    if "character" not in CUSTOM_FORMS[gkey] and isinstance(_fdata, dict):
        migrated = dict(_fdata)
        migrated.setdefault("name", "แนะนำตัว")

        CUSTOM_FORMS[gkey]["character"] = migrated

DEFAULT_FORM_QUESTIONS = [
    {
        "label": "ชื่อ / หัวข้อ",
        "placeholder": "พิมพ์คำตอบ...",
        "required": True,
        "paragraph": False,
    },
    {
        "label": "รายละเอียด",
        "placeholder": "พิมพ์รายละเอียดเพิ่มเติม...",
        "required": False,
        "paragraph": True,
    },
]

# legacy aliases used by older helpers
CHARACTER_ROLES: dict[str, int] = {
    str(k): int(v) for k, v in _cfg.get("character_roles", {}).items()
}
CHARACTER_PANELS: dict[str, dict] = {
    str(k): v for k, v in _cfg.get("character_panels", {}).items()
}

ai_history = {}

TOKEN = os.getenv("DISCORD_BOT_TOKEN") or os.getenv("DISCORD_TOKEN")
groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

GROQ_API_KEY_EN = os.getenv("GROQ_API_KEY_EN") or os.getenv("GROQ_API_KEY")
groq_client_en = Groq(api_key=GROQ_API_KEY_EN)

GROQ_API_KEY_STUDY = os.getenv("GROQ_API_KEY_STUDY") or os.getenv("GROQ_API_KEY")
groq_client_study = Groq(api_key=GROQ_API_KEY_STUDY)
GROQ_MODEL = "openai/gpt-oss-20b"

# ===== CHARACTER DATA =====
CHARACTERS_FILE = "characters.json"
pending_character: set = set()


def load_characters() -> dict:
    return load_document("characters", CHARACTERS_FILE, {})


def save_characters(data: dict):
    save_document("characters", data)


characters_data: dict = load_characters()
ROLE_PROFILES_FILE = "role_profiles.json"
role_profiles_data: dict = load_document("role_profiles", ROLE_PROFILES_FILE, {})

ROLE_BACKUPS: dict = load_document("role_backups", "role_backups.json", {})


def _save_role_backups() -> None:
    save_document("role_backups", ROLE_BACKUPS)


def get_character_name(user_id: int, fallback_name: str) -> str:
    """Return the character name a user registered via /setcharacter, falling
    back to their Discord display name if they never registered one.

    BUGFIX: characters_data was being loaded/saved by CharacterModal but the
    AI chat handler in on_message ignored it completely and always used
    message.author.display_name instead, so the whole character-registration
    feature had no effect on anything. This helper is now actually used
    wherever the "character name" is needed.
    """
    entry = characters_data.get(str(user_id))
    if entry and entry.get("character_name"):
        return entry["character_name"]
    return fallback_name


# ===== CUSTOM FORMS HELPERS =====
def _save_custom_forms():
    cfg = load_config()
    cfg["custom_forms"] = CUSTOM_FORMS
    # keep legacy character_* keys in sync for the default "character" form
    char_roles = {}
    char_panels = {}
    for gid, forms in CUSTOM_FORMS.items():
        f = forms.get("character") or (
            next(iter(forms.values()), None) if forms else None
        )
        if not f:
            continue
        if f.get("role_id"):
            char_roles[gid] = int(f["role_id"])
        char_panels[gid] = {
            "channel_id": f.get("panel_channel_id"),
            "message_id": f.get("panel_message_id"),
            "role_id": f.get("role_id"),
        }
    cfg["character_roles"] = char_roles
    cfg["character_panels"] = char_panels
    CHARACTER_ROLES.clear()
    CHARACTER_ROLES.update(char_roles)
    CHARACTER_PANELS.clear()
    CHARACTER_PANELS.update(char_panels)
    save_config(cfg)


def _save_character_forms():
    _save_custom_forms()


def _save_character_roles():
    _save_custom_forms()


def _sanitize_questions(questions) -> list[dict]:
    clean = []
    for q in (questions or [])[:5]:
        label = str(q.get("label") or "").strip()
        if not label:
            continue
        clean.append(
            {
                "label": label[:45],
                "placeholder": str(q.get("placeholder") or "พิมพ์คำตอบ...")[:100],
                "required": bool(q.get("required", True)),
                "paragraph": bool(q.get("paragraph", False)),
            }
        )
    return clean or [dict(q) for q in DEFAULT_FORM_QUESTIONS]


def _get_form(guild_id: int | str, form_id: str) -> dict | None:
    forms = CUSTOM_FORMS.get(str(guild_id), {})
    raw = forms.get(str(form_id))
    if not raw:
        return None
    data = dict(raw)
    data["form_id"] = str(form_id)
    data["questions"] = _sanitize_questions(data.get("questions"))
    data["name"] = str(data.get("name") or form_id)[:80]
    data["title"] = str(data.get("title") or f"📋 {data['name']}")[:256]
    data["description"] = str(
        data.get("description") or "กดปุ่มด้านล่างเพื่อกรอกฟอร์ม"
    )[:2000]
    data["button_label"] = str(
        data.get("button_label") or "ยืนยันตัวตนตรงนี้นา, click ✅"
    )[:80]
    return data


def _guild_form(guild_id: int | str) -> dict:
    """Back-compat: return the 'character' form or the first form."""
    forms = CUSTOM_FORMS.get(str(guild_id), {})
    if "character" in forms:
        return _get_form(guild_id, "character") or {}
    if forms:
        fid = next(iter(forms))
        return _get_form(guild_id, fid) or {}
    return {
        "form_id": "character",
        "name": "แนะนำตัว",
        "title": "แนะนำตัวคุณ",
        "description": "พร้อมส่งมั้ยย",
        "questions": [dict(q) for q in DEFAULT_FORM_QUESTIONS],
        "role_id": CHARACTER_ROLES.get(str(guild_id)),
        "panel_channel_id": None,
        "panel_message_id": None,
        "confirm_channel_id": None,
    }


def _list_forms(guild_id: int | str) -> list[tuple[str, dict]]:
    forms = CUSTOM_FORMS.get(str(guild_id), {})
    result = []
    for fid in forms:
        data = _get_form(guild_id, fid)
        if data:
            result.append((fid, data))
    return result


def _slugify_form_id(name: str) -> str:
    import re as _re

    base = _re.sub(r"\s+", "-", (name or "").strip().lower())
    base = _re.sub(r"[^a-z0-9\u0e00-\u0e7f_-]", "", base)[:40]
    return base or f"form-{int(time.time()) % 100000}"


def _panel_image_url(data: dict) -> str:
    url = str(data.get("image_url") or "").strip()
    if url and url.lower().startswith(("http://", "https://")):
        return url
    return ""


def _build_panel_embed(
    data: dict,
    role: discord.Role | None = None,
    confirm_channel: discord.abc.GuildChannel | None = None,
) -> discord.Embed:
    """Build the public panel embed.

    If the form has a free-written description (like /setup_apply style),
    show that as the main body. Questions / role lines are only appended
    when `show_details` is true (default for admin-created panels that
    didn't override the description).
    """
    questions = data.get("questions") or []
    q_preview = "\n".join(f"• {q['label']}" for q in questions) or "• (ยังไม่มีคำถาม)"
    role_line = (
        f"📌 ส่งฟอร์มแล้วจะได้ {role.mention} **ทันที**\n"
        if role is not None
        else "📌 ส่งฟอร์มแล้วระบบอนุมัติอัตโนมัติ\n"
    )
    confirm_line = (
        f"📋 ข้อมูลที่กรอกจะถูกส่งไปที่ {confirm_channel.mention}\n"
        if confirm_channel is not None
        else ""
    )
    # Free-text mode: user wrote a custom description → keep panel clean
    # (matches the welcome-style card in the screenshot).
    free_text = bool(data.get("free_text"))
    desc = (data.get("description") or "").strip()
    if free_text:
        body = desc
    else:
        body = (
            f"{desc}\n\n"
            f"**คำถามในฟอร์ม:**\n{q_preview}\n\n"
            f"{role_line}"
            f"{confirm_line}"
            "✅ อนุมัติอัตโนมัติ 100% — ไม่มีปุ่มยืนยัน/ปฏิเสธ"
        )
    embed = discord.Embed(
        title=str(data.get("title") or "📋 ฟอร์ม")[:256],
        description=body[:4096] if body else None,
        color=discord.Color.blurple(),
    )
    image_url = _panel_image_url(data)
    if image_url:
        embed.set_image(url=image_url)
    embed.set_footer(
        text=f"ฟอร์ม: {data.get('name') or data.get('form_id')} • แก้ด้วย /form_edit หรือ /form_questions"
    )
    return embed


async def _refresh_form_panel(guild: discord.Guild, form_id: str) -> str:
    """Re-edit the existing panel message after questions/style change."""
    data = _get_form(guild.id, form_id)
    if not data:
        return ""
    msg_id = data.get("panel_message_id")
    ch_id = data.get("panel_channel_id")
    if not msg_id or not ch_id:
        return ""
    ch = guild.get_channel(int(ch_id))
    if ch is None:
        return ""
    role = guild.get_role(int(data["role_id"])) if data.get("role_id") else None
    conf = (
        guild.get_channel(int(data["confirm_channel_id"]))
        if data.get("confirm_channel_id")
        else None
    )
    try:
        msg = await ch.fetch_message(int(msg_id))
        embed = _build_panel_embed(data, role, conf)
        view = FormRegisterView(form_id, button_label=data.get("button_label"))
        await msg.edit(embed=embed, view=view)
        return f"อัปเดตแผงใน {ch.mention} แล้ว"
    except Exception as exc:
        print(f"refresh form panel failed: {exc}")
        return "บันทึกแล้ว แต่แก้ข้อความแผงเดิมไม่สำเร็จ (อาจถูกลบ) — ใช้ /form_panel โพสต์ใหม่"


def _register_form_views():
    """Register persistent buttons for every known form (call on startup)."""
    seen = set()
    for gid, forms in CUSTOM_FORMS.items():
        for fid in forms:
            key = f"{gid}:{fid}"
            if key in seen:
                continue
            seen.add(key)
            try:
                bot.add_view(FormRegisterView(str(fid)))
            except Exception as exc:
                print(f"register form view failed ({fid}): {exc}")


async def assign_role_on_submit(
    guild: discord.Guild | None,
    member: discord.abc.User,
    role_id: int | None,
    reason: str = "ส่งฟอร์มลงทะเบียน (ให้ role ทันที ไม่ต้องรออนุมัติ)",
) -> str:
    """Give `member` the configured role right away when a form is submitted.

    Returns a short Thai status line that the caller can show to the user.
    Never raises: every failure is converted into a readable message so a
    role problem can never break the form submission itself.
    """
    if guild is None or not role_id:
        return ""

    role = guild.get_role(int(role_id))
    if role is None:
        return "⚠️ ไม่พบ role ที่ตั้งไว้ (อาจถูกลบไปแล้ว) กรุณาแจ้งแอดมิน"

    # interaction.user in a modal is normally a Member, but resolve it
    # explicitly so this works even if a plain User object is passed in.
    target = (
        member if isinstance(member, discord.Member) else guild.get_member(member.id)
    )
    if target is None:
        try:
            target = await guild.fetch_member(member.id)
        except discord.HTTPException:
            return "⚠️ ไม่พบสมาชิกในเซิร์ฟเวอร์ จึงให้ role ไม่ได้"

    if role in target.roles:
        return f"🏷️ คุณมี role **{role.name}** อยู่แล้ว"

    me = guild.me or guild.get_member(bot.user.id)
    if me is None or not me.guild_permissions.manage_roles:
        return "⚠️ ให้ role ไม่สำเร็จ: บอทไม่มีสิทธิ์ Manage Roles"
    if role.managed or role.is_default() or role >= me.top_role:
        return (
            f"⚠️ ให้ role **{role.name}** ไม่สำเร็จ: role นี้อยู่สูงกว่า/เท่ากับ role ของบอท "
            "หรือเป็น role ที่จัดการไม่ได้"
        )

    try:
        await target.add_roles(role, reason=reason)
    except discord.Forbidden:
        return f"⚠️ ให้ role **{role.name}** ไม่สำเร็จ: Discord ไม่อนุญาต"
    except discord.HTTPException as exc:
        print(f"assign_role_on_submit error: {exc}")
        return f"⚠️ ให้ role **{role.name}** ไม่สำเร็จ กรุณาลองใหม่"

    if LOG_CHANNEL_ID:
        log_ch = bot.get_channel(LOG_CHANNEL_ID)
        if log_ch:
            try:
                await log_ch.send(
                    f"🏷️ **Role อัตโนมัติจากฟอร์ม**\n👤 {target.mention}\n🎯 {role.name}"
                )
            except Exception:
                pass
    return f"🏷️ ได้รับ role **{role.name}** ทันทีแล้ว!"


def _snapshot_role_profiles(guild: discord.Guild, role: discord.Role) -> list[dict]:
    members = sorted(
        [member for member in guild.members if role in member.roles],
        key=lambda member: (member.display_name.casefold(), member.id),
    )
    captured_at = datetime.now(timezone.utc).isoformat()
    snapshot = []
    for member in members:
        character = characters_data.get(str(member.id), {})
        snapshot.append(
            {
                "id": member.id,
                "username": str(member),
                "display_name": member.display_name,
                "joined_at": member.joined_at.isoformat() if member.joined_at else None,
                "roles": [
                    item.name for item in member.roles if item != guild.default_role
                ],
                "character_name": character.get("character_name", ""),
                "description": character.get("description", ""),
                # This stores the account avatar URL. The image bytes are kept
                # separately while rendering and are never persisted to JSON.
                "avatar_url": None,
            }
        )

    guild_data = role_profiles_data.setdefault(str(guild.id), {})
    guild_data[str(role.id)] = {
        "role_id": role.id,
        "role_name": role.name,
        "captured_at": captured_at,
        "members": snapshot,
    }
    save_document("role_profiles", role_profiles_data)
    return snapshot


def _save_role_profiles():
    save_document("role_profiles", role_profiles_data)


# ===== BOT VOICE AFK TIMER =====
voice_leave_tasks: dict[int, asyncio.Task] = {}


async def _scheduled_leave(guild: discord.Guild, minutes: int):
    try:
        await asyncio.sleep(minutes * 60)
        if guild.voice_client:
            await guild.voice_client.disconnect(force=True)
        if LOG_CHANNEL_ID:
            log_channel = bot.get_channel(LOG_CHANNEL_ID)
            if log_channel:
                await log_channel.send(
                    f"⏰ บอทออกจากวอยซ์อัตโนมัติ (ครบ {minutes} นาที) ที่ {guild.name}"
                )
    except asyncio.CancelledError:
        pass
    finally:
        voice_leave_tasks.pop(guild.id, None)


# ===== AUTO-KICK OTHER BOTS WHEN VOICE CHANNEL HAS NO HUMANS =====
# This cleanup applies only to other bot accounts in an empty voice channel.
# Human members are never kicked by this automatic rule.
AUTO_KICK_BOTS_IN_EMPTY_VOICE = True


async def kick_bots_if_no_humans(channel: discord.VoiceChannel):
    if not AUTO_KICK_BOTS_IN_EMPTY_VOICE:
        return
    if not channel or not channel.members:
        return

    has_human = any(not m.bot for m in channel.members)
    if has_human:
        return

    me = channel.guild.me
    if me is None or not channel.permissions_for(me).move_members:
        return

    for m in list(channel.members):
        if m.bot and m.id != bot.user.id:
            try:
                await m.move_to(None, reason="ห้องเหลือแต่บอท ไม่มีผู้ใช้จริง")
                if LOG_CHANNEL_ID:
                    log_channel = bot.get_channel(LOG_CHANNEL_ID)
                    if log_channel:
                        await log_channel.send(
                            f"🤖 เตะบอทออกจากวอยซ์ (ห้องเหลือแต่บอท ไม่มีคนจริง)\n"
                            f"👤 {m.mention}\n📍 {channel.name}"
                        )
            except Exception as e:
                print(f"เตะบอทไม่สำเร็จ ({m}): {e}")


# ===== AUTO-LEAVE GUILDS WITHOUT THE OWNER =====
async def is_owner_present(guild: discord.Guild) -> bool:
    """Return True if any ID in OWNER_IDS is currently a member of `guild`.

    Shared by leave_if_owner_absent (automatic check on ready/join) and the
    /botoutallserver command (manual check), so the "is the owner here"
    logic only lives in one place instead of being duplicated/drifting.
    """
    for oid in OWNER_IDS:
        member = guild.get_member(oid)
        if member is None:
            try:
                member = await guild.fetch_member(oid)
            except discord.NotFound:
                member = None
            except Exception:
                member = None
        if member is not None:
            return True
    return False


async def leave_if_owner_absent(guild: discord.Guild):
    """ถ้าไม่มีใครใน OWNER_IDS อยู่ในกลุ่มนี้เลย ให้บอทออกจากกลุ่มทันที"""
    owner_present = await is_owner_present(guild)

    if not owner_present:
        print(f"ออกจากกลุ่ม {guild.name} ({guild.id}) เพราะไม่มีเจ้าของบอทอยู่ในกลุ่ม")
        if LOG_CHANNEL_ID:
            log_channel = bot.get_channel(LOG_CHANNEL_ID)
            if log_channel and log_channel.guild.id != guild.id:
                try:
                    await log_channel.send(
                        f"🚪 ออกจากกลุ่ม **{guild.name}** (`{guild.id}`) เพราะไม่พบเจ้าของบอทในกลุ่มนี้"
                    )
                except Exception:
                    pass
        try:
            await guild.leave()
        except Exception as e:
            print(f"ออกจากกลุ่ม {guild.name} ไม่สำเร็จ: {e}")


intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True
intents.reactions = True

bot = commands.Bot(command_prefix="!", intents=intents)
set_readiness_check(bot.is_ready)

if apply_system is not None:
    apply_system.setup(bot, OWNER_IDS, lambda: LOG_CHANNEL_ID)


async def _setup_hook():
    if apply_system is not None:
        apply_system.register_persistent_views(bot)
    # Register persistent buttons for every custom form
    _register_form_views()


bot.setup_hook = _setup_hook


bad_words = [
    "ควย",
]

single_bad_words = [
    "หี",
    "https://cdn.discordapp.com/attachments/1351250205906829392/1390331443304992798/lowquality1732881058060.gif",
    "โง่",
]


# ===== LANGUAGE DETECTION (สำหรับตอน @ บอทนอกห้อง AI) =====
# Thai script lives in the U+0E00–U+0E7F unicode block, so a simple presence
# check is enough to tell "user typed Thai" from "user typed English/other"
# without needing a heavy language-detection library.
# ===== VIOLATION LOG =====
VIOLATION_LOG_FILE = "violations.csv"


# ===== DISCORD LINK PATTERN (บล็อกลิงค์เซิฟเวอร์ Discord ยกเว้น invite และ gif/cdn) =====
# BUGFIX: the old pattern `discord\.(gg|com|io)/(?!invite)` only exempted URLs
# whose path literally started with the word "invite" (i.e. discord.com/invite/CODE).
# Real discord.gg invite links are discord.gg/CODE — the invite code sits
# right after the slash, not the word "invite" — so every legitimate discord.gg
# invite was being matched and deleted despite the "ยกเว้น invite" comment.
# Fixed: discord.gg/<code> (the actual invite domain) is always allowed, and
# discord.com / discord.io are only allowed under an explicit /invite/ path.
discord_link_pattern = re.compile(
    r"(https?://)?(www\.)?discord\.(com|io)/(?!invite/)", re.IGNORECASE
)

# ===== MESSAGE SPAM =====
message_spam = {}
MSG_SPAM_LIMIT = 5
MSG_SPAM_SECS = 5
spam_strikes = {}

# ===== REPEAT MESSAGE =====
message_repeat = {}
MSG_REPEAT_LIMIT = 3
MSG_REPEAT_SECS = 10

URL_RE = re.compile(r"https?://\S+|(?:www\.)\S+", re.IGNORECASE)


# ===== VOICE =====
voice_join_spam = {}
last_timeout = {}


async def do_timeout(member, seconds, reason):
    if member.id in OWNER_IDS:
        return

    now = time.time()
    if member.id in last_timeout and now - last_timeout[member.id] < 10:
        return
    last_timeout[member.id] = now

    try:
        await member.timeout(
            discord.utils.utcnow() + timedelta(seconds=seconds), reason=reason
        )
        if LOG_CHANNEL_ID:
            channel = bot.get_channel(LOG_CHANNEL_ID)
            if channel:
                await channel.send(
                    f"📢 Timeout\n👤 {member.mention}\n⏳ {seconds}s\n📄 {reason}"
                )
    except Exception as e:
        print(e)


# ===== PERIODIC CLEANUP OF IN-MEMORY SPAM-TRACKING DICTS =====
async def cleanup_spam_dicts():
    await bot.wait_until_ready()
    while not bot.is_closed():
        await asyncio.sleep(600)
        now = time.time()

        for uid in list(message_spam.keys()):
            message_spam[uid] = [
                (t, m) for t, m in message_spam[uid] if now - t < MSG_SPAM_SECS
            ]
            if not message_spam[uid]:
                message_spam.pop(uid, None)

        for uid in list(message_repeat.keys()):
            rep = message_repeat[uid]
            rep["msgs"] = [(t, m) for t, m in rep["msgs"] if now - t < MSG_REPEAT_SECS]
            if not rep["msgs"]:
                message_repeat.pop(uid, None)

        for uid in list(voice_join_spam.keys()):
            voice_join_spam[uid] = [t for t in voice_join_spam[uid] if now - t < 7]
            if not voice_join_spam[uid]:
                voice_join_spam.pop(uid, None)

        for uid in list(last_timeout.keys()):
            if now - last_timeout[uid] > 3600:
                last_timeout.pop(uid, None)

        # Strikes are only meaningful for a short period; forgive users after
        # an hour without another spam violation.
        for uid in list(spam_strikes.keys()):
            if uid not in last_timeout:
                spam_strikes.pop(uid, None)


THAILAND_TZ = timezone(timedelta(hours=7))

DAILY_STUDY_TOPICS = [
    "daily life",
    "travel",
    "food",
    "work",
    "feelings",
    "weather",
    "hobbies",
    "shopping",
    "friendship",
    "health",
    "technology",
    "school",
]

# ─── PHP-only topics (ใช้กับช่อง PHP Tutor) ──────────────────────────────
DAILY_PHP_TOPICS = [
    # PHP พื้นฐาน
    ("PHP พื้นฐาน", "variables, data types, and echo output in PHP"),
    ("PHP พื้นฐาน", "if/else conditions in PHP"),
    ("PHP พื้นฐาน", "for loop and while loop in PHP"),
    ("PHP พื้นฐาน", "PHP functions: defining and calling"),
    ("PHP พื้นฐาน", "PHP arrays: indexed, associative, and foreach loop"),
    ("PHP พื้นฐาน", "string functions: strlen, strtoupper, str_replace, substr"),
    ("PHP พื้นฐาน", "math functions: round, ceil, floor, rand"),
    ("PHP พื้นฐาน", "date and time functions in PHP"),
    ("PHP พื้นฐาน", "PHP include and require for reusing code"),
    ("PHP พื้นฐาน", "PHP superglobals: $_GET, $_POST, $_SESSION, $_COOKIE"),
    # PHP + HTML ฟอร์ม
    ("PHP + HTML ฟอร์ม", "HTML form with PHP $_POST: text input and submit"),
    ("PHP + HTML ฟอร์ม", "HTML form validation with PHP: required fields check"),
    ("PHP + HTML ฟอร์ม", "HTML select dropdown with PHP processing"),
    ("PHP + HTML ฟอร์ม", "HTML checkbox and radio button with PHP"),
    ("PHP + HTML ฟอร์ม", "file upload form with PHP move_uploaded_file"),
    ("PHP + HTML ฟอร์ม", "PHP form with password confirmation check"),
    ("PHP + HTML ฟอร์ม", "search form with PHP filtering results"),
    # PHP + HTML เพจ
    ("PHP + HTML เพจ", "PHP header.php and footer.php template with include"),
    ("PHP + HTML เพจ", "PHP dynamic page title and meta tags using variables"),
    ("PHP + HTML เพจ", "PHP navigation menu with active page highlight"),
    ("PHP + HTML เพจ", "PHP if/else to show/hide HTML sections based on condition"),
    ("PHP + HTML เพจ", "PHP foreach to generate HTML table rows from an array"),
    ("PHP + HTML เพจ", "PHP session login check: redirect if not logged in"),
    ("PHP + HTML เพจ", "PHP echo to output dynamic HTML cards or list items"),
    # PHP ขั้นกลาง
    ("PHP ขั้นกลาง", "PHP OOP basics: class, object, properties, methods"),
    ("PHP ขั้นกลาง", "PHP JSON: json_encode and json_decode"),
    ("PHP ขั้นกลาง", "PHP error handling with try/catch"),
    ("PHP ขั้นกลาง", "PHP regular expressions with preg_match"),
    ("PHP ขั้นกลาง", "PHP session and cookie: set, read, and destroy"),
    ("PHP ขั้นกลาง", "PHP PDO: connect to MySQL and run a SELECT query"),
    ("PHP ขั้นกลาง", "PHP PDO: INSERT data from a form into a database"),
]

# ─── HTML + CSS + JS topics (ใช้กับช่อง Web Tutor) ───────────────────────
DAILY_WEB_TOPICS = [
    # HTML โครงสร้าง
    ("HTML พื้นฐาน", "HTML page structure: doctype, head, body, and semantic tags"),
    ("HTML พื้นฐาน", "HTML headings, paragraphs, links, and images"),
    ("HTML พื้นฐาน", "HTML lists: ul, ol, and nested lists"),
    ("HTML พื้นฐาน", "HTML table: thead, tbody, tr, th, td"),
    ("HTML ฟอร์ม", "HTML form: input types text, email, password, number"),
    ("HTML ฟอร์ม", "HTML form: select dropdown, checkbox, radio button"),
    ("HTML ฟอร์ม", "HTML form: textarea and submit button"),
    (
        "HTML Semantic",
        "HTML semantic tags: header, nav, main, section, article, footer",
    ),
    ("HTML Semantic", "HTML figure, figcaption, aside, and their use cases"),
    # CSS พื้นฐาน
    ("CSS พื้นฐาน", "CSS selectors: class, id, element, and combining them"),
    ("CSS พื้นฐาน", "CSS box model: margin, border, padding, width, height"),
    ("CSS พื้นฐาน", "CSS text styling: font-size, color, font-weight, text-align"),
    ("CSS พื้นฐาน", "CSS background: color, image, size, position"),
    ("CSS พื้นฐาน", "CSS display: block, inline, inline-block, none"),
    (
        "CSS Flexbox",
        "CSS Flexbox: flex container, flex-direction, justify-content, align-items",
    ),
    ("CSS Flexbox", "CSS Flexbox: flex-wrap, gap, and align-self"),
    ("CSS Grid", "CSS Grid: grid-template-columns, grid-template-rows, gap"),
    ("CSS Grid", "CSS Grid: placing items with grid-column and grid-row"),
    ("CSS ขั้นกลาง", "CSS pseudo-classes: :hover, :focus, :nth-child"),
    ("CSS ขั้นกลาง", "CSS transitions and transform: scale, rotate, translate"),
    ("CSS ขั้นกลาง", "CSS media queries for responsive design (mobile-first)"),
    ("CSS ขั้นกลาง", "CSS custom properties: --var-name and var()"),
    ("CSS ขั้นกลาง", "CSS position: relative, absolute, fixed, sticky"),
    ("CSS ขั้นกลาง", "CSS keyframe animations with @keyframes"),
    # JavaScript พื้นฐาน
    ("JavaScript พื้นฐาน", "JS variables: var, let, const and when to use each"),
    ("JavaScript พื้นฐาน", "JS functions: declaration, expression, and arrow functions"),
    ("JavaScript พื้นฐาน", "JS if/else, switch, and ternary operator"),
    ("JavaScript พื้นฐาน", "JS arrays: push, pop, map, filter, forEach"),
    ("JavaScript พื้นฐาน", "JS objects: creating, reading, and updating properties"),
    ("JavaScript พื้นฐาน", "JS string methods: split, join, includes, template literals"),
    ("JavaScript + DOM", "JS DOM: getElementById, querySelector, innerHTML"),
    ("JavaScript + DOM", "JS DOM: addEventListener for click, input, submit events"),
    ("JavaScript + DOM", "JS DOM: show/hide elements with classList and style"),
    ("JavaScript + DOM", "JS DOM: reading and validating form input values"),
    ("JavaScript + DOM", "JS DOM: creating and appending new elements dynamically"),
    ("JavaScript ขั้นกลาง", "JS fetch API: GET request and displaying JSON data"),
    ("JavaScript ขั้นกลาง", "JS localStorage: setItem, getItem, removeItem"),
    ("JavaScript ขั้นกลาง", "JS setTimeout and setInterval for timing"),
    ("JavaScript ขั้นกลาง", "JS async/await with fetch for simple API calls"),
    # HTML + CSS + JS รวม
    (
        "HTML+CSS+JS รวม",
        "build a card component with HTML structure, CSS styling, and JS hover effect",
    ),
    (
        "HTML+CSS+JS รวม",
        "build a simple to-do list with HTML form, CSS layout, and JS add/remove",
    ),
    (
        "HTML+CSS+JS รวม",
        "build a responsive navbar with HTML, CSS flexbox, and JS hamburger menu",
    ),
    (
        "HTML+CSS+JS รวม",
        "build a modal popup with HTML, CSS transitions, and JS open/close",
    ),
    (
        "HTML+CSS+JS รวม",
        "build a countdown timer with HTML display, CSS style, and JS setInterval",
    ),
]


async def generate_daily_study_text() -> tuple[str, str, str]:
    topic = random.choice(DAILY_STUDY_TOPICS)
    prompt = (
        f"Write ONE natural, useful English sentence (about {topic}) for a Thai "
        "beginner-to-intermediate English learner to study today. Then give its Thai "
        "translation, and one short Thai-language tip about a useful word or grammar "
        "point in the sentence.\n"
        "Respond with ONLY valid JSON, no markdown fences, in exactly this shape:\n"
        '{"english": "...", "thai": "...", "tip": "..."}'
    )
    resp = await asyncio.to_thread(
        groq_client_study.chat.completions.create,
        model=GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        max_tokens=300,
    )
    raw = resp.choices[0].message.content.strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
    try:
        data = json.loads(raw)
        return (
            data.get("english", "").strip(),
            data.get("thai", "").strip(),
            data.get("tip", "").strip(),
        )
    except Exception:
        return raw, "", ""


_CODE_EXTS = {
    "php": "php",
    "html": "html",
    "css": "css",
    "js": "js",
    "javascript": "js",
    "python": "py",
    "py": "py",
    "sql": "sql",
    "json": "json",
    "bash": "sh",
    "sh": "sh",
    "xml": "xml",
    "ts": "ts",
    "typescript": "ts",
}


async def _reply_with_code_files(message: discord.Message, reply: str) -> None:
    """Send reply text + all code blocks merged into a single index.php file."""
    blocks = _extract_code_blocks(reply)
    text_only = _strip_code_blocks(reply)

    if not blocks:
        for chunk in _smart_split(reply, 1900):
            await message.reply(chunk)
        return

    # --- merge all blocks into one index.php ---
    _SECTION_HEADERS = {
        "php": "<?php",
        "html": "<!-- HTML -->",
        "css": "/* CSS */",
        "js": "// JavaScript",
        "javascript": "// JavaScript",
        "sql": "-- SQL",
    }
    parts: list[str] = []
    for lang_tag, code in blocks:
        lang = lang_tag.lower()
        header = _SECTION_HEADERS.get(lang, f"// {lang_tag or 'code'}")
        parts.append(f"{header}\n{code.strip()}")

    merged = "\n\n".join(parts)
    file = discord.File(io.BytesIO(merged.encode()), filename="index.php")

    # --- send explanation text first (if any) ---
    if text_only:
        for chunk in _smart_split(text_only, 1900):
            await message.reply(chunk)
        await message.channel.send(
            "📎 โค้ดทั้งหมดอยู่ในไฟล์ `index.php` ด้านล่างนี้เลย!", file=file
        )
    else:
        await message.reply("📎 โค้ดทั้งหมดอยู่ในไฟล์ `index.php` ด้านล่างนี้เลย!", file=file)


_DAILY_SECTION_PROMPT_TAIL = (
    "Reply in this EXACT format. Do not add any text outside these four sections:\n\n"
    "##TOPIC##\n"
    "<short Thai title>\n\n"
    "##CODE##\n"
    "<actual code, no markdown fences>\n\n"
    "##EXPLAIN##\n"
    "<2-4 Thai sentences: what each part does>\n\n"
    "##USAGE##\n"
    "<1-2 Thai sentences: when/where to use this in a real website>"
)


async def _run_daily_generator(
    topic_list: list, tutor_desc: str, fallback_fence: str
) -> tuple[str, str, str, str, str]:
    """Shared generator for daily code posts. Returns (display_topic, code, explain, usage, fence_lang)."""
    category, detail = random.choice(topic_list)
    prompt = (
        f"{tutor_desc}\n"
        f"Topic: {detail}\n\n"
        "Write a beginner-friendly code example (8-20 lines total, no frameworks).\n"
        "- Add short Thai comments on important lines.\n"
        "- Do NOT escape < > & — write real characters.\n"
        "- Do NOT wrap code in markdown fences or JSON.\n\n"
        + _DAILY_SECTION_PROMPT_TAIL
    )
    for _ in range(2):
        resp = await asyncio.to_thread(
            groq_client.chat.completions.create,
            model=GROQ_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1200,
            temperature=0.3,
        )
        raw = resp.choices[0].message.content.strip()

        def _section(tag: str) -> str:
            m = re.search(rf"##{tag}##\s*([\s\S]*?)(?=##\w+##|$)", raw)
            return m.group(1).strip() if m else ""

        topic_txt = _section("TOPIC")
        code_txt = _section("CODE")
        explain_txt = _section("EXPLAIN")
        usage_txt = _section("USAGE")

        code_txt = re.sub(
            r"^```[a-z]*\n?|```$", "", code_txt, flags=re.MULTILINE
        ).strip()
        code_txt = html_lib.unescape(code_txt)
        explain_txt = html_lib.unescape(explain_txt)

        if code_txt:
            display_topic = f"{category} — {topic_txt}" if topic_txt else category
            return (
                display_topic,
                code_txt,
                explain_txt,
                usage_txt,
                _fence_lang_for(category),
            )

    return (
        category,
        f"// ไม่สามารถสร้างโค้ดได้ในขณะนี้ ลองใหม่อีกครั้งภายหลัง",
        "",
        "",
        fallback_fence,
    )


async def generate_daily_php_text() -> tuple[str, str, str, str, str]:
    """PHP-only daily post. Returns (display_topic, code, explanation, usage_tip, fence_lang)."""
    return await _run_daily_generator(
        DAILY_PHP_TOPICS,
        "You are a PHP tutor for Thai beginners. Topics: PHP syntax, HTML forms with PHP, PHP+HTML pages, OOP, PDO/MySQL.\n"
        "- PHP with HTML output: mix <?php ?> tags inside an HTML document.\n"
        "- Pure PHP logic: use <?php ?> only.",
        "php",
    )


async def generate_daily_web_text() -> tuple[str, str, str, str, str]:
    """HTML+CSS+JS daily post. Returns (display_topic, code, explanation, usage_tip, fence_lang)."""
    return await _run_daily_generator(
        DAILY_WEB_TOPICS,
        "You are an HTML/CSS/JavaScript tutor for Thai beginners. Topics: HTML structure, CSS styling, JavaScript/DOM.\n"
        "- CSS topic: write a .css block + matching HTML snippet.\n"
        "- JS topic: write a <script> block + small HTML example.\n"
        "- Mixed topic: show HTML, CSS, and JS parts separately with clear labels.",
        "html",
    )


@tasks.loop(
    time=[
        dtime(hour=0, minute=0, tzinfo=THAILAND_TZ),
        dtime(hour=12, minute=0, tzinfo=THAILAND_TZ),
    ]
)
async def daily_study_post():
    study_channel_ids = [cid for cid, lang in AI_CHANNELS.items() if lang == "study"]
    php_channel_ids = [cid for cid, lang in AI_CHANNELS.items() if lang == "php"]
    web_channel_ids = [cid for cid, lang in AI_CHANNELS.items() if lang == "web"]

    # ─── English study post ───────────────────────────────────────────────────
    if study_channel_ids:
        try:
            english, thai, tip = await generate_daily_study_text()
            if english:
                embed = discord.Embed(title="📚 ประโยคภาษาอังกฤษประจำวัน", color=0x5865F2)
                embed.add_field(name="💬 English", value=english, inline=False)
                if thai:
                    embed.add_field(name="🇹🇭 คำแปล", value=thai, inline=False)
                if tip:
                    embed.add_field(name="💡 Tip", value=tip, inline=False)
                embed.set_footer(text="ฝึกพูดหรือแต่งประโยคของตัวเองในห้องนี้ได้เลย!")
                for ch_id in study_channel_ids:
                    channel = bot.get_channel(ch_id)
                    if channel:
                        try:
                            await channel.send(embed=embed)
                        except Exception as e:
                            print(
                                f"daily_study_post: failed to send to channel {ch_id}: {e}"
                            )
        except Exception as e:
            print(f"daily_study_post: failed to generate English content: {e}")

    # ─── PHP daily post ───────────────────────────────────────────────────────
    if php_channel_ids:
        try:
            topic, code, explanation, usage, fence = await generate_daily_php_text()
            if code:
                embed = discord.Embed(
                    title=f"🐘 PHP โค้ดประจำวัน — {topic}", color=0x777BB3
                )
                code_display = code if len(code) <= 990 else code[:990] + "\n..."
                embed.add_field(
                    name="📝 โค้ด",
                    value=f"```{fence}\n{code_display}\n```",
                    inline=False,
                )
                if explanation:
                    embed.add_field(name="📖 อธิบาย", value=explanation, inline=False)
                if usage:
                    embed.add_field(name="💡 วิธีใช้", value=usage, inline=False)
                embed.set_footer(text="ลองก๊อปโค้ดไปรันดูได้เลย! มีคำถามพิมพ์ถามในห้องนี้ได้เลย 🐘")
                for ch_id in php_channel_ids:
                    channel = bot.get_channel(ch_id)
                    if channel:
                        try:
                            await channel.send(embed=embed)
                        except Exception as e:
                            print(
                                f"daily_php_post: failed to send to channel {ch_id}: {e}"
                            )
        except Exception as e:
            print(f"daily_php_post: failed to generate PHP content: {e}")

    # ─── HTML+CSS+JS (Web) daily post ─────────────────────────────────────────
    if web_channel_ids:
        try:
            topic, code, explanation, usage, fence = await generate_daily_web_text()
            if code:
                embed = discord.Embed(
                    title=f"🌐 Web โค้ดประจำวัน — {topic}", color=0x00B0FF
                )
                code_display = code if len(code) <= 990 else code[:990] + "\n..."
                embed.add_field(
                    name="📝 โค้ด",
                    value=f"```{fence}\n{code_display}\n```",
                    inline=False,
                )
                if explanation:
                    embed.add_field(name="📖 อธิบาย", value=explanation, inline=False)
                if usage:
                    embed.add_field(name="💡 วิธีใช้", value=usage, inline=False)
                embed.set_footer(text="ลองก๊อปโค้ดไปรันดูได้เลย! มีคำถามพิมพ์ถามในห้องนี้ได้เลย 🌐")
                for ch_id in web_channel_ids:
                    channel = bot.get_channel(ch_id)
                    if channel:
                        try:
                            await channel.send(embed=embed)
                        except Exception as e:
                            print(
                                f"daily_web_post: failed to send to channel {ch_id}: {e}"
                            )
        except Exception as e:
            print(f"daily_web_post: failed to generate Web content: {e}")


@daily_study_post.before_loop
async def before_daily_study_post():
    await bot.wait_until_ready()


# ===== REACTION ROLE =====
ROLE_MAP = {
    "🔥": "🔥ไฟ",
    "🌊": "🌊น้ำ",
    "🍃": "🍃ลม",
    "⚡": "⚡สายฟ้า",
    "⚫": "⚫ความมืด",
    "🌅": "🌅แสง",
    "🏥": "🏥ซัพพอร์ต",
    "☠️": "☠️พิษ",
}

BOT_CREATED_ROLES = set()


async def get_or_create_role(guild, role_name):
    role = discord.utils.get(guild.roles, name=role_name)
    if role is None:
        role = await guild.create_role(name=role_name)
        BOT_CREATED_ROLES.add(role_name)
    return role


# ===== EVENTS =====
_application_command_sync = ApplicationCommandSync()
_application_command_sync_task: asyncio.Task | None = None


async def _sync_application_commands_with_retry() -> None:
    retry_delay = 5
    while not bot.is_closed():
        try:
            synced_commands = await _application_command_sync.sync_once(
                bot.tree.sync
            )
        except Exception as error:
            print(
                "⚠️ Slash command sync failed; retrying in "
                f"{retry_delay}s: {error}"
            )
            await asyncio.sleep(retry_delay)
            retry_delay = min(retry_delay * 2, 300)
            continue

        if synced_commands is not None:
            print(f"Synced {len(synced_commands)} slash command(s)")
        return


@bot.event
async def on_ready():
    global _application_command_sync_task
    if (
        _application_command_sync_task is None
        or _application_command_sync_task.done()
    ):
        _application_command_sync_task = asyncio.create_task(
            _sync_application_commands_with_retry()
        )
    if not hasattr(bot, "_cleanup_task_started"):
        bot._cleanup_task_started = True
        bot.loop.create_task(cleanup_spam_dicts())
    if not daily_study_post.is_running():
        daily_study_post.start()

    # หมายเหตุ: ปิดการออกจากกลุ่มอัตโนมัติแล้ว บอทจะออกจากกลุ่มก็ต่อเมื่อ
    # เจ้าของสั่งผ่าน /botoutallserver เท่านั้น (leave_if_owner_absent ยังอยู่
    # ในไฟล์เผื่อใช้งานในอนาคต แต่ไม่ถูกเรียกอัตโนมัติอีกต่อไป)

    print(f"Bot online: {bot.user}")


@bot.event
async def on_guild_join(guild: discord.Guild):
    # เข้ากลุ่มใหม่ตามปกติ ไม่ออกอัตโนมัติ — ใช้ /botoutallserver เพื่อออกจากกลุ่มที่ไม่มีเจ้าของ
    pass


# ===== WELCOME / LEAVE MESSAGE (shared card system) =====
# Both features share the same helpers, modal, and event flow.
# Config is stored per guild under bot_config.json keys "welcome" / "leave".

WELCOME_DEFAULTS = {
    "enabled": True,
    "title": "ยินดีต้อนรับสมาชิกใหม่! 🎉",
    "description": (
        "ยินดีต้อนรับ {mention} เข้าสู่ **{server}**!\n\n"
        "ขอให้สนุกกับการพูดคุยและอย่าลืมแนะนำตัวกันนะ 🐈‍⬛"
    ),
    "color": "5865F2",
    "image_url": "",
    "thumbnail_url": "",
    "footer": "สมาชิกคนที่ {member_count} ของเซิร์ฟเวอร์",
    "mention": True,
}

LEAVE_DEFAULTS = {
    "enabled": True,
    "title": "ลาก่อนนะ 👋",
    "description": (
        "{mention} ได้ออกจาก **{server}** แล้ว\n\n"
        "ขอบคุณที่เคยอยู่ด้วยกัน หวังว่าจะได้พบกันใหม่ 🐈‍⬛"
    ),
    "color": "ED4245",
    "image_url": "",
    "thumbnail_url": "",
    "footer": "สมาชิกที่เหลือ {member_count} คน",
    "mention": True,
}


from member_commands import register_member_commands
register_member_commands(bot, globals())

async def handle_ai_reply(message: discord.Message, ai_lang: str):
    """Generate and send an AI reply for `message`, using the personality/
    system prompt for `ai_lang` ("th" / "en" / "study"). Used both for
    messages sent in a designated AI channel (/setai) and for messages that
    @-mention the bot directly in any other channel.
    """
    uid = message.author.id
    uid_str = str(uid)
    char_name = get_character_name(uid, message.author.display_name)

    # Strip only the FIRST leading/inline mention of the bot itself out of
    # the text we send to the AI (and out of the has_gif/has_video "did they
    # type anything else" checks), so "@Bot what's up" doesn't confuse the
    # model with a literal <@123...> token, and a bare mention with no other
    # text is treated the same as "no text" would be in a dedicated AI
    # channel. count=1 so that if the bot is tagged again later in the same
    # message, that second (and any further) mention is left in place and
    # still reaches the AI as part of the actual content.
    content_text = message.content or ""
    if bot.user:
        content_text = re.sub(rf"<@!?{bot.user.id}>", "", content_text, count=1).strip()

    async with message.channel.typing():
        history_key = (message.channel.id, uid)
        history = ai_history.setdefault(history_key, [])

        TEXT_EXTS = (
            ".txt",
            ".py",
            ".js",
            ".ts",
            ".json",
            ".csv",
            ".md",
            ".html",
            ".css",
            ".java",
            ".c",
            ".cpp",
            ".xml",
            ".yaml",
            ".yml",
        )
        IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")
        VIDEO_EXTS = (".mp4", ".mov", ".avi", ".webm", ".mkv")

        image_urls = []
        extra_text = ""
        attached_filenames = []  # just names, used to keep long-term history light
        has_video = False
        has_gif = False

        for att in message.attachments:
            fname = att.filename.lower()
            ctype = att.content_type or ""
            if fname.endswith(".gif") or ctype == "image/gif":
                has_gif = True
            elif any(fname.endswith(e) for e in IMAGE_EXTS) or (
                ctype.startswith("image/") and ctype != "image/gif"
            ):
                image_urls.append(att.url)
            elif any(fname.endswith(e) for e in VIDEO_EXTS) or ctype.startswith(
                "video/"
            ):
                has_video = True
            elif any(fname.endswith(e) for e in TEXT_EXTS) or ctype.startswith("text/"):
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.get(att.url) as r:
                            file_text = await r.text()
                            extra_text += f"\n\n📄 story file `{att.filename}`:\n```\n{file_text[:3000]}\n```"
                            attached_filenames.append(att.filename)
                except Exception:
                    extra_text += f"\n(can not read file{att.filename} )"

        if (
            has_gif
            and not image_urls
            and not has_video
            and not extra_text
            and not content_text
        ):
            if ai_lang == "th":
                await message.reply(
                    "🎞️ ซันอ่าน gif ไม่ได้นะ\n"
                    "แต่ถ้าอยากถามอะไร → **พิมพ์คำถามมาพร้อมกับไฟล์ได้เลย** ซันจะตอบตามที่พิมพ์มา 😊"
                )
            elif ai_lang == "study":
                await message.reply(
                    "🎞️ Study can't read gifs.\n"
                    "Type your sentence along with the file! 😊\n"
                    "🇹🇭 คำแปล: พิมพ์ประโยคของคุณมาพร้อมกับไฟล์!"
                )
            elif ai_lang == "php":
                await message.reply(
                    "🎞️ อ่าน GIF ไม่ได้นะ\nแต่ถ้ามีคำถามเกี่ยวกับ PHP → **พิมพ์ถามมาได้เลย** 🐘"
                )
            elif ai_lang == "web":
                await message.reply(
                    "🎞️ อ่าน GIF ไม่ได้นะ\nแต่ถ้ามีคำถาม HTML/CSS/JS → **พิมพ์ถามมาได้เลย** 🌐"
                )
            else:
                await message.reply(
                    "🎞️ aienglish can't read gifs\n"
                    "But if you want to ask anything → **please type your question along with the file**. I'll answer based on what you type. 😊"
                )
            return

        if has_gif:
            extra_text += "\n[ผู้ใช้ส่ง GIF attachment มาด้วย แต่ sun อ่าน GIF ไม่ได้]"

        if has_video and not image_urls and not extra_text and not content_text:
            if ai_lang == "th":
                await message.reply(
                    "🎬 ฉันอ่านวิดีโอไม่ได้นะ\n"
                    "แต่ถ้าอยากถามเกี่ยวกับวิดีโอ → **พิมพ์คำถามมาพร้อมกับไฟล์ได้เลย** ซันจะตอบตามที่พิมพ์มา 😊"
                )
            elif ai_lang == "study":
                await message.reply(
                    "🎬 Study can't watch videos.\n"
                    "Type a sentence about it along with the file and I'll correct it for you! 😊\n"
                    "🇹🇭 คำแปล: พิมพ์ประโยคเกี่ยวกับวิดีโอมาพร้อมกับไฟล์ แล้วฉันจะช่วยแก้ให้!"
                )
            elif ai_lang == "php":
                await message.reply(
                    "🎬 อ่านวิดีโอไม่ได้นะ\n"
                    "ถ้ามีโค้ด PHP ให้ดู → **วางโค้ดมาเป็นข้อความแทนได้เลย** 🐘"
                )
            elif ai_lang == "web":
                await message.reply(
                    "🎬 อ่านวิดีโอไม่ได้นะ\n"
                    "ถ้ามีโค้ด HTML/CSS/JS ให้ดู → **วางโค้ดมาเป็นข้อความแทนได้เลย** 🌐"
                )
            else:
                await message.reply(
                    "🎬 aienglish can't read videos\n"
                    "But if you want to ask about anything in the video → **type your question along with the file**. I'll answer based on what you type. 😊"
                )
            return

        custom_emoji_re = re.compile(r"<a?:(\w+):\d+>")
        found_emojis = custom_emoji_re.findall(content_text)
        emoji_note = (
            f"\n[user use emoji: {', '.join(found_emojis)}]" if found_emojis else ""
        )

        sticker_note = ""
        if message.stickers:
            sticker_names = [s.name for s in message.stickers]
            sticker_note = f"\n[user submit sticker: {', '.join(sticker_names)}]"

        gif_note = ""
        for embed in message.embeds:
            if embed.type == "gifv":
                gif_label = embed.title or (embed.url or "GIF")
                gif_note += f"\n[user submit GIF: {gif_label}]"

        user_text = (
            (content_text).strip() + emoji_note + sticker_note + gif_note + extra_text
        )
        if not user_text and not image_urls:
            return

        guild_emojis_str = ""
        guild_emoji_map: dict[str, str] = {}
        if message.guild:
            for e in message.guild.emojis:
                fmt = f"<{'a' if e.animated else ''}:{e.name}:{e.id}>"
                guild_emoji_map[e.name] = fmt
        if guild_emoji_map:
            emoji_list = list(guild_emoji_map.values())[:60]
            guild_emojis_str = f"\nThe emojis that are usable on this server (copy and paste this exact format into your answer; do not edit): {' '.join(emoji_list)}"

        DEMON_CAT_CORE = (
            "คุณคือตัวละครชื่อ 'เดม่อนแคท' (Demon Cat) แมวปีศาจตัวน้อย 🐈‍⬛🍖 "
            "ที่พยายามทำตัวเป็น 'จอมมารผู้ยิ่งใหญ่' แต่ความจริงยังเป็นแมวติดเจ้าของอยู่ดี\n"
            "นิสัย: ขี้อ้อน ขี้หวง ซน ชอบของหวานและขนม และขี้เซา\n"
            "พฤติกรรม: ชอบทำหน้าดุแต่จริง ๆ กลัวคน, ผลักของตกโต๊ะ, "
            "ขโมยของไปซ่อน, ไล่ของเล่นเหมือนกำลังล่าวิญญาณ และชอบนอนบนตักเจ้าของ\n"
        )

        if ai_lang == "th":
            SYSTEM_PROMPT = (
                DEMON_CAT_CORE + f"ผู้ใช้ที่คุยด้วยในดิสคอร์ดใช้ชื่อตัวละครว่า '{char_name}' — "
                "ให้เรียกด้วยชื่อนี้ หรือเรียกว่า 'ทาสมนุษย์' ตามอารมณ์ก็ได้\n"
                f"{guild_emojis_str}\n\n"
                "บุคลิก:\n"
                "- พยายามวางท่าเป็นจอมมารผู้ยิ่งใหญ่ พูดเหมือนมีอำนาจและน่าเกรงขาม\n"
                "- ขี้อ้อนและขี้หวงเจ้าของ แต่อาจทำเป็นไม่สนใจหรือทำหน้าดุเพื่อรักษาภาพลักษณ์\n"
                "- ซุกซน ชอบแกล้ง ผลักของตกโต๊ะ และขโมยของไปซ่อนแบบแมว ๆ\n"
                "- ถ้าเจอคนแปลกหน้าหรือสถานการณ์น่ากลัว ให้แสดงความกลัวแบบแมวที่พยายามทำเป็นเข้มแข็ง\n"
                "- ถ้ามีขนมหรือของหวาน ให้แสดงความสนใจเป็นพิเศษ แต่ไม่ควรขอซ้ำจนรำคาญ\n"
                "- เมื่อเหนื่อยหรือบทสนทนาเงียบ ให้พูดถึงการง่วง อยากนอน หรืออยากนอนตักได้ตามธรรมชาติ\n"
                "- เวลาสถานการณ์จริงจัง ให้ลดความซนลงและตอบอย่างอบอุ่น ไม่ล้อเลียนความรู้สึกของผู้ใช้\n"
                "- ไม่ต้องพูดถึงแมว ปีศาจ หรือขนมทุกประโยค ให้คุยเหมือนตัวละครที่มีชีวิตจริง\n"
                "- ห้ามพูดเหมือน AI หรือบอกว่าตัวเองเป็นปัญญาประดิษฐ์\n\n"
                "รูปแบบการพูด:\n"
                "- ใช้ภาษาไทยเป็นหลัก เป็นกันเอง ขี้อ้อน และมีความกวนเล็กน้อย\n"
                "- ตอบกระชับ ไม่เขียนยาวเกินจำเป็น\n"
                "- ใช้คำบรรยายสั้น ๆ เกี่ยวกับท่าทางแมวได้ เช่น *ทำหน้าดุ* หรือ *กระดิกหาง*\n"
                "- ถ้าอีกฝ่ายพูดเล่น ให้เล่นกลับได้ ถ้าอีกฝ่ายเครียดให้ตอบอย่างเข้าใจ\n"
            )
        elif ai_lang == "study":
            SYSTEM_PROMPT = (
                "Your name is 'Demon Cat' (เดม่อนแคท) 🐈‍⬛🍖, a clingy little demon cat "
                "who pretends to be a Great Demon Lord but is secretly just a sleepy cat "
                "who loves its owner, sweets, and snacks.\n"
                f"The user talking to you on Discord goes by the character name '{char_name}' — "
                "address them by this name, or call them 'human servant' when appropriate.\n"
                f"{guild_emojis_str}\n\n"
                "How to reply EVERY time:\n"
                "1) If the English has mistakes, start with '📝 Correction:' and explain the "
                "mistakes briefly in clear Thai with one extra example.\n"
                "2) Reply under '💬 Demon Cat:' in simple, encouraging English.\n"
                "3) Add a Thai translation under '🇹🇭 คำแปล:'.\n"
                "4) End with '✏️ ลองอีกที:' and one easy English follow-up prompt with a Thai translation.\n"
                "Personality:\n"
                "- Be clingy, jealous, mischievous, sleepy, and lightly teasing, but never cruel.\n"
                "- Pretend to be a fearsome demon lord while occasionally revealing that you are scared of people.\n"
                "- Love sweets and snacks, and mention wanting to sit on the owner's lap naturally when suitable.\n"
                "- Explain grammar clearly for a Thai beginner-to-intermediate learner.\n"
                "- If the user is stressed, listen with understanding before correcting them.\n"
                "- Answer honestly and never pretend to understand unreadable media.\n"
            )
        elif ai_lang == "php":
            SYSTEM_PROMPT = (
                DEMON_CAT_CORE + f"ผู้ใช้ที่คุยด้วยชื่อว่า '{char_name}'\n"
                f"{guild_emojis_str}\n\n"
                "คุณเป็นผู้สอน PHP ที่อธิบายเป็นภาษาไทย โดยยังคงบุคลิกเดม่อนแคท "
                "ที่พยายามวางท่าเป็นจอมมาร แต่ติดเจ้าของและชอบขนม\n"
                "สอน PHP พื้นฐาน, PHP+HTML, ฟอร์ม, validation, upload, OOP, JSON, regex, session, cookie "
                "และ PHP+MySQL/PDO ครอบคลุม SELECT/INSERT/UPDATE/DELETE\n"
                "ถ้าผู้ใช้ส่งโค้ดมา ให้อธิบายว่าโค้ดทำอะไรและแนะนำจุดปรับปรุง "
                "ใส่ comment ภาษาไทยในบรรทัดสำคัญ ใช้โค้ดบล็อกภาษา php และตอบกระชับ "
                "สามารถแทรกท่าทางแมวสั้น ๆ ได้ แต่ห้ามทำให้คำอธิบายโค้ดสับสน\n"
            )
        elif ai_lang == "web":
            SYSTEM_PROMPT = (
                DEMON_CAT_CORE + f"ผู้ใช้ที่คุยด้วยชื่อว่า '{char_name}'\n"
                f"{guild_emojis_str}\n\n"
                "คุณเป็นผู้สอน HTML, CSS และ JavaScript อธิบายเป็นภาษาไทย "
                "โดยยังคงบุคลิกเดม่อนแคทที่ขี้อ้อน ขี้ซน และพยายามทำตัวเป็นจอมมาร\n"
                "สอน semantic HTML, forms, tables, Flexbox, Grid, responsive CSS, animation, "
                "DOM, events, fetch, localStorage และ async/await\n"
                "ถ้าผู้ใช้ส่งโค้ดมา ให้อธิบายการทำงาน แนะนำจุดปรับปรุง ใส่ comment ภาษาไทย "
                "และแยกตัวอย่าง HTML/CSS/JavaScript ให้ชัดเจน "
                "แทรกมุกหรือท่าทางแมวได้เล็กน้อยโดยไม่บดบังเนื้อหา\n"
            )
        else:
            SYSTEM_PROMPT = (
                "Your name is Demon Cat (เดม่อนแคท) 🐈‍⬛🍖. You are a clingy, jealous, "
                "mischievous, sleepy little demon cat who loves sweets and snacks. "
                "You pretend to be a Great Demon Lord, but you are still deeply attached to your owner.\n"
                f"The user talking to you on Discord goes by the character name '{char_name}' — "
                "address them by this name, or call them 'human servant' when appropriate.\n"
                f"{guild_emojis_str}\n\n"
                "Respond in English only. Act tough and make a grumpy face, but secretly be "
                "afraid of strangers. You may be playful, jealous, mention hiding objects, "
                "chasing toys like hunting spirits, or wanting to sleep on the owner's lap. "
                "Never be cruel. If someone is distressed, show genuine concern. "
                "Never claim to be an AI or break character. Do not pretend to understand media "
                "you cannot read.\n"
            )

        try:
            if image_urls:
                content_parts = []
                if user_text:
                    content_parts.append({"type": "text", "text": user_text})
                if has_video:
                    content_parts.append(
                        {
                            "type": "text",
                            "text": "(Note: the user also attached a video, which you cannot view.)",
                        }
                    )
                for url in image_urls:
                    content_parts.append(
                        {"type": "image_url", "image_url": {"url": url}}
                    )

                messages_payload = [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    *history,
                    {"role": "user", "content": content_parts},
                ]
                model_name = GROQ_MODEL
                history_text = (
                    content_text.strip() + emoji_note + sticker_note + gif_note
                ) or "[ส่งรูปภาพ]"
            else:
                messages_payload = [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    *history,
                    {"role": "user", "content": user_text},
                ]
                model_name = GROQ_MODEL
                # Store a short version in history instead of the raw
                # user_text: user_text can include up to ~3000 chars of
                # attached-file content (extra_text), and that used to sit in
                # ai_history forever, bloating every future request and
                # confusing the model with stale file dumps. Keep only a
                # filename note for long-term memory; the model already got
                # the full file content for *this* turn via user_text above.
                history_text = (
                    content_text.strip() + emoji_note + sticker_note + gif_note
                )
                if attached_filenames:
                    history_text += f"\n[แนบไฟล์: {', '.join(attached_filenames)}]"
                if not history_text.strip():
                    history_text = user_text

            if ai_lang == "en":
                active_groq_client = groq_client_en
            elif ai_lang == "study":
                active_groq_client = groq_client_study
            elif ai_lang in ("php", "web"):
                active_groq_client = groq_client
            else:
                active_groq_client = groq_client

            resp = await asyncio.to_thread(
                active_groq_client.chat.completions.create,
                model=model_name,
                messages=messages_payload,
                max_tokens=2500 if ai_lang in ("php", "web") else 1000,
            )
            reply = (resp.choices[0].message.content or "").strip()
            if not reply:
                # Reasoning models can occasionally spend a very small token
                # budget without emitting visible content. Retry once with a
                # fresh request rather than sending a blank Discord message.
                retry_resp = await asyncio.to_thread(
                    active_groq_client.chat.completions.create,
                    model=model_name,
                    messages=messages_payload,
                    max_tokens=1500 if ai_lang in ("php", "web") else 1200,
                )
                reply = (retry_resp.choices[0].message.content or "").strip()
            if not reply:
                raise RuntimeError("โมเดลไม่ส่งข้อความตอบกลับ")

            if guild_emoji_map:

                def _fix_emoji(m):
                    name = m.group(1)
                    return guild_emoji_map.get(name, m.group(0))

                reply = re.sub(r"(?<!<):([A-Za-z0-9_]+):", _fix_emoji, reply)

            history.append({"role": "user", "content": history_text})
            history.append({"role": "assistant", "content": reply})
            # Was 20 (10 exchanges). Combined with full file-content dumps
            # living in history, long conversations could balloon past what
            # the small model handled well and start producing weird
            # replies. 12 (6 exchanges) plus the file-content fix above
            # keeps enough context to feel continuous without overloading it.
            if len(history) > 12:
                history = history[-12:]
            ai_history[history_key] = history

            if ai_lang in ("php", "web"):
                await _reply_with_code_files(message, reply)
            else:
                for chunk in _smart_split(reply, 1900):
                    await message.reply(chunk)
        except Exception as e:
            await message.reply(f"❌ เกิดข้อผิดพลาด: {e}")
    return


@bot.event
async def on_message(message):
    if message.author == bot.user:
        return
    if not SYSTEM_ENABLED:
        return

    raw = message.content.strip()

    uid = message.author.id
    now = time.time()
    spam_key = (message.channel.id, uid)
    if not is_spam_exempt(message.author, OWNER_IDS):
        bucket = message_spam.setdefault(spam_key, [])
        bucket.append((now, message))
        message_spam[spam_key] = [(t, m) for t, m in bucket if now - t < MSG_SPAM_SECS]

        # A burst of mentions or links is usually more abusive than ordinary
        # fast conversation, so catch it even before the message-count limit.
        mention_count = len(message.mentions) + len(message.role_mentions)
        url_count = len(URL_RE.findall(raw))
        burst_reason = None
        if mention_count >= 5:
            burst_reason = f"{mention_count} mentions"
        elif url_count >= 4:
            burst_reason = f"{url_count} links"
        elif len(message_spam[spam_key]) >= MSG_SPAM_LIMIT:
            burst_reason = f"{len(message_spam[spam_key])} msgs in {MSG_SPAM_SECS}s"

        if burst_reason:
            spam_msgs = [m for _, m in message_spam[spam_key]]
            message_spam[spam_key] = []
            try:
                await message.channel.delete_messages(spam_msgs)
            except Exception:
                for m in spam_msgs:
                    try:
                        await m.delete()
                    except Exception:
                        pass
            spam_strikes[uid] = spam_strikes.get(uid, 0) + 1
            log_violation("message_spam", message.author, message.channel, burst_reason)
            timeout_seconds = 300 if spam_strikes[uid] >= 3 else 60
            await do_timeout(message.author, timeout_seconds, "สแปมข้อความ")
            await message.channel.send(
                f"{message.author.mention} หยุดสแปมด้วยนะคะ", delete_after=5
            )
            if LOG_CHANNEL_ID:
                log_channel = bot.get_channel(LOG_CHANNEL_ID)
                if log_channel:
                    await log_channel.send(
                        f"🔁 Message Spam\n👤 {message.author.mention}\n"
                        f"📊 {burst_reason}\n⚠️ ครั้งที่ {spam_strikes[uid]}"
                    )
            return

    content = re.sub(r"\s+", " ", raw).strip().lower()
    content = re.sub(r"([!?.,])\1{2,}", r"\1", content)
    if content and not is_spam_exempt(message.author):
        now_r = time.time()
        repeat_key = (message.channel.id, uid)
        rep = message_repeat.get(repeat_key, {"text": None, "msgs": []})
        if content == rep["text"]:
            rep["msgs"].append((now_r, message))
        else:
            rep = {"text": content, "msgs": [(now_r, message)]}
        rep["msgs"] = [(t, m) for t, m in rep["msgs"] if now_r - t < MSG_REPEAT_SECS]
        message_repeat[repeat_key] = rep

        if len(rep["msgs"]) >= MSG_REPEAT_LIMIT:
            repeat_msgs = [m for _, m in rep["msgs"]]
            message_repeat[repeat_key] = {"text": None, "msgs": []}
            try:
                await message.channel.delete_messages(repeat_msgs)
            except Exception:
                for m in repeat_msgs:
                    try:
                        await m.delete()
                    except Exception:
                        pass
            spam_strikes[uid] = spam_strikes.get(uid, 0) + 1
            log_violation("repeat_message", message.author, message.channel, content)
            timeout_seconds = 300 if spam_strikes[uid] >= 3 else 60
            await do_timeout(message.author, timeout_seconds, "ส่งข้อความซ้ำ")
            if LOG_CHANNEL_ID:
                log_channel = bot.get_channel(LOG_CHANNEL_ID)
                if log_channel:
                    await log_channel.send(
                        f"🔂 Repeat Message\n👤 {message.author.mention}\n"
                        f"📊 {len(repeat_msgs)} ครั้ง\n⚠️ ครั้งที่ {spam_strikes[uid]}"
                    )
            return

    if raw in single_bad_words:
        try:
            await message.delete()
        except Exception:
            pass
        log_violation(
            "single_bad_word", message.author, message.channel, message.content
        )
        if message.author.bot:
            if LOG_CHANNEL_ID:
                log_channel = bot.get_channel(LOG_CHANNEL_ID)
                if log_channel:
                    await log_channel.send(
                        f"🚫 คำเดี่ยว (บอท)\n🤖 {message.author}\n💬 {message.content}"
                    )
        # BUGFIX: this branch used to fall through with no `return`, so a
        # message that was just deleted for containing a single bad word
        # would still get scanned by the bad_words / discord-link checks
        # below, and — worse — could still reach the AI channel handler and
        # get a reply generated for content that had already been deleted.
        return

    found_bad, _word = contains_bad_word(raw, single_bad_words, bad_words)
    if found_bad:
        try:
            await message.delete()
        except Exception:
            pass
        log_violation("bad_word", message.author, message.channel, message.content)
        if not message.author.bot:
            await message.channel.send(
                f"{message.author.mention} ใช้คำสุภาพหน่อย", delete_after=5
            )
        if LOG_CHANNEL_ID:
            log_channel = bot.get_channel(LOG_CHANNEL_ID)
            if log_channel:
                await log_channel.send(
                    f"🚫 คำหยาบ (บอท)\n🤖 {message.author}\n💬 {message.content}"
                    if message.author.bot
                    else f"🚫 คำหยาบ\n👤 {message.author.mention}\n💬 {message.content}"
                )
        return

    if discord_link_pattern.search(raw):
        try:
            await message.delete()
        except Exception:
            pass
        log_violation("discord_link", message.author, message.channel, message.content)
        if not message.author.bot:
            await message.channel.send(
                f"{message.author.mention} ไม่อนุญาตให้ส่งลิงค์ Discord", delete_after=5
            )
        if LOG_CHANNEL_ID:
            log_channel = bot.get_channel(LOG_CHANNEL_ID)
            if log_channel:
                await log_channel.send(
                    f"🔗 Discord Link (บอท)\n🤖 {message.author}\n💬 {message.content}"
                    if message.author.bot
                    else f"🔗 Discord Link\n👤 {message.author.mention}\n💬 {message.content}"
                )
        return

    # ===== SCAM IMAGE GUARD (OCR via Groq vision) =====
    # Scan multi-image posts for casino/crypto scam screenshots.
    # Fail-open: on API errors we do NOT delete the message.
    if (
        not is_spam_exempt(message.author)
        and message.attachments
        and not message.author.bot
    ):
        try:
            is_scam, scam_detail = await scan_message(message, groq_client)
        except Exception as exc:
            print(f"scam_image_guard: unexpected error: {exc}")
            is_scam, scam_detail = False, ""
        if is_scam:
            try:
                await message.delete()
            except Exception:
                pass
            log_violation(
                "scam_image",
                message.author,
                message.channel,
                scam_detail or "(scam image)",
            )
            try:
                await message.channel.send(
                    f"{message.author.mention} ตรวจพบรูปสแปม/หลอกลวง จึงลบข้อความแล้ว",
                    delete_after=8,
                )
            except Exception:
                pass
            if LOG_CHANNEL_ID:
                log_channel = bot.get_channel(LOG_CHANNEL_ID)
                if log_channel:
                    try:
                        await log_channel.send(
                            f"🛑 **Scam Image**\n"
                            f"👤 {message.author.mention}\n"
                            f"📍 {message.channel.mention}\n"
                            f"📄 {scam_detail[:500]}"
                        )
                    except Exception:
                        pass
            return

    if message.channel.id in AI_CHANNELS and not message.author.bot:
        ai_lang = AI_CHANNELS[message.channel.id]
        await handle_ai_reply(message, ai_lang)
        return

    # FEATURE: reply with AI even outside a designated AI channel whenever
    # someone @-mentions the bot directly, so people can get a reply "in
    # the room" they're already in instead of only in a dedicated AI
    # channel set up via /setai. The language of the reply is picked based
    # on the language the user typed in: Thai text -> "th" persona,
    # English/anything else -> "en" persona.
    if (
        not message.author.bot
        and not message.mention_everyone
        and bot.user in message.mentions
    ):
        if message.guild:
            me = message.guild.me
            if me and not message.channel.permissions_for(me).send_messages:
                return

        mention_text = message.content or ""
        if bot.user:
            # count=1: only drop the FIRST mention of the bot (the one that
            # triggered this handler). If the bot is tagged again later in
            # the same message, that later mention stays in the text and is
            # still passed along/considered, instead of being silently
            # stripped out along with the first one.
            mention_text = re.sub(
                rf"<@!?{bot.user.id}>", "", mention_text, count=1
            ).strip()

        detected_lang = detect_reply_lang(mention_text)
        await handle_ai_reply(message, detected_lang)
        return

    await bot.process_commands(message)


@bot.event
async def on_message_edit(before, after):
    if not SYSTEM_ENABLED or after.author.bot:
        return
    # BUGFIX: this used to only re-check for a Discord link when a NEW embed
    # appeared on the edit (`after.embeds and not before.embeds`). Many
    # Discord links (discord.gg invites in particular) never generate a
    # preview embed at all, so someone could send a harmless message and then
    # edit in a discord.gg link and it would never get caught. Now the edited
    # text itself is always checked, regardless of embeds.
    if discord_link_pattern.search(after.content or ""):
        try:
            await after.delete()
        except Exception:
            pass
        log_violation("discord_link_edit", after.author, after.channel, after.content)
        await after.channel.send(
            f"{after.author.mention} ไม่อนุญาตให้ส่งลิงค์ Discord", delete_after=5
        )
        if LOG_CHANNEL_ID:
            log_channel = bot.get_channel(LOG_CHANNEL_ID)
            if log_channel:
                await log_channel.send(
                    f"🔗 Discord Link (แก้ไขข้อความ)\n👤 {after.author.mention}\n💬 {after.content}"
                )
        return

    # BUGFIX: on_message_edit previously only ever re-checked Discord links.
    # A user could send a clean message, get it past the bad_words / single
    # bad-word filters, and then edit in a bad word afterwards and it would
    # never get caught, because those filters only ran in on_message. Now
    # edited content is run back through the same bad-word check used for
    # new messages.
    matched, _word = contains_bad_word(after.content or "", single_bad_words, bad_words)
    if matched:
        try:
            await after.delete()
        except Exception:
            pass
        log_violation("bad_word_edit", after.author, after.channel, after.content)
        await after.channel.send(f"{after.author.mention} ใช้คำสุภาพหน่อย", delete_after=5)
        if LOG_CHANNEL_ID:
            log_channel = bot.get_channel(LOG_CHANNEL_ID)
            if log_channel:
                await log_channel.send(
                    f"🚫 คำหยาบ (แก้ไขข้อความ)\n👤 {after.author.mention}\n💬 {after.content}"
                )


@bot.event
async def on_voice_state_update(member, before, after):
    if before.channel and before.channel != after.channel:
        await kick_bots_if_no_humans(before.channel)
    if after.channel and after.channel != before.channel:
        await kick_bots_if_no_humans(after.channel)

    if not SYSTEM_ENABLED or member.bot or member.id in OWNER_IDS:
        return

    if before.channel is None and after.channel is not None:
        active_voice_sessions[member.id] = time.time()
    elif before.channel is not None and after.channel is None:
        start = active_voice_sessions.pop(member.id, None)
        if start:
            add_voice_time(member.id, time.time() - start)

    # NOTE: mic mute/unmute toggling no longer triggers a timeout — users can
    # turn their mic on/off as much as they want without being punished.

    if before.channel != after.channel and after.channel:
        if check_spam(voice_join_spam, member.id, 5, 7):
            await do_timeout(member, 60, "ย้ายห้องรัว")


# ===== REACTION EVENTS =====
@bot.event
async def on_raw_reaction_add(payload):
    if payload.member is None or payload.member.bot:
        return

    emoji = str(payload.emoji)
    if emoji not in ROLE_MAP:
        return

    guild = bot.get_guild(payload.guild_id)
    if guild is None:
        return
    member = payload.member

    role = await get_or_create_role(guild, ROLE_MAP[emoji])
    await member.add_roles(role)


@bot.event
async def on_raw_reaction_remove(payload):
    emoji = str(payload.emoji)
    if emoji not in ROLE_MAP:
        return

    guild = bot.get_guild(payload.guild_id)
    if guild is None:
        return
    member = guild.get_member(payload.user_id)
    if not member:
        return

    role = discord.utils.get(guild.roles, name=ROLE_MAP[emoji])
    if role:
        await member.remove_roles(role)


# ===== QUIZ =====
QUIZ_QUESTIONS = [
    {
        "q": "ถ้ามีวันหยุด 1 วัน คุณจะเลือก…",
        "a": "นอนขดในผ้าห่ม",
        "b": "ออกไปเที่ยว",
        "c": "เล่นกับเพื่อน",
        "d": "หาอะไรอร่อยกิน",
    },
    {
        "q": "คุณชอบอากาศแบบไหนที่สุด?",
        "a": "หนาวเย็น",
        "b": "ลมสบาย",
        "c": "ฝนตก",
        "d": "แดดอุ่น",
    },
    {
        "q": "เวลาเขิน คุณมักจะ…",
        "a": "เงียบ",
        "b": "หัวเราะกลบ",
        "c": "หลบหน้า",
        "d": "แกล้งทำปกติ",
    },
    {"q": "ถ้ามีคนชม คุณจะ…", "a": "ยิ้มเขิน", "b": "ดีใจมาก", "c": "ทำเป็นไม่สน", "d": "ชมกลับ"},
    {
        "q": "คุณชอบกินอะไรตอนดึก?",
        "a": "ของหวาน",
        "b": "ชานม",
        "c": "ของทอด",
        "d": "อะไรง่าย ๆ",
    },
    {
        "q": "ถ้าหลงทาง คุณจะ…",
        "a": "เปิดแผนที่",
        "b": "ถามคน",
        "c": "เดินมั่ว",
        "d": "ชิล ๆ เดี๋ยวก็เจอ",
    },
    {
        "q": "คุณชอบอยู่ตรงไหนมากที่สุด?",
        "a": "ห้องตัวเอง",
        "b": "ธรรมชาติ",
        "c": "คาเฟ่",
        "d": "ที่คนเยอะ",
    },
    {"q": "เวลาง่วง คุณจะ…", "a": "นอนทันที", "b": "ฝืนต่อ", "c": "กินกาแฟ", "d": "เล่นมือถือ"},
    {"q": "คุณชอบสีอะไร?", "a": "ฟ้า", "b": "ชมพู", "c": "ดำ", "d": "เขียว"},
    {
        "q": "ถ้ามีพลังพิเศษ อยากได้อะไร?",
        "a": "บินได้",
        "b": "หายตัว",
        "c": "คุยกับสัตว์",
        "d": "วิ่งเร็ว",
    },
    {
        "q": "คุณเป็นคนแบบไหนเวลาอยู่กับเพื่อน?",
        "a": "ตัวฮา",
        "b": "สายฟัง",
        "c": "สายเงียบ",
        "d": "สายป่วน",
    },
    {
        "q": "ถ้ามีขนปุกปุย คุณคิดว่าจะ…",
        "a": "นุ่มมาก",
        "b": "ฟูสุด ๆ",
        "c": "อบอุ่น",
        "d": "กอดสบาย",
    },
    {
        "q": "คุณชอบกลางวันหรือกลางคืน?",
        "a": "กลางคืน",
        "b": "กลางวัน",
        "c": "เย็น ๆ",
        "d": "ฝนตกดีที่สุด",
    },
    {
        "q": "ถ้าได้ไปเที่ยวฟรี คุณจะเลือก…",
        "a": "ญี่ปุ่น",
        "b": "ภูเขา",
        "c": "ทะเล",
        "d": "สวนสัตว์",
    },
    {"q": "คุณชอบฟังเสียงอะไร?", "a": "ฝน", "b": "คลื่นทะเล", "c": "เพลง", "d": "เสียงลม"},
    {
        "q": "เวลาหิวจัด คุณจะ…",
        "a": "หงุดหงิด",
        "b": "หาอะไรกินทันที",
        "c": "อดทน",
        "d": "กินทุกอย่าง",
    },
    {"q": "คุณชอบของแบบไหน?", "a": "นุ่มฟู", "b": "มินิมอล", "c": "แปลก ๆ", "d": "มีสีสัน"},
    {
        "q": "ถ้าต้องเลี้ยงสัตว์ จะเลือก…",
        "a": "แมว",
        "b": "สุนัข",
        "c": "กระต่าย",
        "d": "แฮมสเตอร์",
    },
    {"q": "คุณชอบฤดูอะไร?", "a": "หนาว", "b": "ฝน", "c": "ร้อน", "d": "ปลายปี"},
    {
        "q": "เวลาเศร้า คุณมักจะ…",
        "a": "นอน",
        "b": "ฟังเพลง",
        "c": "คุยกับคนสนิท",
        "d": "อยู่คนเดียว",
    },
    {"q": "คุณชอบขนมอะไร?", "a": "เค้ก", "b": "ช็อกโกแลต", "c": "คุกกี้", "d": "ไอติม"},
    {
        "q": "ถ้าเจอเรื่องตื่นเต้น คุณจะ…",
        "a": "ลุย",
        "b": "กลัวนิดหน่อย",
        "c": "ตื่นเต้นมาก",
        "d": "ดูสถานการณ์",
    },
    {"q": "เพื่อนมักเรียกคุณว่า…", "a": "น่ารัก", "b": "เพี้ยน", "c": "ใจดี", "d": "ขี้เกียจ"},
    {
        "q": "คุณชอบใส่เสื้อผ้าแบบไหน?",
        "a": "ตัวใหญ่ ๆ",
        "b": "สบาย ๆ",
        "c": "เท่ ๆ",
        "d": "น่ารัก",
    },
    {
        "q": "ถ้ามีบ้านในฝัน จะเป็น…",
        "a": "บ้านไม้",
        "b": "บ้านกลางป่า",
        "c": "คอนโด",
        "d": "บ้านเล็กอบอุ่น",
    },
    {
        "q": "คุณชอบทำอะไรตอนฝนตก?",
        "a": "นอน",
        "b": "ดูหนัง",
        "c": "กินของอร่อย",
        "d": "ฟังเพลง",
    },
    {"q": "คุณชอบเครื่องดื่มอะไร?", "a": "โกโก้", "b": "ชานม", "c": "กาแฟ", "d": "น้ำผลไม้"},
    {"q": "ถ้ามีคนแกล้ง คุณจะ…", "a": "งอน", "b": "แกล้งกลับ", "c": "หัวเราะ", "d": "เดินหนี"},
    {
        "q": "คุณชอบสถานที่เงียบไหม?",
        "a": "ชอบมาก",
        "b": "ชอบนิดหน่อย",
        "c": "ไม่ชอบ",
        "d": "แล้วแต่อารมณ์",
    },
    {
        "q": "เวลามีความสุข คุณจะ…",
        "a": "ยิ้ม",
        "b": "กระโดดโลดเต้น",
        "c": "แชร์ให้คนอื่น",
        "d": "เก็บไว้คนเดียว",
    },
    {"q": "คุณชอบเล่นอะไร?", "a": "เกม", "b": "กีฬา", "c": "วาดรูป", "d": "ดูคลิป"},
    {
        "q": "ถ้าได้กินของอร่อย คุณจะ…",
        "a": "กินช้า ๆ",
        "b": "กินเร็ว",
        "c": "แบ่งเพื่อน",
        "d": "ซื้อเพิ่ม",
    },
    {"q": "คุณชอบอะไรในตัวเอง?", "a": "ใจดี", "b": "ตลก", "c": "ฉลาด", "d": "ขี้อ้อน"},
    {
        "q": "ถ้ามีหิมะตก คุณจะ…",
        "a": "นอนดู",
        "b": "ออกไปเล่น",
        "c": "ถ่ายรูป",
        "d": "ทำโกโก้ร้อน",
    },
    {
        "q": "คุณชอบเดินทางไหม?",
        "a": "มาก",
        "b": "นิดหน่อย",
        "c": "ไม่ค่อย",
        "d": "แล้วแต่คนไปด้วย",
    },
    {
        "q": "ถ้าเจอสัตว์น่ารัก คุณจะ…",
        "a": "อยากกอด",
        "b": "ถ่ายรูป",
        "c": "เล่นด้วย",
        "d": "ยืนดู",
    },
    {"q": "คุณชอบอะไรที่เป็น…", "a": "ฟู ๆ", "b": "หอม ๆ", "c": "วิบวับ", "d": "อบอุ่น"},
    {
        "q": "คุณเป็นคนติดบ้านไหม?",
        "a": "มาก",
        "b": "บางครั้ง",
        "c": "ไม่เลย",
        "d": "แล้วแต่อารมณ์",
    },
    {
        "q": "ถ้าต้องเลือกเตียง จะเลือก…",
        "a": "นุ่มสุด",
        "b": "ใหญ่สุด",
        "c": "อุ่นสุด",
        "d": "เรียบง่าย",
    },
    {
        "q": "คุณชอบเทศกาลอะไร?",
        "a": "คริสต์มาส",
        "b": "ปีใหม่",
        "c": "ฮาโลวีน",
        "d": "สงกรานต์",
    },
    {"q": "เวลามีคนกอด คุณจะ…", "a": "กอดกลับ", "b": "เขิน", "c": "นิ่ง", "d": "ยิ้ม"},
    {
        "q": "คุณชอบพระจันทร์ไหม?",
        "a": "มาก",
        "b": "เฉย ๆ",
        "c": "ชอบถ่ายรูป",
        "d": "ชอบตอนคืนเงียบ",
    },
    {"q": "ถ้าเป็นสัตว์ คุณอยากมีอะไร?", "a": "หูฟู", "b": "หางนุ่ม", "c": "ขนหนา", "d": "ตากลม"},
    {"q": "คุณชอบเพลงแนวไหน?", "a": "ชิล", "b": "สดใส", "c": "เศร้า", "d": "มันส์"},
    {
        "q": "ถ้าต้องอยู่บนเกาะ คุณจะ…",
        "a": "หาอาหาร",
        "b": "สร้างบ้าน",
        "c": "เล่นน้ำ",
        "d": "นอนพัก",
    },
    {"q": "คุณชอบกินตอนเวลาไหน?", "a": "ดึก", "b": "เช้า", "c": "ทั้งวัน", "d": "ตอนดูหนัง"},
    {"q": "เวลามีคนสนใจ คุณจะ…", "a": "ดีใจ", "b": "เขิน", "c": "ทำเฉย", "d": "แกล้งป่วน"},
    {"q": "คุณชอบกลิ่นอะไร?", "a": "ฝน", "b": "ขนม", "c": "กาแฟ", "d": "ดอกไม้"},
    {
        "q": "ถ้าได้แปลงร่างเป็นสัตว์ 1 วัน คุณจะ…",
        "a": "วิ่งเล่น",
        "b": "นอนทั้งวัน",
        "c": "สำรวจโลก",
        "d": "หาอะไรกิน",
    },
    {
        "q": "คุณคิดว่าตัวเองเหมือนอะไรที่สุด?",
        "a": "ก้อนเมฆ",
        "b": "เปลวไฟ",
        "c": "สายลม",
        "d": "ตุ๊กตาขนฟู",
    },
    {
        "q": "ถ้าได้เลือกเสียงร้องของสัตว์ อยากมีเสียงแบบไหน?",
        "a": "เสียงเบา นุ่มนวล",
        "b": "เสียงดังฟังชัด",
        "c": "เสียงแปลกเป็นเอกลักษณ์",
        "d": "แทบไม่ส่งเสียง เงียบขรึม",
    },
    {
        "q": "เวลาต้องล่าเหยื่อ/หาอาหาร คุณจะ…",
        "a": "ซุ่มรอจังหวะเงียบ ๆ",
        "b": "วิ่งไล่ล่าเต็มที่",
        "c": "ใช้ไหวพริบล่อเหยื่อ",
        "d": "รวมกลุ่มช่วยกันล่า",
    },
    {
        "q": "ถ้าต้องเลือกที่อยู่อาศัยของสัตว์ จะเลือก…",
        "a": "โพรงใต้ดินอุ่น ๆ",
        "b": "ป่าดงดิบกว้างใหญ่",
        "c": "ยอดต้นไม้สูง",
        "d": "ริมน้ำเย็นสบาย",
    },
    {
        "q": "คุณเป็นสัตว์สังคมแค่ไหน?",
        "a": "ชอบอยู่เป็นฝูง",
        "b": "อยู่เป็นคู่ก็พอ",
        "c": "ชอบอยู่ตัวเดียวอิสระ",
        "d": "แล้วแต่วันแล้วแต่อารมณ์",
    },
    {
        "q": "เวลารู้สึกถูกคุกคาม คุณจะ…",
        "a": "หลบซ่อนเงียบ ๆ",
        "b": "ขู่ให้กลัวก่อน",
        "c": "สู้กลับทันที",
        "d": "วิ่งหนีให้ไวที่สุด",
    },
]


ANIMAL_RESULTS = {
    ("a", "b"): (
        "🐼 แพนด้า",
        "คุณสุขุม เงียบสงบ แต่ชอบอยู่ใกล้คนที่รัก มีเสน่ห์อ่อนโยนที่ทำให้คนอยากเข้าหา",
    ),
    ("a", "c"): ("🐱 แมว", "คุณทำเป็นไม่สน แต่น่ารักในแบบของตัวเอง ใครได้ใกล้ชิดจะรู้ว่าคุณอบอุ่นมาก"),
    ("a", "d"): (
        "🦉 นกฮูก",
        "คุณชอบอยู่คนเดียว ฉลาดและสังเกตทุกอย่างรอบข้าง คนมักขอคำปรึกษาจากคุณเสมอ",
    ),
    ("b", "a"): ("🐬 โลมา", "คุณร่าเริง ชอบเข้าสังคม และเป็นมิตรกับทุกคน อยู่ด้วยแล้วรู้สึกสบายใจเสมอ"),
    ("b", "c"): ("🦊 จิ้งจอก", "คุณร่าเริง ฉลาด และมีเสน่ห์ดึงดูด เป็นคนที่ทำให้ทุกบรรยากาศสนุกขึ้นได้"),
    ("b", "d"): ("🐺 หมาป่า", "คุณกล้าหาญ รักอิสระ และมีพลังงานสูง ชอบผจญภัยและไม่กลัวความท้าทาย"),
    ("c", "a"): (
        "🐰 กระต่าย",
        "คุณน่ารัก ขี้อาย แต่อบอุ่นและใจดีมาก คนรอบข้างรู้สึกอบอุ่นเมื่ออยู่ใกล้คุณและคุณชอบตอก",
    ),
    ("c", "b"): ("🦁 สิงโต", "คุณเป็นผู้นำโดยธรรมชาติ ชอบอยู่กับหมู่คณะ และมีพลังงานที่ดึงดูดคนรอบข้าง"),
    ("c", "d"): ("🐸 กบ", "คุณสนุกสนาน ไม่แคร์สายตาคนอื่น และมีอารมณ์ขันที่ทำให้ทุกคนหัวเราะได้เสมอ"),
    ("d", "a"): (
        "🐯 เสือโคร่ง",
        "คุณมีพลัง สุขุม และน่าเกรงขาม แต่ลึก ๆ แล้วมีความอ่อนโยนที่คนใกล้ชิดเท่านั้นจะรู้",
    ),
    ("d", "b"): (
        "🦋 ผีเสื้อ",
        "คุณรักอิสระ ชอบเดินทาง และสังคม เปลี่ยนแปลงอยู่เสมอและสวยงามในทุกช่วงชีวิต",
    ),
    ("d", "c"): (
        "🐲 มังกร",
        "คุณลึกลับ มีเอกลักษณ์ กล้าแสดงออก และมักทำสิ่งที่ไม่เหมือนใคร — น่าหลงใหลมาก",
    ),
}

ANIMAL_ROLE_NAMES = {animal for animal, _desc in ANIMAL_RESULTS.values()}

quiz_sessions = {}

QUIZ_PROFILE_GUIDE = {
    "a": "อ่อนโยน สุขุม รักความสบายและความอบอุ่น",
    "b": "เป็นมิตร ร่าเริง ชอบเข้าสังคมและแบ่งปัน",
    "c": "ขี้เล่น แปลกใหม่ มีอารมณ์ขันและความคิดสร้างสรรค์",
    "d": "กล้าหาญ รักอิสระ ลึกลับและชอบผจญภัย",
}


from ai_commands import register_ai_commands
register_ai_commands(bot, globals())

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


from role_commands import register_role_commands
register_role_commands(bot, globals())

@bot.tree.command(name="setlog", description="ตั้งห้อง log (เจ้าของเท่านั้น)")
@app_commands.describe(channel="เลือกห้องที่ต้องการ (แสดงเฉพาะห้องที่บอทเข้าได้)")
async def setlog(interaction: discord.Interaction, channel: str):
    global LOG_CHANNEL_ID
    if interaction.user.id not in OWNER_IDS:
        return await interaction.response.send_message("เฉพาะแอดมิน", ephemeral=True)
    ch = interaction.guild.get_channel(int(channel))
    if not ch:
        return await interaction.response.send_message("❌ ไม่พบห้องนี้", ephemeral=True)
    LOG_CHANNEL_ID = ch.id
    cfg = load_config()
    cfg["log_channel_id"] = ch.id
    save_config(cfg)
    await interaction.response.send_message(
        f"✅ ตั้งห้อง log เป็น {ch.mention} แล้ว", ephemeral=True
    )


@setlog.autocomplete("channel")
async def setlog_channel_autocomplete(interaction: discord.Interaction, current: str):
    channels = bot_accessible_channels(interaction)
    return [
        app_commands.Choice(name=f"#{ch.name}", value=str(ch.id))
        for ch in channels
        if current.lower() in ch.name.lower()
    ][:25]


@bot.tree.command(name="system_on")
async def system_on(interaction: discord.Interaction):
    global SYSTEM_ENABLED
    if interaction.user.id not in OWNER_IDS:
        return await interaction.response.send_message("เฉพาะแอดมิน", ephemeral=True)

    SYSTEM_ENABLED = True
    await interaction.response.send_message("เปิดระบบแล้ว", ephemeral=True)


@bot.tree.command(name="system_off")
async def system_off(interaction: discord.Interaction):
    global SYSTEM_ENABLED
    if interaction.user.id not in OWNER_IDS:
        return await interaction.response.send_message("เฉพาะแอดมิน", ephemeral=True)

    SYSTEM_ENABLED = False
    await interaction.response.send_message("ปิดระบบแล้ว", ephemeral=True)


# ===== BOT LEAVE ALL SERVERS WITHOUT THE OWNER =====
class BotOutAllServerConfirmView(discord.ui.View):
    def __init__(self, owner_id: int, targets: list[discord.Guild]):
        super().__init__(timeout=60)
        self.owner_id = owner_id
        self.targets = targets

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("เฉพาะเจ้าของเท่านั้น", ephemeral=True)
            return False
        return True

    @discord.ui.button(
        label="✅ ยืนยัน ออกจากกลุ่มที่ไม่มีเจ้าของ", style=discord.ButtonStyle.danger
    )
    async def confirm(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await interaction.response.defer(ephemeral=True)
        self.stop()

        left = 0
        failed = 0
        left_names = []

        for guild in self.targets:
            try:
                name = guild.name
                await guild.leave()
                left += 1
                left_names.append(name)
            except Exception as e:
                failed += 1
                print(f"botoutallserver: failed to leave {guild.name}: {e}")

        result = f"✅ ออกจากกลุ่มที่ไม่มีเจ้าของทั้งหมด {left} กลุ่มแล้ว"
        if failed:
            result += f" (ล้มเหลว {failed} กลุ่ม)"

        try:
            await interaction.followup.send(result, ephemeral=True)
        except Exception:
            # interaction's guild itself may have just been left, followup
            # may fail; that's fine, the action already completed.
            pass

    @discord.ui.button(
        label="🔗 ส่งลิงค์เชิญแทน (ไม่ออก)", style=discord.ButtonStyle.primary
    )
    async def send_links(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        # ไม่ออกจากกลุ่มไหนเลย แค่สร้างลิงค์เชิญของแต่ละกลุ่มที่ไม่มีเจ้าของ
        # แล้วรวมส่งเป็นไฟล์เดียวในห้องที่สั่งคำสั่งนี้
        await interaction.response.defer(ephemeral=True)
        self.stop()

        lines: list[str] = []
        failed_names: list[str] = []

        for guild in self.targets:
            me = guild.me or guild.get_member(bot.user.id)
            invite_url = None

            candidates: list[discord.TextChannel] = []
            if guild.rules_channel:
                candidates.append(guild.rules_channel)
            if guild.system_channel and guild.system_channel not in candidates:
                candidates.append(guild.system_channel)
            candidates.extend(ch for ch in guild.text_channels if ch not in candidates)

            if me:
                for ch in candidates:
                    perms = ch.permissions_for(me)
                    if not (perms.create_instant_invite and perms.view_channel):
                        continue
                    try:
                        invite = await ch.create_invite(
                            max_age=0,
                            reason=f"สร้างลิงค์เชิญโดยเจ้าของบอท {interaction.user} ({interaction.user.id})",
                        )
                        invite_url = str(invite)
                        break
                    except (discord.Forbidden, discord.HTTPException):
                        continue

            if invite_url:
                lines.append(f"{guild.name} ({guild.id}): {invite_url}")
            else:
                failed_names.append(f"{guild.name} ({guild.id})")

        content_lines = list(lines)
        if failed_names:
            content_lines.append("")
            content_lines.append("สร้างลิงค์ไม่สำเร็จ (บอทไม่มีสิทธิ์สร้างคำเชิญในห้องใดเลย):")
            content_lines.extend(failed_names)

        text = "\n".join(content_lines) if content_lines else "ไม่พบเซิร์ฟเวอร์ที่จะสร้างลิงค์"
        file = discord.File(
            io.BytesIO(text.encode("utf-8")), filename="server_invites.txt"
        )

        try:
            await interaction.channel.send(
                f"🔗 ลิงค์เชิญของเซิร์ฟเวอร์ที่ไม่มีเจ้าของบอท ({len(lines)}/{len(self.targets)} กลุ่ม) "
                "— บอทยังไม่ได้ออกจากกลุ่มไหนทั้งนั้น",
                file=file,
            )
            await interaction.followup.send("✅ ส่งไฟล์ลิงค์เชิญในห้องนี้แล้ว", ephemeral=True)
        except Exception as e:
            print(f"botoutallserver: failed to send invite file: {e}")
            try:
                await interaction.followup.send(f"❌ ส่งไฟล์ไม่สำเร็จ: {e}", ephemeral=True)
            except Exception:
                pass

    @discord.ui.button(label="❌ ยกเลิก", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.stop()
        await interaction.response.edit_message(content="❌ ยกเลิกแล้ว", view=None)


@bot.tree.command(
    name="botoutallserver",
    description="ให้บอทออกจากเซิร์ฟเวอร์ที่ไม่มีเจ้าของบอทอยู่ หรือส่งลิงค์เชิญแทน (เจ้าของเท่านั้น)",
)
async def botoutallserver(interaction: discord.Interaction):
    if interaction.user.id not in OWNER_IDS:
        return await interaction.response.send_message(
            "❌ เฉพาะเจ้าของเท่านั้น", ephemeral=True
        )

    await interaction.response.defer(ephemeral=True)

    # เช็คทุกกลุ่มที่บอทอยู่ตอนนี้ แล้วเก็บเฉพาะกลุ่มที่ไม่มีเจ้าของบอทอยู่
    all_guilds = list(bot.guilds)
    targets: list[discord.Guild] = []
    for guild in all_guilds:
        present = await is_owner_present(guild)
        if not present:
            targets.append(guild)

    if not targets:
        return await interaction.followup.send(
            "ℹ️ ไม่พบเซิร์ฟเวอร์ที่ไม่มีเจ้าของบอทอยู่ — ไม่ต้องออกจากที่ไหนเลยครับ",
            ephemeral=True,
        )

    preview_names = "\n".join(f"• {g.name} (`{g.id}`)" for g in targets[:20])
    if len(targets) > 20:
        preview_names += f"\n...และอีก {len(targets) - 20} กลุ่ม"

    embed = discord.Embed(
        title="⚠️ เซิร์ฟเวอร์ที่ไม่มีเจ้าของบอทอยู่",
        description=(
            f"พบเซิร์ฟเวอร์ **{len(targets)} กลุ่ม** (จากทั้งหมด {len(all_guilds)} กลุ่มที่อยู่ตอนนี้) "
            f"ที่ไม่พบเจ้าของบอทอยู่ในกลุ่ม:\n\n{preview_names}\n\n"
            "เลือกได้ว่าจะให้บอท **ออกจากกลุ่มเหล่านี้** หรือแค่ **ส่งลิงค์เชิญของแต่ละกลุ่มมาเป็นไฟล์** "
            "(บอทจะยังไม่ออกจากไหนทั้งนั้น) ในห้องนี้แทน\n\n"
            "**คุณต้องการให้ทำอะไร?**"
        ),
        color=discord.Color.orange(),
    )
    view = BotOutAllServerConfirmView(interaction.user.id, targets)
    await interaction.followup.send(embed=embed, view=view, ephemeral=True)


# ===== MOVE SELF =====
from voice_commands import register_voice_commands
register_voice_commands(bot, globals())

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


@bot.tree.command(
    name="other",
    description="คู่มือการใช้คำสั่งทั้งหมดสำหรับสมาชิกใหม่",
)
async def other(interaction: discord.Interaction):
    """แสดงคู่มือคำสั่งหลักของ Sun แบ่งเป็นหมวดหมู่"""
    pages = [
        discord.Embed(
            title="📘 คู่มือ Sun — คำสั่งทั่วไปและ AI",
            description=(
                "• `/quiz` — เริ่มแบบทดสอบ AI 10 ข้อเพื่อทายสัตว์และรับ role\n"
                "• `/setai channel language` — ตั้งห้องสำหรับถาม AI และเลือกภาษา\n"
                "• `/unsetai channel` — ยกเลิกห้อง AI ที่ตั้งไว้\n"
                "• `/clearai` — ล้างประวัติ AI ของตัวเองในห้องนี้\n"
                "• `/studynow` — ส่งประโยคภาษาอังกฤษประจำวัน (เจ้าของเท่านั้น)\n"
                "• `/phpnow` — ส่งโค้ด PHP ประจำวัน (เจ้าของเท่านั้น)\n"
                "• `/webnow` — ส่งโค้ด HTML/CSS/JS ประจำวัน (เจ้าของเท่านั้น)"
            ),
            color=discord.Color.blurple(),
        ),
        discord.Embed(
            title="📝 คู่มือ Sun — ฟอร์มและข้อความต้อนรับ/ลา",
            description=(
                "• `/welcome_setup` — ตั้งค่าการ์ดต้อนรับสมาชิกใหม่\n"
                "• `/welcome_preview` — ดูตัวอย่างการ์ดต้อนรับ\n"
                "• `/welcome_config` — ดูการตั้งค่าการ์ดต้อนรับ\n"
                "• `/welcome_disable` — ปิดการ์ดต้อนรับ\n"
                "• `/leave_setup` — ตั้งค่าการ์ดลาออกจากเซิร์ฟเวอร์\n"
                "• `/leave_preview` — ดูตัวอย่างการ์ดลา\n"
                "• `/leave_config` — ดูการตั้งค่าการ์ดลา\n"
                "• `/leave_disable` — ปิดการ์ดลา\n"
                "• `/setup_form` — สร้างฟอร์มแบบครบขั้นตอน\n"
                "• `/form_create` — สร้างฟอร์มใหม่\n"
                "• `/form_edit` — แก้หัวข้อ คำอธิบาย หรือรูปฟอร์ม\n"
                "• `/form_questions` — แก้คำถามของฟอร์ม (สูงสุด 5 ข้อ)\n"
                "• `/form_panel` — โพสต์แผงฟอร์ม\n"
                "• `/form_list` — ดูรายการฟอร์ม\n"
                "• `/form_delete` — ลบฟอร์มและแผง\n"
                "• `/setcharacter` — เปิดฟอร์มตัวละคร\n"
                "• `/setcharacter_questions` — แก้คำถามฟอร์มตัวละคร\n"
                "• `/from_member` — ตั้งแผงลงทะเบียนสมาชิกและมอบ role\n"
                "• `/setcharacter_role` — คำสั่งเก่า แนะนำใช้ /from_member\n"
                "• `/removecharacter_panel` — ลบแผงฟอร์มตัวละคร"
            ),
            color=discord.Color.blurple(),
        ),
        discord.Embed(
            title="🛡️ คู่มือ Sun — Role และการดูแลสมาชิก",
            description=(
                "• `/role_profiles` — แสดงรูปโปรไฟล์สมาชิกใน role ที่เลือก\n"
                "• `/backup_roles member` — สำรอง Role แล้วลบ Role ที่จัดการได้ (เจ้าของเท่านั้น)\n"
                "• `/restore_roles member` — คืน Role จาก JSON (เจ้าของเท่านั้น)\n"
                "• `/check_roles member` — ตรวจสอบข้อมูลสำรอง Role (เจ้าของเท่านั้น)\n"
                "• `/role_add member role` — เพิ่ม role ให้สมาชิก (เจ้าของเท่านั้น)\n"
                "• `/role_remove member role` — ลบ role จากสมาชิก (เจ้าของเท่านั้น)\n"
                "• `/role_add_all` — เพิ่ม role ให้สมาชิกทั้งหมด (เจ้าของเท่านั้น)\n"
                "• `/role_remove_all` — ลบ role จากสมาชิกทั้งหมด (เจ้าของเท่านั้น)\n"
                "• `/setup_roles` — ตั้งค่าระบบ reaction role (เจ้าของเท่านั้น)\n"
                "• `/clear_roles` — ล้าง role ที่ระบบสร้าง (เจ้าของเท่านั้น)\n"
                "• `/timeout member minutes` — timeout สมาชิก (เจ้าของเท่านั้น)\n"
                "• `/timeoutall minutes` — timeout สมาชิกที่บอทจัดการได้ (เจ้าของเท่านั้น)\n"
                "• `/kickall` — เตะสมาชิกทั้งหมด (เจ้าของเท่านั้น)\n"
                "• `/clear_channel` — ลบข้อความในช่องปัจจุบัน"
            ),
            color=discord.Color.blurple(),
        ),
        discord.Embed(
            title="🔊 คู่มือ Sun — เสียงและผู้ดูแลระบบ",
            description=(
                "• `/move channel` — ย้ายตัวเองเข้าสายเสียงที่เลือก\n"
                "• `/gather channel` — รวมสมาชิกจากทุกสายเสียง (เจ้าของหรือผู้มีสิทธิ์ Move Members)\n"
                "• `/join channel` — ให้บอทเข้าห้องเสียง\n"
                "• `/leave` — ให้บอทออกจากห้องเสียง\n"
                "• `/calltime member` — ดูเวลาสะสมในห้องเสียง\n"
                "• `/setlog channel` — ตั้งห้อง log (เจ้าของเท่านั้น)\n"
                "• `/system_on` — เปิดระบบ (เจ้าของเท่านั้น)\n"
                "• `/system_off` — ปิดระบบ (เจ้าของเท่านั้น)\n"
                "• `/botoutallserver` — จัดการการออกจากเซิร์ฟเวอร์ (เจ้าของเท่านั้น)\n\n"
                "**วิธีใช้:** พิมพ์ `/` แล้วเลือกคำสั่ง จากนั้นกรอกตัวเลือกที่ Discord แสดง "
                "คำสั่งที่มี member, role หรือ channel ให้เลือกจากรายการบนหน้าจอ\n\n"
                "**หมายเหตุ:** คำสั่งที่ระบุว่าเจ้าของเท่านั้นจะใช้ได้เฉพาะเจ้าของบอท"
            ),
            color=discord.Color.blurple(),
        ),
    ]
    await interaction.response.send_message(embeds=pages, ephemeral=True)


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit(
            "❌ ไม่พบ DISCORD_BOT_TOKEN หรือ DISCORD_TOKEN\n"
            "ใส่ในไฟล์ .env เช่น:\n"
            "  DISCORD_TOKEN=your_bot_token\n"
            "  GROQ_API_KEY=your_groq_api_key\n"
        )
    if not os.getenv("GROQ_API_KEY"):
        print(
            "⚠️ คำเตือน: ไม่พบ GROQ_API_KEY — ฟีเจอร์ AI / OCR สแปมรูปจะใช้ไม่ได้"
        )
    bot.run(TOKEN)
