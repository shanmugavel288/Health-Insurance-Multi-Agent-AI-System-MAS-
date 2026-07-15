# mcp_server/models.py
# Pydantic request/response models for agent endpoints

from pydantic import BaseModel, Field
from typing import Optional


class QueryRequest(BaseModel):
    query:      str = Field(..., description="Health insurance question or booking intent")
    user_token: str = Field("", description="JWT access_token (required for booking within a query)")

    model_config = {
        "json_schema_extra": {
            "examples": [{
                "query": "What is health insurance and can I book a session for chronic illness?",
                "user_token": "<your JWT access_token from /auth/login>"
            }]
        }
    }


class QueryResponse(BaseModel):
    query:           str
    intent:          str
    final_response:  str
    booking_options: list = []
    booking_result:  dict = {}
    error:           str  = ""


class AvailabilityResponse(BaseModel):
    count:   int
    results: list


class BookingRequest(BaseModel):
    policy_id:  int = Field(..., description="Policy to book")
    session_id: str = Field(..., description="Session ID from /availability results")

    model_config = {
        "json_schema_extra": {
            "examples": [{"policy_id": 2, "session_id": "SES-CHN-003"}]
        }
    }


class BookingResponse(BaseModel):
    success:      bool
    booking_id:   Optional[int] = None
    status:       Optional[str] = None
    last_updated: Optional[str] = None
    message:      str = ""


class PolicyResponse(BaseModel):
    count:    int
    policies: list


class BrokerResponse(BaseModel):
    count:   int
    brokers: list


class HealthResponse(BaseModel):
    status:    str
    service:   str
    db_status: str
    version:   str
