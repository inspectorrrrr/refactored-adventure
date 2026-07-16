import aiosqlite
from pathlib import Path
from .config import DB_PATH

_db_connection = None

async def get_db() -> aiosqlite.Connection:
    """Get database connection."""
    global _db_connection
    if _db_connection is None:
        _db_connection = await aiosqlite.connect(DB_PATH)
        _db_connection.row_factory = aiosqlite.Row
        await _db_connection.execute("PRAGMA journal_mode=WAL")
        await _db_connection.execute("PRAGMA busy_timeout=5000")
    return _db_connection

async def close_db():
    """Close database connection."""
    global _db_connection
    if _db_connection:
        await _db_connection.close()
        _db_connection = None

async def init_db():
    """Initialize database tables."""
    db = await get_db()

    await db.execute("""
        CREATE TABLE IF NOT EXISTS operations (
            operation_id TEXT PRIMARY KEY,
            amount TEXT NOT NULL,
            currency TEXT NOT NULL,
            description TEXT,
            status TEXT NOT NULL DEFAULT 'CREATED',
            provider_payment_id TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    await db.execute("""
        CREATE TABLE IF NOT EXISTS submission_intents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            operation_id TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            processed_at TIMESTAMP,
            FOREIGN KEY (operation_id) REFERENCES operations(operation_id)
        )
    """)

    await db.execute("""
        CREATE TABLE IF NOT EXISTS events (
            event_id INTEGER PRIMARY KEY AUTOINCREMENT,
            operation_id TEXT NOT NULL,
            type TEXT NOT NULL,
            from_status TEXT,
            to_status TEXT NOT NULL,
            message TEXT,
            occurred_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (operation_id) REFERENCES operations(operation_id)
        )
    """)

    await db.execute("""
        CREATE INDEX IF NOT EXISTS idx_events_operation_id ON events(operation_id)
    """)

    await db.execute("""
        CREATE INDEX IF NOT EXISTS idx_operations_status ON operations(status)
    """)

    await db.commit()
