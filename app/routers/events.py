from fastapi import APIRouter, HTTPException
from typing import List
from ..models import EventResponse
from ..repository import get_events

router = APIRouter()


@router.get("/operations/{operation_id}/events", response_model=List[EventResponse])
async def get_operation_events(operation_id: str):
    """Get operation event history."""
    events = await get_events(operation_id)
    if not events:
        # Check if operation exists
        from ..repository import get_operation
        operation = await get_operation(operation_id)
        if operation is None:
            raise HTTPException(status_code=404, detail="Operation not found")
    return events
