import httpx
import asyncio
import random
import logging
from typing import Optional
from .config import PROVIDER_URL, MAX_RETRIES, RETRY_BASE_DELAY, RETRY_MAX_DELAY, REQUEST_TIMEOUT
from .repository import save_provider_payment_id

logger = logging.getLogger(__name__)


async def call_provider(
    operation_id: str,
    amount: str,
    currency: str
) -> Optional[str]:
    """Call provider to initiate payment. Returns providerPaymentId or None on failure."""
    url = f"{PROVIDER_URL}/payments"

    payload = {
        "operationId": operation_id,
        "amount": amount,
        "currency": currency
    }

    headers = {
        "Content-Type": "application/json",
        "Idempotency-Key": operation_id,
        "X-Correlation-ID": operation_id
    }

    for attempt in range(MAX_RETRIES):
        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
                response = await client.post(url, json=payload, headers=headers)

                if response.status_code == 202:
                    data = response.json()
                    provider_payment_id = data.get("providerPaymentId")

                    if provider_payment_id:
                        # Save provider payment ID
                        await save_provider_payment_id(operation_id, provider_payment_id)
                        logger.info(f"Provider accepted payment: {operation_id} -> {provider_payment_id}")
                        return provider_payment_id

                elif response.status_code == 503:
                    # Service unavailable - retry with backoff
                    delay = min(
                        RETRY_BASE_DELAY * (2 ** attempt) + random.uniform(0, 1),
                        RETRY_MAX_DELAY
                    )
                    logger.warning(f"Provider unavailable, retrying in {delay:.2f}s: {operation_id}")
                    await asyncio.sleep(delay)
                    continue

                else:
                    logger.error(f"Provider returned {response.status_code}: {operation_id}")
                    return None

        except httpx.TimeoutException:
            logger.warning(f"Provider timeout on attempt {attempt + 1}: {operation_id}")
            if attempt < MAX_RETRIES - 1:
                delay = min(
                    RETRY_BASE_DELAY * (2 ** attempt) + random.uniform(0, 1),
                    RETRY_MAX_DELAY
                )
                await asyncio.sleep(delay)
                continue
            return None

        except httpx.NetworkError as e:
            logger.warning(f"Network error on attempt {attempt + 1}: {operation_id} - {e}")
            if attempt < MAX_RETRIES - 1:
                delay = min(
                    RETRY_BASE_DELAY * (2 ** attempt) + random.uniform(0, 1),
                    RETRY_MAX_DELAY
                )
                await asyncio.sleep(delay)
                continue
            return None

    logger.error(f"All retry attempts exhausted: {operation_id}")
    return None
