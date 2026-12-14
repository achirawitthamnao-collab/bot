import json
import os
import urllib.error
import urllib.parse
import urllib.request
from flask import Flask, jsonify, request
from nacl.exceptions import BadSignatureError
from nacl.signing import VerifyKey

app = Flask(__name__)
API = "https://discord.com/api/v10"
APP_ID = os.getenv("BACKUP_APPLICATION_ID", "").strip()
PUBLIC_KEY = os.getenv("BACKUP_PUBLIC_KEY", "").strip()
TOKEN = os.getenv("BACKUP_BOT_TOKEN", "").strip()
OWNER_IDS = {x.strip() for x in os.getenv("OWNER_IDS", "").split(",") if x.strip()}
MAIN_READY_URL = os.getenv("MAIN_BOT_READY_URL", "").strip()
PUBLIC_CONFIG_TEXT = os.getenv("PUBLIC_CONFIG_TEXT", "ยังไม่ได้กำหนดข้อมูลการตั้งค่าสาธารณะ")

COMMANDS = [
    {"name": "help", "description": "แสดงคำสั่งสำรองที่ใช้ได้เมื่อบอทหลักออฟไลน์"},
    {"name": "status", "description": "ตรวจสอบสถานะระบบสำรองและ Gateway Bot"},
    {"name": "info", "description": "ข้อมูลเกี่ยวกับบอทและระบบสำรอง"},
    {"name": "other", "description": "คู่มือการใช้งานคำสั่งบอทสำหรับสมาชิกใหม่"},
    {"name": "config", "description": "ดูข้อมูลการตั้งค่าที่เปิดเผยได้"},
    {"name": "role_add", "description": "เพิ่ม role ให้สมาชิก (เจ้าของบอทเท่านั้น)", "options": [
        {"type": 6, "name": "member", "description": "สมาชิกเป้าหมาย", "required": True},
        {"type": 8, "name": "role", "description": "Role ที่ต้องการเพิ่ม", "required": True}]},
    {"name": "role_remove", "description": "ลบ role จากสมาชิก (เจ้าของบอทเท่านั้น)", "options": [
        {"type": 6, "name": "member", "description": "สมาชิกเป้าหมาย", "required": True},
        {"type": 8, "name": "role", "description": "Role ที่ต้องการลบ", "required": True}]},
]

GUIDE = (
    "**คู่มือเริ่มต้นใช้งานบอท**\n"
    "• /help — ดูรายการคำสั่งสำรอง\n"
    "• /status — ตรวจสอบระบบสำรองและ Gateway Bot\n"
    "• /info — อ่านข้อมูลเกี่ยวกับบอท\n"
    "• /other — เปิดคู่มือฉบับนี้\n"
    "• /config — ดูการตั้งค่าที่ผู้ดูแลอนุญาตให้เปิดเผย\n"
    "• /role_add member role — เพิ่ม role ให้สมาชิก (เจ้าของบอทเท่านั้น)\n"
    "• /role_remove member role — ลบ role จากสมาชิก (เจ้าของบอทเท่านั้น)\n\n"
    "**คำสั่งของบอทหลัก**\n"
    "บอทหลักมีคำสั่งเพิ่มเติมในกลุ่ม AI, แบบฟอร์มและสมัครสมาชิก, ข้อความต้อนรับ/ลา, "
    "จัดการเสียง, ดูแลสมาชิก และเครื่องมือผู้ดูแล คำสั่งเหล่านั้นต้องใช้ Gateway Bot หลักที่ออนไลน์อยู่ "
    "โปรดดูรายการคำสั่งของแอปบอทหลักในเมนู / ของ Discord เพื่อดูคำสั่งทั้งหมดที่เปิดใช้ในเซิร์ฟเวอร์\n\n"
    "**หมายเหตุ:** ระบบสำรองเป็น Discord Application แยกต่างหาก จึงต้องเชิญบอทสำรองเข้ามาในเซิร์ฟเวอร์ด้วย"
)

def api(method, path, payload=None, reason=None):
    if not TOKEN:
        raise RuntimeError("BACKUP_BOT_TOKEN is missing")
    data = None if payload is None else json.dumps(payload).encode()
    headers = {"Authorization": f"Bot {TOKEN}", "User-Agent": "Sun-Offline-Backup/1.0"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if reason:
        headers["X-Audit-Log-Reason"] = urllib.parse.quote(reason, safe="")
    req = urllib.request.Request(API + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=8) as response:
        raw = response.read()
        return json.loads(raw.decode()) if raw else None

def register_commands():
    if not APP_ID or not TOKEN:
        app.logger.warning("Command registration skipped: missing application ID or bot token")
        return
    req = urllib.request.Request(
        API + f"/applications/{APP_ID}/commands",
        data=json.dumps(COMMANDS).encode(),
        headers={"Authorization": f"Bot {TOKEN}", "Content-Type": "application/json"},
        method="PUT",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            app.logger.info("Registered %s backup commands", len(json.loads(response.read().decode())))
    except Exception:
        app.logger.exception("Backup command registration failed")

def reply(content):
    return jsonify({"type": 4, "data": {"content": content, "flags": 64}})

def options_of(interaction):
    return {x["name"]: x.get("value") for x in interaction.get("data", {}).get("options", [])}

def gateway_status():
    if not MAIN_READY_URL:
        return "ยังไม่ได้ตั้งค่า URL ตรวจ Gateway"
    try:
        req = urllib.request.Request(MAIN_READY_URL, headers={"User-Agent": "Sun-Offline-Backup/1.0"})
        with urllib.request.urlopen(req, timeout=5) as response:
            body = json.loads(response.read().decode())
            return "ออนไลน์" if response.status == 200 and body.get("discord_connected") is True else "ออฟไลน์"
    except Exception:
        return "ออฟไลน์หรือเซิร์ฟเวอร์หลักไม่ตอบสนอง"

def change_role(interaction, command):
    user_id = str(interaction.get("member", {}).get("user", {}).get("id", ""))
    guild_id = str(interaction.get("guild_id", ""))
    if not guild_id:
        return reply("คำสั่งนี้ใช้ได้เฉพาะในเซิร์ฟเวอร์")
    if user_id not in OWNER_IDS:
        return reply("❌ คำสั่งนี้ใช้ได้เฉพาะเจ้าของบอทเท่านั้น")
    opts = options_of(interaction)
    member_id, role_id = str(opts.get("member", "")), str(opts.get("role", ""))
    if not member_id or not role_id:
        return reply("❌ กรุณาเลือกสมาชิกและ role ให้ครบ")
    try:
        bot_user = api("GET", "/users/@me")
        bot_member = api("GET", f"/guilds/{guild_id}/members/{bot_user['id']}")
        roles = api("GET", f"/guilds/{guild_id}/roles")
        target = api("GET", f"/guilds/{guild_id}/members/{member_id}")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return reply("❌ ไม่พบสมาชิก หรือบอทสำรองไม่ได้อยู่ในเซิร์ฟเวอร์นี้")
        if exc.code == 403:
            return reply("❌ บอทสำรองไม่มีสิทธิ์อ่านข้อมูลหรือจัดการสมาชิก")
        app.logger.exception("Discord API error preparing role change")
        return reply("❌ ติดต่อ Discord ไม่สำเร็จ")
    except Exception:
        app.logger.exception("Could not prepare role change")
        return reply("❌ ระบบสำรองติดต่อ Discord ไม่สำเร็จ")

    role = next((r for r in roles if str(r["id"]) == role_id), None)
    if role is None:
        return reply("❌ ไม่พบ role นี้ในเซิร์ฟเวอร์")
    if role_id == guild_id or role.get("managed"):
        return reply("❌ ไม่สามารถจัดการ @everyone หรือ role ที่เชื่อมกับ integration ได้")
    bot_role_ids = set(map(str, bot_member.get("roles", [])))
    bot_top = max((r.get("position", 0) for r in roles if str(r["id"]) in bot_role_ids), default=-1)
    if role.get("position", 0) >= bot_top:
        return reply("❌ role นี้อยู่สูงกว่าหรือเท่ากับ role สูงสุดของบอทสำรอง")
    if not (int(bot_member.get("permissions", "0")) & (1 << 28)):
        return reply("❌ บอทสำรองยังไม่มีสิทธิ์ Manage Roles")
    has_role = role_id in set(map(str, target.get("roles", [])))
    adding = command == "role_add"
    if adding and has_role:
        return reply("ℹ️ สมาชิกมี role นี้อยู่แล้ว")
    if not adding and not has_role:
        return reply("ℹ️ สมาชิกไม่มี role นี้อยู่แล้ว")
    try:
        method = "PUT" if adding else "DELETE"
        api(method, f"/guilds/{guild_id}/members/{member_id}/roles/{role_id}",
            reason=f"{command} via Sun backup by owner {user_id}")
    except Exception:
        app.logger.exception("Role change failed")
        return reply("❌ เปลี่ยน role ไม่สำเร็จ ตรวจสิทธิ์และลำดับ role ของบอทสำรอง")
    return reply(("✅ เพิ่ม" if adding else "✅ ลบ") + f" role {role.get('name', role_id)} ให้สมาชิกเรียบร้อยแล้ว")

@app.get("/")
@app.get("/healthz")
def health():
    return jsonify({"service": "sun-offline-backup", "status": "ready"})

@app.post("/interactions")
def interactions():
    signature = request.headers.get("X-Signature-Ed25519", "")
    timestamp = request.headers.get("X-Signature-Timestamp", "")
    if not PUBLIC_KEY:
        return "Backup public key is not configured", 503
    try:
        VerifyKey(bytes.fromhex(PUBLIC_KEY)).verify(
            timestamp.encode() + request.get_data(), bytes.fromhex(signature))
    except (BadSignatureError, ValueError):
        return "Invalid request signature", 401
    interaction = request.get_json(silent=True) or {}
    if interaction.get("type") == 1:
        return jsonify({"type": 1})
    if interaction.get("type") != 2:
        return reply("ไม่รองรับ Interaction ประเภทนี้")
    command = interaction.get("data", {}).get("name", "")
    if command == "help":
        return reply("**Sun Backup Commands**\n" + "\n".join(
            f"• /{item['name']} — {item['description']}" for item in COMMANDS))
    if command == "other":
        return reply(GUIDE)
    if command == "status":
        return reply("**สถานะ Sun**\n• ระบบสำรอง: ออนไลน์\n• Gateway Bot: " + gateway_status())
    if command == "info":
        return reply("**Sun Discord Bot**\nระบบสำรองสำหรับคำสั่งพื้นฐานและจัดการ role เมื่อ Gateway Bot หลักออฟไลน์ ทำงานผ่าน Discord Interactions Endpoint แยกจาก Gateway")
    if command == "config":
        return reply("**การตั้งค่าที่เปิดเผยได้**\n" + PUBLIC_CONFIG_TEXT)
    if command in ("role_add", "role_remove"):
        return change_role(interaction, command)
    return reply("ไม่พบคำสั่งนี้ในระบบสำรอง")

if __name__ == "__main__":
    register_commands()
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "10000")), debug=False)
