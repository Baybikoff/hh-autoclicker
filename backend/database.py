"""
SQLite: лицензии расширения (trial, paid_until), привязка telegram_id к extension_id.
"""
import aiosqlite
import os
from datetime import datetime, timedelta
DB_PATH = os.environ.get("DB_PATH", "license.db")
TRIAL_DAYS = 1
PAID_DAYS = 30
PRICE_RUB = 250


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS licenses (
                extension_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                trial_until TEXT NOT NULL,
                paid_until TEXT,
                telegram_id INTEGER,
                updated_at TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                extension_id TEXT NOT NULL,
                payment_id TEXT,
                amount REAL,
                status TEXT,
                created_at TEXT,
                FOREIGN KEY (extension_id) REFERENCES licenses(extension_id)
            )
        """)
        await db.commit()


async def get_or_create_license(extension_id: str):
    now = datetime.utcnow()
    trial_until = (now + timedelta(days=TRIAL_DAYS)).isoformat() + "Z"
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """INSERT INTO licenses (extension_id, created_at, trial_until, updated_at)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(extension_id) DO UPDATE SET updated_at = ?""",
            (extension_id, now.isoformat(), trial_until, now.isoformat(), now.isoformat())
        )
        await db.commit()
        cursor = await db.execute(
            "SELECT extension_id, created_at, trial_until, paid_until FROM licenses WHERE extension_id = ?",
            (extension_id,)
        )
        row = await cursor.fetchone()
    if not row:
        return None
    return {
        "extension_id": row[0],
        "created_at": row[1],
        "trial_until": row[2],
        "paid_until": row[3],
    }


async def check_license(extension_id: str) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT trial_until, paid_until FROM licenses WHERE extension_id = ?",
            (extension_id,)
        )
        row = await cursor.fetchone()
    if not row:
        lic = await get_or_create_license(extension_id)
        if not lic:
            return {"allowed": False, "reason": "create_failed"}
        trial_until = lic["trial_until"]
        paid_until = lic["paid_until"]
    else:
        trial_until, paid_until = row[0], row[1]

    now = datetime.utcnow()
    allowed = False
    if paid_until and datetime.fromisoformat(paid_until.replace("Z", "")) > now:
        allowed = True
    elif trial_until and datetime.fromisoformat(trial_until.replace("Z", "")) > now:
        allowed = True

    return {
        "allowed": allowed,
        "trial_until": trial_until,
        "paid_until": paid_until,
    }


async def extend_paid_until(extension_id: str, days: int = PAID_DAYS):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT paid_until FROM licenses WHERE extension_id = ?",
            (extension_id,)
        )
        row = await cursor.fetchone()
    now = datetime.utcnow()
    if row and row[0]:
        start = datetime.fromisoformat(row[0].replace("Z", ""))
        if start > now:
            start = start  # продлеваем от текущего paid_until
        else:
            start = now
    else:
        start = now
    new_paid = (start + timedelta(days=days)).isoformat() + "Z"
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE licenses SET paid_until = ?, updated_at = ? WHERE extension_id = ?",
            (new_paid, now.isoformat(), extension_id)
        )
        await db.commit()
    return new_paid


async def link_telegram(extension_id: str, telegram_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE licenses SET telegram_id = ?, updated_at = ? WHERE extension_id = ?",
            (telegram_id, datetime.utcnow().isoformat(), extension_id)
        )
        await db.commit()


async def get_extension_id_by_telegram(telegram_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "SELECT extension_id FROM licenses WHERE telegram_id = ?",
            (telegram_id,)
        )
        row = await cursor.fetchone()
    return row[0] if row else None
