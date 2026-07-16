from fastapi import APIRouter, HTTPException
from ..models import CreateOperationRequest, OperationResponse
from ..repository import create_operation, get_operation

router = APIRouter()


@router.post("/operations", status_code=201, response_model=OperationResponse)
async def create_new_operation(request: CreateOperationRequest):
    """Create a new operation."""
    try:
        result = await create_operation(
            operation_id=request.operationId,
            amount=request.amount,
            currency=request.currency,
            description=request.description
        )
        return result
    except ValueError as e:
        if "already exists" in str(e):
            raise HTTPException(status_code=409, detail="Operation already exists")
        raise


@router.get("/operations/{operation_id}", response_model=OperationResponse)
async def get_operation_status(operation_id: str):
    """Get operation status."""
    result = await get_operation(operation_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Operation not found")
    return result
