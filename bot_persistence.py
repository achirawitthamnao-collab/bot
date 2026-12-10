"""Durable JSON-document storage for Discord bot state."""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool


_pool: ConnectionPool | None = None
_pool_opened = False
_pool_lock = threading.Lock()


def _get_pool() -> ConnectionPool:
    """Open PostgreSQL and ensure the bot's state table exists."""
    global _pool, _pool_opened

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is required for durable Discord bot state storage"
        )

    with _pool_lock:
        if _pool is None:
            _pool = ConnectionPool(
                conninfo=database_url,
                min_size=1,
                max_size=4,
                open=False,
            )
        if not _pool_opened:
            _pool.open(wait=True, timeout=10)
            # Bootstrap the table automatically on a fresh Render database.
            with _pool.connection() as connection:
                connection.execute(
                    """
                    CREATE TABLE IF NOT EXISTS discord_bot_state (
                        store_key TEXT PRIMARY KEY,
                        data JSONB NOT NULL,
                        updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
                    )
                    """
                )
            _pool_opened = True

    return _pool


def load_document(store_key: str, legacy_path: str, default: Any) -> Any:
    """Load a JSON document from PostgreSQL, migrating a legacy JSON file once."""
    pool = _get_pool()

    with pool.connection() as connection:
        row = connection.execute(
            "SELECT data FROM discord_bot_state WHERE store_key = %s",
            (store_key,),
        ).fetchone()

        if row is not None:
            return row[0]

        # Import existing JSON data on the first run after moving to PostgreSQL.
        path = Path(legacy_path)
        if path.is_file():
            with path.open("r", encoding="utf-8") as file:
                data = json.load(file)
            connection.execute(
                """
                INSERT INTO discord_bot_state (store_key, data)
                VALUES (%s, %s)
                ON CONFLICT (store_key) DO NOTHING
                """,
                (store_key, Jsonb(data)),
            )
            return data

        return default


def save_document(store_key: str, data: Any) -> None:
    """Insert or replace a JSON document in PostgreSQL."""
    pool = _get_pool()

    with pool.connection() as connection:
        connection.execute(
            """
            INSERT INTO discord_bot_state (store_key, data, updated_at)
            VALUES (%s, %s, now())
            ON CONFLICT (store_key)
            DO UPDATE SET data = EXCLUDED.data, updated_at = now()
            """,
            (store_key, Jsonb(data)),
        )
