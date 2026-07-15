# Health Insurance Multi-Agent System (MAS)

## Architecture

```
User / Client
    │
    ▼
MCP Server  (FastAPI — mcp_server/)
    │  CORS · logging middleware · X-Request-ID tracing
    │
    ├── /auth/register  →  creates user, bcrypt-hashes password
    ├── /auth/login     →  verifies password, returns JWT
    ├── /auth/me        →  returns profile (JWT required)
    │
    └── /query  →  Manager Node  (LangGraph Router)
                       │
                       ├── [informational] → Hybrid RAG Agent
                       │     ChromaDB vector search + vectorless rule templates
                       │
                       ├── [booking]       → Live Agent
                       │     SQL gen → PostgreSQL → booking write (JWT protected)
                       │
                       └── [mixed]         → RAG → Live → Aggregate → Merged response
```

## Tech Stack

| Layer          | Technology                                        |
|----------------|---------------------------------------------------|
| LLM            | Groq (LLaMA 3 70B) or Google Gemini 1.5           |
| Orchestration  | LangGraph StateGraph                              |
| RAG Pipeline   | LangChain + ChromaDB + HuggingFace Embeddings     |
| Vectorless     | Python dict rule templates (zero latency)         |
| Database       | PostgreSQL via SQLAlchemy dual-engine             |
| Auth           | bcrypt (password hashing) + PyJWT (token signing) |
| MCP Server     | FastAPI + Uvicorn + CORS + Logging Middleware     |
| Embeddings     | sentence-transformers/all-MiniLM-L6-v2            |

## Project Structure

```
health_insurance_mas/
├── .env                          # API keys and config — fill before running
├── requirements.txt
├── main.py                       # Uvicorn entry point
├── run_cli.py                    # Interactive CLI (no server needed)
│
├── auth/                         ← Auth system
│   ├── __init__.py
│   ├── models.py                 # RegisterRequest, LoginRequest, MeResponse
│   ├── routes.py                 # POST /auth/register, /auth/login, GET /auth/me
│   └── security.py               # bcrypt hash/verify + JWT create/decode + FastAPI dependency
│
├── mcp_server/                   ← MCP Server layer
│   ├── __init__.py
│   ├── server.py                 # FastAPI app factory — wires auth + agent routers
│   ├── routes.py                 # /query /availability /book /policies /brokers /rag/chunks
│   ├── models.py                 # Pydantic request/response models
│   └── middleware.py             # X-Request-ID logging + elapsed time tracing
│
├── agents/
│   ├── manager_agent.py          # Intent classify (informational/booking/mixed) + aggregator
│   ├── rag_agent.py              # Vectorless rules dict + ChromaDB retriever + LLM chain
│   ├── live_data_agent.py        # NL-to-SQL + availability query + create_booking()
│   └── graph.py                  # LangGraph StateGraph — compiled pipeline
│
├── config/
│   ├── settings.py               # Centralised env loader (Settings class)
│   └── llm_factory.py            # Returns Groq or Gemini LLM instance
│
├── utils/
│   ├── db_connection.py          # read_only_engine + booking_engine + run_query/run_write
│   └── rag_ingestor.py           # PDF → chunks → ChromaDB (run once)
│
├── db/
│   └── schema.sql                # 5 tables + seed data (policies, brokers, availability)
│
└── data/
    └── Health_Insurance_KB.pdf   ← Place your knowledge base PDF here
```

## Setup — Step by Step

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure environment
Edit `.env` with your credentials:
```env
LLM_PROVIDER=groq
GROQ_API_KEY=your_groq_key_here
DB_PASSWORD=your_postgres_password
MCP_SECRET_KEY=any-long-random-string
```

### 3. Create PostgreSQL database and run schema
```bash
createdb health_insurance_db
psql -U postgres -d health_insurance_db -f db/schema.sql
```

### 4. Ingest the knowledge base PDF
Place `Health_Insurance_KB.pdf` in `./data/`, then run once:
```bash
python -m utils.rag_ingestor
```

### 5. Start the server
```bash
uvicorn main:app --reload --port 8000
```
Open Swagger UI: **http://localhost:8000/docs**

Or use the CLI instead:
```bash
python run_cli.py
```

---

## Complete User Flow

### Step 1 — Register
```bash
POST /auth/register
{
  "name": "Shanmugavel",
  "email": "shanmugavel@example.com",
  "password": "securepass123",
  "age": 22,
  "preferred_region": "Chennai"
}
# Response: { "success": true, "user_id": 1 }
```

### Step 2 — Login → get JWT
```bash
POST /auth/login
{
  "email": "shanmugavel@example.com",
  "password": "securepass123"
}
# Response: { "access_token": "eyJhbGci...", "user_id": 1, "name": "Shanmugavel" }
```

### Step 3 — Ask any question (no auth needed)
```bash
POST /query
{
  "query": "What is health insurance and can I book a session for chronic illness?",
  "user_token": ""
}
```

### Step 4 — Book a session (JWT required)
```bash
# First check availability
GET /availability?region=Chennai

# Then book — pass JWT in Authorization header
POST /book
Authorization: Bearer eyJhbGci...
{
  "policy_id": 2,
  "session_id": "SES-CHN-003"
}
# Response: { "success": true, "booking_id": 1, "status": "confirmed" }
```

---

## All API Endpoints

| Method | Endpoint              | Auth         | Description                                    |
|--------|-----------------------|--------------|------------------------------------------------|
| GET    | `/`                   | No           | Health check + DB status                       |
| POST   | `/auth/register`      | No           | Create new user account                        |
| POST   | `/auth/login`         | No           | Login → returns JWT access_token               |
| GET    | `/auth/me`            | Bearer JWT   | Get current user profile                       |
| POST   | `/query`              | Optional JWT | Main MCP agent — any insurance question        |
| GET    | `/availability`       | No           | Open sessions (filter by policy_id or region)  |
| POST   | `/book`               | Bearer JWT   | Create confirmed booking                       |
| GET    | `/policies`           | No           | List all active policies                       |
| GET    | `/brokers?region=`    | No           | Brokers in a given region                      |
| GET    | `/rag/chunks?query=`  | No           | Debug: raw ChromaDB chunks for a query         |

---

## Access Control Design

| Engine           | Permissions                          | Used by                        |
|------------------|--------------------------------------|--------------------------------|
| read_only_engine | SELECT on all tables                 | Live Agent availability query  |
| booking_engine   | INSERT/UPDATE on bookings+availability | create_booking() after JWT auth |

- Passwords are **bcrypt-hashed** before storage — plain text is never stored.
- JWT tokens are signed with `MCP_SECRET_KEY`, expire after **24 hours**.
- The `/book` endpoint uses FastAPI `Depends(get_current_user)` — no valid JWT = 401.
- The Live Agent's `execute_sql()` guards against non-SELECT queries at runtime.
