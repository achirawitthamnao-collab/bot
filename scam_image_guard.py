"""
scam_image_guard.py
-------------------
อ่านข้อความในรูปภาพ (OCR ด้วย Groq vision) แล้วตรวจว่าเป็นรูปสแปม/หลอกลวง
เช่น โพสต์ MrBeast ปลอมโปรโมตคาสิโนคริปโต rioswin.com

วิธีทำงาน:
  - ข้อความที่แนบรูปตั้งแต่ SCAM_MIN_IMAGES รูปขึ้นไป (ค่าเริ่มต้น 4) จะถูกสแกน
  - ส่งรูปไปให้โมเดล vision ถอดข้อความทั้งหมดออกมา
  - ให้คะแนนตามคำที่พบ ถ้าคะแนนถึงเกณฑ์ หรือเจอโดเมนที่บล็อกไว้ => ถือว่าสแปม

หมายเหตุ: ถ้ามีข้อผิดพลาด (API ล่ม, timeout ฯลฯ) จะ "ไม่ลบ" (fail-open) เพื่อกันลบผิด

การใช้งานในไฟล์บอทหลัก:
    from scam_image_guard import scan_message
    is_scam, detail = await scan_message(message, groq_client)
"""

import asyncio
import os
import re

import discord

# ===== ตั้งค่า =====
# ต้องส่งรูปกี่รูปขึ้นไปในข้อความเดียวถึงจะสแกน (ตั้ง 1 = สแกนทุกรูป)
# เปลี่ยนได้โดยไม่ต้องแก้โค้ด: ใส่ SCAM_MIN_IMAGES=1 ในไฟล์ .env
SCAM_MIN_IMAGES = int(os.getenv("SCAM_MIN_IMAGES", "4"))

# โมเดลที่อ่านรูปได้บน Groq (gpt-oss-20b อ่านรูปไม่ได้) — ถ้าชื่อเปลี่ยนให้แก้ตรงนี้
VISION_MODEL = os.getenv("SCAM_VISION_MODEL", "meta-llama/llama-4-scout-17b-16e-instruct")

# Groq รับรูปได้สูงสุด 5 รูปต่อ 1 คำขอ
MAX_IMAGES_PER_REQUEST = 5

# รอ OCR นานสุดกี่วินาที (เกินแล้ว fail-open ไม่ลบ)
OCR_TIMEOUT_SECONDS = 25

# เจอคำพวกนี้ = สแปมทันที (ใส่เป็นตัวพิมพ์เล็ก ไม่ต้องมี .com ก็ได้)
BLOCKED_DOMAINS = [
    "rioswin",
]

# คำที่ให้คะแนน (regex -> คะแนน) ถึง SCORE_THRESHOLD = สแปม
SCORE_THRESHOLD = 4
KEYWORD_SCORES = [
    (r"promo\s*code", 2),
    (r"promocode", 2),
    (r"casino", 2),
    (r"crypto(currency)?", 1),
    (r"giveaway|giving away", 1),
    (r"bonus", 1),
    (r"withdraw", 1),
    (r"register", 1),
    (r"\$\s?\d{1,3}(,\d{3})+|\$\s?\d{4,}", 2),  # จำนวนเงิน เช่น $5,600
    (r"deleted? (an )?hour", 2),
    (r"fastest people", 2),
    (r"don'?t miss your chance", 2),
    (r"claim (your )?(reward|bonus)", 2),
    (r"[a-z0-9-]+\.(com|win|bet|io|xyz|top|vip)\b", 1),  # มีโดเมนในรูป
    (r"คาสิโน|แจกเงิน|โปรโมโค้ด|โค้ดโปรโมชัน|ถอนได้ทันที|รับโบนัส", 2),
]

_PROMPT = (
    "You are an OCR engine. For each image, transcribe ALL visible text exactly "
    "as written (any language). Output format:\n"
    "---IMG 1---\n<text>\n---IMG 2---\n<text>\n...\n"
    "If an image has no text write: (no text). Do not describe the image and do "
    "not add commentary."
)

_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif")


def _image_attachments(message: discord.Message) -> list[discord.Attachment]:
    result = []
    for att in message.attachments:
        ctype = (att.content_type or "").lower()
        if ctype.startswith("image/") or att.filename.lower().endswith(_IMAGE_EXTS):
            result.append(att)
    return result


def score_text(text: str) -> tuple[bool, int, list[str]]:
    """Return (is_scam, score, matched_labels)."""
    low = re.sub(r"\s+", " ", (text or "").lower())
    compact = re.sub(r"[\s._-]+", "", low)

    for domain in BLOCKED_DOMAINS:
        d = domain.lower()
        if d in low or re.sub(r"[\s._-]+", "", d) in compact:
            return True, 99, [f"blocked:{d}"]

    score = 0
    matched: list[str] = []
    for pattern, points in KEYWORD_SCORES:
        if re.search(pattern, low):
            score += points
            matched.append(pattern)
    return score >= SCORE_THRESHOLD, score, matched


async def _ocr_images(groq_client, urls: list[str]) -> str:
    content = [{"type": "text", "text": _PROMPT}]
    for url in urls:
        content.append({"type": "image_url", "image_url": {"url": url}})

    resp = await asyncio.wait_for(
        asyncio.to_thread(
            groq_client.chat.completions.create,
            model=VISION_MODEL,
            messages=[{"role": "user", "content": content}],
            max_tokens=1500,
            temperature=0,
        ),
        timeout=OCR_TIMEOUT_SECONDS,
    )
    return (resp.choices[0].message.content or "").strip()


async def scan_message(message: discord.Message, groq_client) -> tuple[bool, str]:
    """
    สแกนรูปในข้อความ
    return (is_scam, detail) — detail ใช้ใส่ log
    """
    images = _image_attachments(message)
    if len(images) < SCAM_MIN_IMAGES:
        return False, ""

    urls = [a.url for a in images[:MAX_IMAGES_PER_REQUEST]]
    try:
        text = await _ocr_images(groq_client, urls)
    except Exception as exc:  # fail-open (รวมถึง timeout)
        print(f"scam_image_guard: OCR failed: {type(exc).__name__}: {exc}")
        return False, ""

    is_scam, score, matched = score_text(text)
    if not is_scam:
        return False, ""

    snippet = re.sub(r"\s+", " ", text)[:300]
    return True, f"{len(images)} รูป | score={score} | {', '.join(matched[:5])} | {snippet}"
