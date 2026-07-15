# mcp_server/middleware.py
# Request logging, correlation ID injection, and timing middleware

import time
import uuid
import logging
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("mcp_server")


class LoggingMiddleware(BaseHTTPMiddleware):
    """
    Attaches a unique X-Request-ID to every request and logs:
      - incoming method + path
      - response status + elapsed time (ms)
    Enables end-to-end tracing of multi-agent interactions.
    """

    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())[:8]
        request.state.request_id = request_id

        start = time.perf_counter()
        logger.info(
            f"[{request_id}] → {request.method} {request.url.path}"
        )

        response = await call_next(request)

        elapsed_ms = (time.perf_counter() - start) * 1000
        logger.info(
            f"[{request_id}] ← {response.status_code} "
            f"({elapsed_ms:.1f} ms)"
        )

        response.headers["X-Request-ID"] = request_id
        return response
