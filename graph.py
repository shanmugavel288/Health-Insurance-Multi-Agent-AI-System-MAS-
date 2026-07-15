# agents/manager_agent.py
# Manager Node — Intent classification, routing, and response aggregation

from typing import TypedDict, Literal
from langchain.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from config.llm_factory import get_llm


# ── Shared State ──────────────────────────────────────────────
class AgentState(TypedDict):
    query:           str
    intent:          str            # "informational" | "booking" | "mixed"
    user_token:      str            # JWT/session token; empty if unauthenticated
    rag_response:    str
    live_response:   str
    final_response:  str
    booking_options: list           # available slots returned by Live Agent
    booking_result:  dict           # confirmed booking record
    error:           str


# ── Intent Classification Prompt ──────────────────────────────
INTENT_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are the Manager Node for a Health Insurance Assistant.
Classify the user query into exactly one of these categories:

  - informational : Questions about health insurance types, policy coverage,
                    premiums, deductibles, co-pays, networks, eligibility, etc.
  - booking       : Requests to check broker/session availability or book a
                    consultation session for a specific policy.
  - mixed         : The query asks BOTH informational AND booking things at once.

Reply with exactly one word: informational, booking, or mixed.
No explanation. No punctuation. Just the single word."""),
    ("human", "{query}"),
])

# ── Aggregation Prompt ────────────────────────────────────────
AGGREGATE_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are a friendly Health Insurance Assistant.
Combine the following two responses into a single, coherent, helpful answer.
Do not repeat information. Be concise and structured.
If booking options are available, present them clearly at the end.

Informational response:
{rag_response}

Availability / booking response:
{live_response}
"""),
    ("human", "User's original question: {query}"),
])


class ManagerAgent:
    def __init__(self):
        self.llm             = get_llm(temperature=0.0)
        self.intent_chain    = INTENT_PROMPT | self.llm | StrOutputParser()
        self.aggregate_chain = AGGREGATE_PROMPT | self.llm | StrOutputParser()

    def classify_intent(self, state: AgentState) -> AgentState:
        print(f"\n[Manager] Classifying: '{state['query']}'")
        try:
            intent = self.intent_chain.invoke({"query": state["query"]}).strip().lower()
            if intent not in ("informational", "booking", "mixed"):
                intent = "informational"
            print(f"[Manager] Intent → {intent}")
            return {**state, "intent": intent}
        except Exception as e:
            return {**state, "intent": "informational", "error": str(e)}

    def route(self, state: AgentState) -> Literal["rag_agent", "live_agent", "both"]:
        intent = state.get("intent", "informational")
        if intent == "booking":
            return "live_agent"
        elif intent == "mixed":
            return "both"
        return "rag_agent"

    def aggregate_responses(self, state: AgentState) -> AgentState:
        print("[Manager] Aggregating RAG + Live responses.")
        try:
            merged = self.aggregate_chain.invoke({
                "rag_response":  state.get("rag_response", ""),
                "live_response": state.get("live_response", ""),
                "query":         state["query"],
            })
            return {**state, "final_response": merged}
        except Exception as e:
            combined = (
                state.get("rag_response", "") + "\n\n" + state.get("live_response", "")
            ).strip()
            return {**state, "final_response": combined, "error": str(e)}

    def finalise(self, state: AgentState) -> AgentState:
        if state.get("rag_response") and not state.get("final_response"):
            return {**state, "final_response": state["rag_response"]}
        if state.get("live_response") and not state.get("final_response"):
            return {**state, "final_response": state["live_response"]}
        return state
