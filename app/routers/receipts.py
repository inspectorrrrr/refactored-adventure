from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from ..models import ReceiptRequest
from ..repository import process_receipt

router = APIRouter()


@router.post("/receipts", status_code=204)
async def receive_receipt(request: ReceiptRequest):
    """Process callback receipt from provider."""
    try:
        result = await process_receipt(
            operation_id=request.operationId,
            provider_payment_id=request.providerPaymentId,
            result=request.result,
            message=request.message
        )

        if result["status"] == "conflict":
            raise HTTPException(status_code=409, detail=result["message"])

        # Return 204 for all cases (duplicate, ignored, processed)
        return Response(status_code=204)

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
