import os
from pathlib import Path

# Provider URL
PROVIDER_URL = os.getenv("PROVIDER_URL", "http://provider-simulator:8081")

# Database path - use volume mount for persistence
DB_PATH = os.getenv("DB_PATH", "/data/payments.db")

# Retry configuration
MAX_RETRIES = 3
RETRY_BASE_DELAY = 1.0  # seconds
RETRY_MAX_DELAY = 10.0  # seconds

# Request timeout
REQUEST_TIMEOUT = 30.0  # seconds
