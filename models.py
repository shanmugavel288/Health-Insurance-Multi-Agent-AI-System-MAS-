# mcp_server/routes.py
# All FastAPI route handlers — MCP Server endpoint definitions

import logging
from fastapi import APIRouter, HTTPException, Query, Depends
from typing import Optional

from mcp_server.models import (
    QueryRequest, QueryResponse,
    AvailabilityResponse,
    BookingRequest, BookingResponse,
    PolicyResponse, BrokerResponse, HealthResponse,
)
from agents.graph import run_query as agent_run
from agents.live_data_agent import LiveDataAgent
from utils.db_connection import test_connection
from auth.security import get_current_user

logger     = logging.getLogger("mcp_server.routes")
router     = APIRouter()
live_agent = LiveDataAgent()


# ── Health check ──────────────────────────────────────────────
@router.get("/", response_model=HealthResponse, tags=["Health"])
def root():
    return HealthResponse(
        status="running",
        service="Health Insurance MAS — MCP Server",
        db_status="connected" if test_connection() else "disconnected",
        version="1.1.0",
    )


# ── Main agent endpoint ───────────────────────────────────────
@router.post("/query", response_model=QueryResponse, tags=["MCP Agent"])
def handle_query(request: QueryRequest):
    """
    Primary MCP endpoint — any health insurance question.
    Intent is auto-classified as informational / booking / mixed.
    Pass user_token (JWT) to enable booking confirmation inside mixed queries.
    """
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")
    logger.info(f"[/query] '{request.query[:80]}'")
    result = agent_run(request.query, request.user_token)
    logger.info(f"[/query] intent={result['intent']} slots={len(result.get('booking_options', []))}")
    return QueryResponse(**result)


# ── Availability ──────────────────────────────────────────────
@router.get("/availability", response_model=AvailabilityResponse, tags=["Live Data"])
def get_availability(
    policy_id: Optional[int] = Query(None, description="Filter by policy ID"),
    region:    Optional[str] = Query(None, description="e.g. Chennai, Mumbai"),
):
    """
    List open broker sessions.
    No auth required. Only returns slots with remaining_slots > 0.
    """
    try:
        data = live_agent.query_availability(policy_id=policy_id, region=region)
        return AvailabilityResponse(count=len(data), results=data)
    except Exception as e:
        logger.error(f"[/availability] {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ── Book a session (JWT protected) ───────────────────────────
@router.post("/book", response_model=BookingResponse, tags=["Live Data"])
def book_session(
    request:      BookingRequest,
    current_user: dict = Depends(get_current_user),   # JWT required
):
    """
    Create a confirmed booking in a single atomic DB transaction.

    What happens inside:
      1. Row-level FOR UPDATE lock on the availability slot
      2. Check remaining_slots > 0  →  409 if full
      3. Decrement remaining_slots
      4. INSERT into bookings  →  returns booking_id + status
      (If any step fails, the entire transaction rolls back)

    Requires: Authorization: Bearer <access_token> from POST /auth/login
    """
    user_id = int(current_user["sub"])

    try:
        result = live_agent.create_booking(
            user_id=user_id,
            policy_id=request.policy_id,
            session_id=request.session_id,
        )
        logger.info(
            f"[/book] CONFIRMED booking_id={result.get('booking_id')} "
            f"user_id={user_id} session={request.session_id}"
        )
        return BookingResponse(
            success=True,
            booking_id=result.get("booking_id"),
            status=result.get("status"),
            last_updated=str(result.get("last_updated", "")),
            message=f"Booking confirmed! Your booking ID is {result.get('booking_id')}.",
        )

    except ValueError as e:
        # Raised by create_booking when session not found or fully booked
        logger.warning(f"[/book] Booking rejected: {e}")
        raise HTTPException(status_code=409, detail=str(e))

    except Exception as e:
        # Any DB or unexpected error — transaction already rolled back
        logger.error(f"[/book] Unexpected error: {e}")
        raise HTTPException(status_code=500, detail="Booking failed. Please try again.")


# ── Policies ──────────────────────────────────────────────────
@router.get("/policies", response_model=PolicyResponse, tags=["Live Data"])
def list_policies():
    """List all active health insurance policies."""
    try:
        data = live_agent.get_all_policies()
        return PolicyResponse(count=len(data), policies=data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Brokers ───────────────────────────────────────────────────
@router.get("/brokers", response_model=BrokerResponse, tags=["Live Data"])
def list_brokers(region: str = Query(..., description="e.g. Chennai, Mumbai")):
    """Get all brokers in a given region."""
    try:
        data = live_agent.get_brokers_by_region(region)
        return BrokerResponse(count=len(data), brokers=data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── RAG debug ─────────────────────────────────────────────────
@router.get("/rag/chunks", tags=["Debug"])
def get_rag_chunks(query: str = Query(..., description="Query to retrieve KB chunks for")):
    """Debug: returns raw ChromaDB chunks for a given query."""
    from agents.rag_agent import RAGAgent
    chunks = RAGAgent().retrieve_only(query)
    return {"query": query, "chunk_count": len(chunks), "chunks": chunks}
