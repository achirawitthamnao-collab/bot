"""JSON-file storage for Discord bot state.

Set BOT_DATA_DIR to a persistent directory (for example /var/data on a
Render Persistent Disk) to keep data across deploys and restarts.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

_LOCK = threading.RLock()


def _data_dir() -> Path:
    """Return the configured data directory, or the project directory."""
    raw = os.environ.get("BOT_DATA_DIR", "").strip()
    directory = Path(raw) if raw else Path(".")
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _document_path(store_key: str) -> Path:
    """Build a JSON filename from an internal document key."""
    if not store_key or any(ch not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for ch in store_key):
        raise ValueError(f"Invalid document key: {store_key!r}")
    return _data_dir() / f"{store_key}.json"


def load_document(store_key: str, legacy_path: str, default: Any) -> Any:
    """Load a JSON document, importing the old project-root file if needed."""
    path = _document_path(store_key)

    with _LOCK:
        if path.is_file():
            with path.open("r", encoding="utf-8") as file:
                return json.load(file)

        # Preserve JSON files that already exist in the project root when
        # BOT_DATA_DIR is configured for a persistent disk.
        legacy = Path(legacy_path)
        if legacy.is_file() and legacy.resolve() != path.resolve():
            with legacy.open("r", encoding="utf-8") as file:
                data = json.load(file)
            _write_json(path, data)
            return data

        return default


def _write_json(path: Path, data: Any) -> None:
    """Write atomically so an interrupted save won't leave half a JSON file."""
    temp_path = path.with_name(path.name + ".tmp")
    with temp_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")
        file.flush()
        os.fsync(file.fileno())
    os.replace(temp_path, path)


def save_document(store_key: str, data: Any) -> None:
    """Save or replace a JSON document."""
    path = _document_path(store_key)
    with _LOCK:
        _write_json(path, data)
