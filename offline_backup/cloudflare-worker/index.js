const API = "https://discord.com/api/v10";
const ADMINISTRATOR_PERMISSION = 1n << 3n;
const MANAGE_ROLES_PERMISSION = 1n << 28n;
const EPHEMERAL = 64;

const GUIDE = [
  {
    title: "คู่มือ Sun — คำสั่งทั่วไปและ AI",
    description: [
      "/help — ดูคำสั่งสำรอง",
      "/status — เช็กระบบสำรองและ Gateway Bot",
      "/info — ข้อมูลบอท",
      "/other — คู่มือคำสั่งทั้งหมด",
      "/config — ดูการตั้งค่าที่เปิดเผยได้",
      "/setai channel language — ตั้งห้อง AI และภาษา",
      "/unsetai channel — ยกเลิกห้อง AI",
      "/clearai — ล้างประวัติ AI ของตัวเองในห้องนี้",
      "/quiz — เริ่มแบบทดสอบ AI เพื่อทายสัตว์และรับ role",
      "/studynow — ส่งประโยคภาษาอังกฤษประจำวัน (เจ้าของเท่านั้น)",
      "/phpnow — ส่งโค้ด PHP ประจำวัน (เจ้าของเท่านั้น)",
      "/webnow — ส่งโค้ด HTML/CSS/JS ประจำวัน (เจ้าของเท่านั้น)"
    ].join("\n")
  },
  {
    title: "คู่มือ Sun — ฟอร์มและข้อความต้อนรับ/ลา",
    description: [
      "/welcome_setup channel — ตั้งค่าการ์ดต้อนรับ",
      "/welcome_preview — ดูตัวอย่างการ์ดต้อนรับ",
      "/welcome_config — ดูค่าการ์ดต้อนรับ",
      "/welcome_disable — ปิดการ์ดต้อนรับ",
      "/leave_setup channel — ตั้งค่าการ์ดลา",
      "/leave_preview — ดูตัวอย่างการ์ดลา",
      "/leave_config — ดูค่าการ์ดลา",
      "/leave_disable — ปิดการ์ดลา",
      "/setup_form — สร้างฟอร์มพร้อมเลือกห้อง/role/รูป/คำถาม",
      "/form_create name — สร้างฟอร์มใหม่",
      "/form_edit form — แก้หัวข้อ คำอธิบาย หรือรูปฟอร์ม",
      "/form_questions form — แก้คำถาม (สูงสุด 5 ข้อ)",
      "/form_panel form channel — โพสต์แผงฟอร์ม",
      "/form_list — ดูฟอร์มทั้งหมด",
      "/form_delete form — ลบฟอร์มและแผง",
      "/setcharacter — เปิดฟอร์มตัวละคร",
      "/setcharacter_questions — ทางลัดแก้คำถามฟอร์มตัวละคร",
      "/from_member — ตั้งแผงลงทะเบียนสมาชิกและมอบ role",
      "/setcharacter_role — คำสั่งเก่า ใช้ /from_member แทน",
      "/removecharacter_panel — ลบแผงฟอร์มตัวละคร"
    ].join("\n")
  },
  {
    title: "คู่มือ Sun — Role, ดูแลสมาชิก และเสียง",
    description: [
      "/role_profiles role — ส่งรูปโปรไฟล์สมาชิกใน role นั้น",
      "/role_add member role — เพิ่ม role (เจ้าของบอทเท่านั้น)",
      "/role_remove member role — ลบ role (เจ้าของบอทเท่านั้น)",
      "/role_add_all role — เพิ่ม role ให้สมาชิกทั้งหมด (เจ้าของเท่านั้น)",
      "/role_remove_all role — ลบ role จากสมาชิกทั้งหมด (เจ้าของเท่านั้น)",
      "/setup_roles — ตั้งค่าระบบ reaction role",
      "/clear_roles — ล้าง role ที่สร้างโดยระบบ (เจ้าของเท่านั้น)",
      "/timeout member minutes — timeout สมาชิก (เจ้าของเท่านั้น)",
      "/timeoutall minutes — timeout สมาชิกที่บอทจัดการได้ (เจ้าของเท่านั้น)",
      "/kickall — เตะสมาชิกทั้งหมด (เจ้าของเท่านั้น)",
      "/clear_channel — ลบข้อความในช่องปัจจุบัน",
      "/move channel — ย้ายตัวเองเข้าสายเสียง",
      "/gather channel — รวมสมาชิกจากทุกสายเสียง (เจ้าของหรือผู้มี Move Members)",
      "/join channel — ให้บอทเข้าห้องเสียง",
      "/leave — ให้บอทออกจากห้องเสียง",
      "/calltime member — ดูเวลาสะสมในห้องเสียง"
    ].join("\n")
  },
  {
    title: "คู่มือ Sun — ระบบผู้ดูแลและคำสั่งสำรอง",
    description: [
      "/setlog channel — ตั้งห้อง log (เจ้าของเท่านั้น)",
      "/system_on — เปิดระบบ (เจ้าของเท่านั้น)",
      "/system_off — ปิดระบบ (เจ้าของเท่านั้น)",
      "/botoutallserver — จัดการการออกจากเซิร์ฟเวอร์ (เจ้าของเท่านั้น)",
      "",
      "**เมื่อ Gateway Bot หลักออฟไลน์**",
      "ระบบสำรองแยกต่างหากยังรองรับ /help, /status, /info, /other, /config, /role_add และ /role_remove เท่านั้น คำสั่งอื่นต้องรอ Gateway Bot หลักกลับมาออนไลน์",
      "",
      "**วิธีใช้**",
      "พิมพ์ / แล้วเลือกคำสั่ง จากนั้นกรอกตัวเลือกที่ Discord แสดง คำสั่งที่มี member/role/channel ให้เลือกจากรายการที่แสดงบนหน้าจอ"
    ].join("\n")
  }
];

function json(data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8" }
  });
}

function message(content) {
  return json({ type: 4, data: { content, flags: EPHEMERAL } });
}

function hexToBytes(hex) {
  if (!/^[0-9a-f]{128}$/i.test(hex)) throw new Error("Invalid public key");
  return Uint8Array.from(hex.match(/.{2}/g), byte => parseInt(byte, 16));
}

async function verifyDiscordRequest(request, body, publicKey) {
  const signature = request.headers.get("X-Signature-Ed25519") || "";
  const timestamp = request.headers.get("X-Signature-Timestamp") || "";
  if (!/^\d{10,}$/.test(timestamp)) return false;
  if (Math.abs(Math.floor(Date.now() / 1000) - Number(timestamp)) > 300) return false;
  try {
    const key = await crypto.subtle.importKey(
      "raw", hexToBytes(publicKey), { name: "Ed25519" }, false, ["verify"]
    );
    return await crypto.subtle.verify(
      "Ed25519", key, hexToBytes(signature), new TextEncoder().encode(timestamp + body)
    );
  } catch {
    return false;
  }
}

async function discordApi(env, path, method = "GET", payload = undefined, reason = undefined) {
  const headers = { Authorization: `Bot ${env.BACKUP_BOT_TOKEN}` };
  if (payload !== undefined) headers["Content-Type"] = "application/json";
  if (reason) headers["X-Audit-Log-Reason"] = encodeURIComponent(reason);
  const response = await fetch(API + path, {
    method, headers, body: payload === undefined ? undefined : JSON.stringify(payload)
  });
  const raw = await response.text();
  let data = null;
  try { data = raw ? JSON.parse(raw) : null; } catch {}
  if (!response.ok) {
    const error = new Error(data?.message || `Discord API returned ${response.status}`);
    error.status = response.status;
    throw error;
  }
  return data;
}

async function gatewayStatus(env) {
  if (!env.MAIN_BOT_READY_URL) return "ยังไม่ได้ตั้งค่า URL ตรวจ Gateway";
  try {
    const response = await fetch(env.MAIN_BOT_READY_URL, {
      signal: AbortSignal.timeout(2500)
    });
    const body = await response.json();
    return response.ok && body.discord_connected === true
      ? "ออนไลน์"
      : "ออฟไลน์";
  } catch {
    return "ออฟไลน์หรือเซิร์ฟเวอร์หลักไม่ตอบสนอง";
  }
}

async function roleChange(interaction, command, env) {
  const guildId = interaction.guild_id;
  const userId = interaction.member?.user?.id;
  if (!guildId) return "❌ คำสั่งนี้ใช้ได้เฉพาะในเซิร์ฟเวอร์";
  const owners = (env.OWNER_IDS || "").split(",").map(x => x.trim()).filter(Boolean);
  if (!owners.includes(String(userId))) return "❌ คำสั่งนี้ใช้ได้เฉพาะเจ้าของบอทเท่านั้น";

  const options = Object.fromEntries((interaction.data?.options || []).map(x => [x.name, x.value]));
  const memberId = String(options.member || "");
  const roleId = String(options.role || "");
  if (!memberId || !roleId) return "❌ กรุณาเลือกสมาชิกและ role ให้ครบ";

  try {
    const [botUser, roles, target] = await Promise.all([
      discordApi(env, "/users/@me"),
      null,
      discordApi(env, `/guilds/${guildId}/roles`),
      discordApi(env, `/guilds/${guildId}/members/${memberId}`)
    ]);
    const botMemberData = await discordApi(env, `/guilds/${guildId}/members/${botUser.id}`);
    const role = roles.find(item => String(item.id) === roleId);
    if (!role) return "❌ ไม่พบ role นี้ในเซิร์ฟเวอร์";
    if (roleId === String(guildId) || role.managed) {
      return "❌ ไม่สามารถจัดการ @everyone หรือ role ที่เชื่อมกับ integration ได้";
    }

    const botRoleIds = new Set((botMemberData.roles || []).map(String));
    const botTopPosition = Math.max(
      -1,
      ...roles.filter(item => botRoleIds.has(String(item.id))).map(item => Number(item.position || 0))
    );
    if (Number(role.position || 0) >= botTopPosition) {
      return "❌ role นี้อยู่สูงกว่าหรือเท่ากับ role สูงสุดของบอทสำรอง";
    }

    const everyoneRole = roles.find(item => String(item.id) === String(guildId));
    let permissions = BigInt(everyoneRole?.permissions || "0");
    for (const item of roles) {
      if (botRoleIds.has(String(item.id))) permissions |= BigInt(item.permissions || "0");
    }
    if (!(permissions & ADMINISTRATOR_PERMISSION) && !(permissions & MANAGE_ROLES_PERMISSION)) {
      return "❌ บอทสำรองยังไม่มีสิทธิ์ Manage Roles";
    }

    const hasRole = (target.roles || []).map(String).includes(roleId);
    const adding = command === "role_add";
    if (adding && hasRole) return "ℹ️ สมาชิกมี role นี้อยู่แล้ว";
    if (!adding && !hasRole) return "ℹ️ สมาชิกไม่มี role นี้อยู่แล้ว";

    await discordApi(
      env,
      `/guilds/${guildId}/members/${memberId}/roles/${roleId}`,
      adding ? "PUT" : "DELETE",
      undefined,
      `${command} via Sun backup by owner ${userId}`
    );
    return `${adding ? "✅ เพิ่ม" : "✅ ลบ"} role ${role.name} ให้สมาชิกเรียบร้อยแล้ว`;
  } catch (error) {
    if (error.status === 404) return "❌ ไม่พบสมาชิก หรือบอทสำรองไม่ได้อยู่ในเซิร์ฟเวอร์นี้";
    if (error.status === 403) return "❌ บอทสำรองไม่มีสิทธิ์อ่านข้อมูลหรือจัดการสมาชิก";
    console.error("Backup role command failed:", error.message);
    return "❌ เปลี่ยน role ไม่สำเร็จ ตรวจสิทธิ์และลำดับ role ของบอทสำรอง";
  }
}

async function sendFollowup(interaction, env, content) {
  const response = await fetch(
    `${API}/webhooks/${env.BACKUP_APPLICATION_ID}/${interaction.token}`,
    {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ content, flags: EPHEMERAL })
    }
  );
  if (!response.ok) console.error("Could not send backup role result:", response.status);
}

async function handleInteraction(interaction, env, ctx) {
  if (interaction.type === 1) return json({ type: 1 });
  if (interaction.type !== 2) return message("ไม่รองรับ Interaction ประเภทนี้");

  const command = interaction.data?.name || "";
  if (command === "help") {
    return message(
      "**Sun Backup Commands**\n" +
      "/help — ดูคำสั่งสำรอง\n" +
      "/status — เช็กสถานะระบบ\n" +
      "/info — ข้อมูลบอท\n" +
      "/other — คู่มือคำสั่งทั้งหมด\n" +
      "/config — ดูการตั้งค่าที่เปิดเผยได้\n" +
      "/role_add member role — เพิ่ม role (เจ้าของเท่านั้น)\n" +
      "/role_remove member role — ลบ role (เจ้าของเท่านั้น)"
    );
  }
  if (command === "other") {
    return json({ type: 4, data: { embeds: GUIDE, flags: EPHEMERAL } });
  }
  if (command === "status") {
    const status = await gatewayStatus(env);
    return message(`**สถานะ Sun**\n• ระบบสำรอง: ออนไลน์\n• Gateway Bot: ${status}`);
  }
  if (command === "info") {
    return message("**Sun Discord Bot**\nระบบสำรองสำหรับคำสั่งพื้นฐานและจัดการ role เมื่อ Gateway Bot หลักออฟไลน์ ทำงานผ่าน Discord Interactions Endpoint แยกจาก Gateway");
  }
  if (command === "config") {
    return message("**การตั้งค่าที่เปิดเผยได้**\n" + (env.PUBLIC_CONFIG_TEXT || "ยังไม่ได้กำหนดข้อมูลการตั้งค่าสาธารณะ"));
  }
  if (command === "role_add" || command === "role_remove") {
    ctx.waitUntil(roleChange(interaction, command, env).then(
      result => sendFollowup(interaction, env, result)
    ).catch(error => console.error("Backup interaction failed:", error.message)));
    return json({ type: 5, data: { flags: EPHEMERAL } });
  }
  return message("ไม่พบคำสั่งนี้ในระบบสำรอง");
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (request.method === "GET" && (url.pathname === "/" || url.pathname === "/healthz")) {
      return json({ service: "sun-offline-backup-worker", status: "ready" });
    }
    if (request.method !== "POST" || url.pathname !== "/interactions") {
      return new Response("Not found", { status: 404 });
    }
    if (!env.BACKUP_PUBLIC_KEY || !env.BACKUP_BOT_TOKEN || !env.BACKUP_APPLICATION_ID) {
      return new Response("Backup worker is not configured", { status: 503 });
    }
    const body = await request.text();
    if (!(await verifyDiscordRequest(request, body, env.BACKUP_PUBLIC_KEY))) {
      return new Response("Invalid request signature", { status: 401 });
    }
    let interaction;
    try { interaction = JSON.parse(body); }
    catch { return new Response("Invalid JSON", { status: 400 }); }
    return handleInteraction(interaction, env, ctx);
  }
};
