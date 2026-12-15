# Shared moderation, spam and language helpers.
import csv
import os
import re
import time
from datetime import datetime, timezone

VIOLATION_LOG_FILE = "violations.csv"

def normalize(text):
    return re.sub(r"\s+", "", text).lower()


def contains_bad_word(raw_text: str, single_bad_words: list[str], bad_words: list[str]) -> tuple[bool, str | None]:
    """Check `raw_text` against both the single-word exact-match list and the
    substring bad_words list. Returns (matched, matched_word_or_None) so
    callers (on_message and on_message_edit) share exactly one place that
    defines what counts as a bad word, instead of duplicating/drifting logic.
    """
    if raw_text.strip() in single_bad_words:
        return True, raw_text.strip()
    clean = normalize(raw_text)
    for bad in bad_words:
        if bad in clean:
            return True, bad
    return False, None


THAI_CHAR_RE = re.compile(r"[\u0E00-\u0E7F]")


def detect_reply_lang(text: str) -> str:
    """Pick which AI persona ('th' or 'en') to reply with, based on the
    language of `text`. If the text contains any Thai characters we treat it
    as Thai; otherwise (English or any other language) we default to the
    English persona."""
    return "th" if THAI_CHAR_RE.search(text or "") else "en"


def log_violation(violation_type, author, channel, content):
    file_exists = os.path.isfile(VIOLATION_LOG_FILE)
    with open(VIOLATION_LOG_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(
                [
                    "timestamp",
                    "type",
                    "author",
                    "author_id",
                    "channel",
                    "channel_id",
                    "content",
                ]
            )
        writer.writerow(
            [
                datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
                violation_type,
                str(author),
                author.id,
                str(channel),
                channel.id,
                content,
            ]
        )


def is_spam_exempt(member, owner_ids: set[int] | list[int]) -> bool:
    """Owners and moderators should not be rate-limited by message filters."""
    if member.id in owner_ids or getattr(member, "bot", False):
        return True
    permissions = getattr(member, "guild_permissions", None)
    return bool(
        permissions
        and (
            permissions.administrator
            or permissions.manage_messages
            or permissions.manage_guild
        )
    )


def check_spam(data, user_id, limit=5, sec=5):
    now = time.time()
    data.setdefault(user_id, []).append(now)
    data[user_id] = [t for t in data[user_id] if now - t < sec]
    return len(data[user_id]) >= limit

