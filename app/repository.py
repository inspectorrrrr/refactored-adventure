import aiosqlite
from datetime import datetime
from typing import Optional, List
from .database import get_db


async def create_operation(
    operation_id: str,
    amount: str,
    currency: str,
    description: Optional[str]
) -> dict:
    """Create a new operation. Returns dict or raises if duplicate."""
    db = await get_db()

    try:
        await db.execute(
            """INSERT INTO operations (operation_id, amount, currency, description, status)
               VALUES (?, ?, ?, ?, 'CREATED')""",
            (operation_id, amount, currency, description)
        )

        await db.execute(
            """INSERT INTO events (operation_id, type, from_status, to_status, message, occurred_at)
               VALUES (?, 'CREATED', NULL, 'CREATED', 'Operation created', ?)""",
            (operation_id, datetime.utcnow().isoformat())
        )

        await db.commit()

        return {
            "operationId": operation_id,
            "amount": amount,
            "currency": currency,
            "description": description,
            "status": "CREATED",
            "providerPaymentId": None
        }
    except aiosqlite.IntegrityError:
        raise ValueError("Operation already exists")


async def get_operation(operation_id: str) -> Optional[dict]:
    """Get operation by ID."""
    db = await get_db()

    cursor = await db.execute(
        """SELECT operation_id, amount, currency, description, status, provider_payment_id
           FROM operations WHERE operation_id = ?""",
        (operation_id,)
    )
    row = await cursor.fetchone()

    if row is None:
        return None

    return {
        "operationId": row[0],
        "amount": row[1],
        "currency": row[2],
        "description": row[3],
        "status": row[4],
        "providerPaymentId": row[5]
    }


async def create_submission_intent(operation_id: str) -> bool:
    """Create submission intent atomically. Returns True if created, False if already exists."""
    db = await get_db()

    # Atomic update: change status from CREATED to PROCESSING in one query
    # This ensures only one concurrent request succeeds
    cursor = await db.execute(
        """UPDATE operations
           SET status = 'PROCESSING', updated_at = ?
           WHERE operation_id = ? AND status = 'CREATED'""",
        (datetime.utcnow().isoformat(), operation_id)
    )

    if cursor.rowcount == 0:
        # Check if operation exists
        cursor = await db.execute(
            "SELECT status FROM operations WHERE operation_id = ?",
            (operation_id,)
        )
        row = await cursor.fetchone()

        if row is None:
            raise ValueError("Operation not found")

        # Operation exists but not in CREATED state
        return False

    # Create submission intent
    await db.execute(
        "INSERT INTO submission_intents (operation_id) VALUES (?)",
        (operation_id,)
    )

    # Create event
    await db.execute(
        """INSERT INTO events (operation_id, type, from_status, to_status, message, occurred_at)
           VALUES (?, 'SUBMIT', 'CREATED', 'PROCESSING', 'Submission intent saved', ?)""",
        (operation_id, datetime.utcnow().isoformat())
    )

    await db.commit()
    return True


async def save_provider_payment_id(operation_id: str, provider_payment_id: str) -> bool:
    """Save provider payment ID. Returns True if saved, False if already set differently."""
    db = await get_db()

    cursor = await db.execute(
        "SELECT provider_payment_id FROM operations WHERE operation_id = ?",
        (operation_id,)
    )
    row = await cursor.fetchone()

    if row is None:
        raise ValueError("Operation not found")

    if row[0] is not None and row[0] != provider_payment_id:
        return False

    if row[0] is None:
        await db.execute(
            "UPDATE operations SET provider_payment_id = ?, updated_at = ? WHERE operation_id = ?",
            (provider_payment_id, datetime.utcnow().isoformat(), operation_id)
        )
        await db.commit()

    return True


async def process_receipt(
    operation_id: str,
    provider_payment_id: str,
    result: str,
    message: str
) -> dict:
    """Process receipt. Returns status dict."""
    db = await get_db()

    cursor = await db.execute(
        "SELECT status, provider_payment_id FROM operations WHERE operation_id = ?",
        (operation_id,)
    )
    row = await cursor.fetchone()

    if row is None:
        raise ValueError("Operation not found")

    current_status = row[0]
    current_provider_id = row[1]

    # Check provider payment ID mismatch
    if current_provider_id is not None and current_provider_id != provider_payment_id:
        return {"status": "conflict", "message": "Provider payment ID mismatch"}

    # If already in final state
    if current_status in ("COMPLETED", "REJECTED"):
        # Same receipt - idempotent
        if current_status == result:
            return {"status": "duplicate", "message": "Receipt already processed"}
        # Conflicting receipt - log as ignored
        else:
            await db.execute(
                """INSERT INTO events (operation_id, type, from_status, to_status, message, occurred_at)
                   VALUES (?, 'RECEIPT_IGNORED', ?, ?, ?, ?)""",
                (operation_id, current_status, current_status,
                 f"Conflicting receipt ignored: {result}", datetime.utcnow().isoformat())
            )
            await db.commit()
            return {"status": "ignored", "message": "Conflicting receipt ignored"}

    # Save provider payment ID if not set
    if current_provider_id is None:
        await db.execute(
            "UPDATE operations SET provider_payment_id = ?, updated_at = ? WHERE operation_id = ?",
            (provider_payment_id, datetime.utcnow().isoformat(), operation_id)
        )

    # Update status
    await db.execute(
        "UPDATE operations SET status = ?, updated_at = ? WHERE operation_id = ?",
        (result, datetime.utcnow().isoformat(), operation_id)
    )

    await db.execute(
        """INSERT INTO events (operation_id, type, from_status, to_status, message, occurred_at)
           VALUES (?, 'RECEIPT', ?, ?, ?, ?)""",
        (operation_id, current_status, result, message, datetime.utcnow().isoformat())
    )

    await db.commit()
    return {"status": "processed", "message": "Receipt processed"}


async def get_events(operation_id: str) -> List[dict]:
    """Get events for operation."""
    db = await get_db()

    cursor = await db.execute(
        """SELECT event_id, type, from_status, to_status, message, occurred_at
           FROM events WHERE operation_id = ? ORDER BY event_id""",
        (operation_id,)
    )
    rows = await cursor.fetchall()

    return [
        {
            "eventId": row[0],
            "type": row[1],
            "fromStatus": row[2],
            "toStatus": row[3],
            "message": row[4],
            "occurredAt": row[5]
        }
        for row in rows
    ]


async def get_processing_operations() -> List[dict]:
    """Get all operations in PROCESSING state for restart recovery."""
    db = await get_db()

    cursor = await db.execute(
        """SELECT operation_id, amount, currency FROM operations
           WHERE status = 'PROCESSING'"""
    )
    rows = await cursor.fetchall()

    return [
        {
            "operationId": row[0],
            "amount": row[1],
            "currency": row[2]
        }
        for row in rows
    ]
