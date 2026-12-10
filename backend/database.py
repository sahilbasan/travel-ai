"""SQLite response cache (24h) and Supabase auth/trip sync."""
import asyncio
import json
import os
import sqlite3
import threading
import time
from typing import Any, Optional

CACHE_TTL_SECONDS = 24 * 60 * 60
_DB_PATH = os.path.join(os.path.dirname(__file__), "nomad_cache.db")
_lock = threading.Lock()
_conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
_conn.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, value TEXT NOT NULL, ts REAL NOT NULL)")
_conn.commit()


def cache_get(key: str, ttl: int = CACHE_TTL_SECONDS) -> Optional[Any]:
    """ttl is in seconds. Live data (weather) passes a short ttl so it never goes stale."""
    with _lock:
        row = _conn.execute("SELECT value, ts FROM cache WHERE key = ?", (key,)).fetchone()
    if not row or time.time() - row[1] > ttl:
        return None
    return json.loads(row[0])


def cache_set(key: str, value: Any) -> None:
    with _lock:
        _conn.execute(
            "INSERT OR REPLACE INTO cache (key, value, ts) VALUES (?, ?, ?)",
            (key, json.dumps(value), time.time()),
        )
        _conn.commit()


_supabase = None
_supabase_ready = False


def get_supabase():
    """Returns a Supabase client, or None when SUPABASE_URL / SUPABASE_KEY are not set."""
    global _supabase, _supabase_ready
    if _supabase_ready:
        return _supabase
    _supabase_ready = True
    url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY")
    if url and key:
        from supabase import create_client

        _supabase = create_client(url, key)
    return _supabase


def _verify_sync(token: str) -> Optional[dict]:
    client = get_supabase()
    if client is None:
        return None
    try:
        result = client.auth.get_user(token)
        user = result.user if result else None
        return {"id": user.id, "email": user.email} if user else None
    except Exception:
        return None


async def verify_token(token: str) -> Optional[dict]:
    return await asyncio.to_thread(_verify_sync, token)


def _list_trips_sync(user_id: str) -> list:
    client = get_supabase()
    if client is None:
        return []
    rows = (
        client.table("trips").select("id,title,messages,updated_at")
        .eq("user_id", user_id).order("updated_at", desc=True).limit(100).execute()
    )
    return rows.data or []


def _upsert_trip_sync(user_id: str, trip: dict) -> bool:
    client = get_supabase()
    if client is None:
        return False
    client.table("trips").upsert({
        "id": trip["id"],
        "user_id": user_id,
        "title": trip.get("title", "New trip")[:120],
        "messages": trip.get("messages", []),
        "updated_at": trip.get("updated_at"),
    }).execute()
    return True


def _delete_trip_sync(user_id: str, trip_id: str) -> bool:
    client = get_supabase()
    if client is None:
        return False
    client.table("trips").delete().eq("id", trip_id).eq("user_id", user_id).execute()
    return True


async def list_trips(user_id: str) -> list:
    return await asyncio.to_thread(_list_trips_sync, user_id)


async def upsert_trip(user_id: str, trip: dict) -> bool:
    return await asyncio.to_thread(_upsert_trip_sync, user_id, trip)


async def delete_trip(user_id: str, trip_id: str) -> bool:
    return await asyncio.to_thread(_delete_trip_sync, user_id, trip_id)
