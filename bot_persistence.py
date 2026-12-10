"""Durable JSON-document storage for Discord bot state."""

from __future__ import annotations

import asyncio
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
            # The connection context commits the DDL before the pool is marked ready.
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
