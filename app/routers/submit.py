import asyncio
from fastapi import APIRouter, HTTPException, BackgroundTasks
from ..models import OperationResponse
from ..repository import create_submission_intent, get_operation
from ..provider_client import call_provider

router = APIRouter()


async def process_provider_call(operation_id: str, amount: str, currency: str):
    """Background task to call provider."""
    try:
        await call_provider(operation_id, amount, currency)
    except Exception as e:
        # Log error but don't fail - operation stays in PROCESSING
        print(f"Error calling provider for {operation_id}: {e}")


@router.post("/operations/{operation_id}/submit", response_model=OperationResponse)
async def submit_operation(operation_id: str, background_tasks: BackgroundTasks):
    """Submit operation for processing."""
    # Get current operation
    operation = await get_operation(operation_id)
    if operation is None:
        raise HTTPException(status_code=404, detail="Operation not found")

    current_status = operation["status"]

    # If already in final state or processing, return current state
    if current_status in ("PROCESSING", "COMPLETED", "REJECTED"):
        return operation

    # Try to create submission intent
    try:
        created = await create_submission_intent(operation_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Operation not found")

    if not created:
        # Concurrent request - return current state
        operation = await get_operation(operation_id)
        return operation

    # Start background task to call provider
    background_tasks.add_task(
        process_provider_call,
        operation_id,
        operation["amount"],
        operation["currency"]
    )

    # Return updated state
    operation = await get_operation(operation_id)
    return operation
