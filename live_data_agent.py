# agents/graph.py
# LangGraph StateGraph — orchestration pipeline

from langgraph.graph import StateGraph, END
from agents.manager_agent import ManagerAgent, AgentState
from agents.rag_agent import RAGAgent
from agents.live_data_agent import LiveDataAgent


def build_graph() -> StateGraph:
    manager = ManagerAgent()
    rag     = RAGAgent()
    live    = LiveDataAgent()

    graph = StateGraph(AgentState)

    graph.add_node("classify_intent", manager.classify_intent)
    graph.add_node("rag_node",        rag.run)
    graph.add_node("live_node",       live.run)
    graph.add_node("aggregate",       manager.aggregate_responses)
    graph.add_node("finalise",        manager.finalise)

    graph.set_entry_point("classify_intent")

    # Route from Manager → agent(s)
    graph.add_conditional_edges(
        "classify_intent",
        manager.route,
        {
            "rag_agent":  "rag_node",
            "live_agent": "live_node",
            "both":       "rag_node",   # mixed: RAG first, then Live
        },
    )

    # After RAG: if mixed → go to Live; else → finalise
    graph.add_conditional_edges(
        "rag_node",
        lambda s: "live_node" if s.get("intent") == "mixed" else "finalise",
        {"live_node": "live_node", "finalise": "finalise"},
    )

    # After Live: if mixed → aggregate; else → finalise
    graph.add_conditional_edges(
        "live_node",
        lambda s: "aggregate" if s.get("intent") == "mixed" else "finalise",
        {"aggregate": "aggregate", "finalise": "finalise"},
    )

    graph.add_edge("aggregate", END)
    graph.add_edge("finalise",  END)

    return graph.compile()


# Module-level compiled graph (singleton)
health_graph = build_graph()


def run_query(user_query: str, user_token: str = "") -> dict:
    """
    Main entry point.
    Accepts a user question + optional auth token,
    runs the full graph, returns intent + final_response + booking data.
    """
    initial_state: AgentState = {
        "query":           user_query,
        "intent":          "",
        "user_token":      user_token,
        "rag_response":    "",
        "live_response":   "",
        "final_response":  "",
        "booking_options": [],
        "booking_result":  {},
        "error":           "",
    }
    final = health_graph.invoke(initial_state)
    return {
        "query":           final["query"],
        "intent":          final["intent"],
        "final_response":  final["final_response"],
        "booking_options": final.get("booking_options", []),
        "booking_result":  final.get("booking_result", {}),
        "error":           final.get("error", ""),
    }
