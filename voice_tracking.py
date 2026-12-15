# Voice session duration tracking and JSON persistence.
from bot_persistence import load_document, save_document

# ===== VOICE SESSION TRACKING =====
VOICE_TIME_FILE = "voice_time.json"


def load_voice_time() -> dict:
    return load_document("voice_time", VOICE_TIME_FILE, {})


def save_voice_time(data: dict):
    save_document("voice_time", data)


voice_time_data: dict = load_voice_time()
active_voice_sessions: dict = {}


def add_voice_time(user_id: int, seconds: float):
    key = str(user_id)
    voice_time_data[key] = voice_time_data.get(key, 0) + seconds
    save_voice_time(voice_time_data)


def format_duration(seconds: float) -> str:
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h} ชม. {m} นาที"
    if m:
        return f"{m} นาที {s} วิ"
    return f"{s} วิ"


