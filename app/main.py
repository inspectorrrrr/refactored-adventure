import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from .database import init_db, close_db, get_db
from .repository import get_processing_operations
from .provider_client import call_provider
from .routers import health, operations, submit, receipts, events

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def recover_processing_operations():
    """Recover operations that were in PROCESSING state before restart."""
    try:
        processing_ops = await get_processing_operations()

        if processing_ops:
            logger.info(f"Found {len(processing_ops)} operations to recover")

            for op in processing_ops:
                operation_id = op["operationId"]
                logger.info(f"Recovering operation: {operation_id}")

                # Call provider with same idempotency key
                asyncio.create_task(
                    call_provider(
                        operation_id=operation_id,
                        amount=op["amount"],
                        currency=op["currency"]
                    )
                )
        else:
            logger.info("No operations to recover")

    except Exception as e:
        logger.error(f"Error during recovery: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    # Startup
    logger.info("Starting up...")
    await init_db()
    await recover_processing_operations()
    logger.info("Startup complete")

    yield

    # Shutdown
    logger.info("Shutting down...")
    await close_db()
    logger.info("Shutdown complete")


app = FastAPI(
    title="Payment Processing Service",
    description="Resilient payment processing service",
    version="1.0.0",
    lifespan=lifespan
)

# Include routers
app.include_router(health.router)
app.include_router(operations.router)
app.include_router(submit.router)
app.include_router(receipts.router)
app.include_router(events.router)
