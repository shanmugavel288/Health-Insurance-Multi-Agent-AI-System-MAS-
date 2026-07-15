# agents/rag_agent.py
# Hybrid RAG Agent — vector retrieval (ChromaDB) + vectorless rule templates

from langchain.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough
from config.llm_factory import get_llm
from utils.rag_ingestor import get_vectorstore
from agents.manager_agent import AgentState


# ── Vectorless rule-based templates (fast, deterministic) ─────
VECTORLESS_RULES: dict[str, str] = {
    "what is health insurance":
        "Health insurance is a contract between you and an insurer where the insurer "
        "pays for covered medical expenses in exchange for a monthly premium.",
    "co-pay":
        "A co-pay is a fixed out-of-pocket amount you pay for a covered service "
        "(e.g. ₹500 per GP visit), separate from your deductible.",
    "deductible":
        "A deductible is the amount you must pay for covered health services before "
        "your insurance plan starts to pay.",
    "premium":
        "A premium is the monthly amount you pay to maintain your health insurance "
        "coverage, regardless of whether you use medical services.",
    "network":
        "An insurance network is the group of hospitals, clinics, and doctors that "
        "have agreed to provide services at negotiated rates for your plan.",
    "eligibility":
        "Eligibility criteria define who qualifies for a given health insurance plan, "
        "such as age range, employment status, or pre-existing condition review.",
    "chronic illness":
        "Chronic illness coverage includes conditions like diabetes, hypertension, "
        "asthma, and heart disease. Our Chronic Care Shield plan is specifically "
        "designed for these needs.",
    "family plan":
        "A family health plan covers the primary insured, spouse, and dependents "
        "under a single policy at a combined premium.",
}

RAG_PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You are a knowledgeable Health Insurance Expert.
Answer the user's question using ONLY the context provided below.
Be accurate, helpful, and concise. If the context doesn't contain enough
information, say "I don't have enough information about that in my knowledge base."

Context:
{context}
"""),
    ("human", "{question}"),
])


def format_docs(docs) -> str:
    return "\n\n".join(
        f"[Source: Page {doc.metadata.get('page', '?')}]\n{doc.page_content}"
        for doc in docs
    )


class RAGAgent:
    def __init__(self):
        self.llm = get_llm(temperature=0.1)
        print("[RAG Agent] Loading vector store from ChromaDB...")
        self.vectorstore = get_vectorstore()
        self.retriever   = self.vectorstore.as_retriever(
            search_type="similarity",
            search_kwargs={"k": 5},
        )
        self.chain = (
            {"context": self.retriever | format_docs, "question": RunnablePassthrough()}
            | RAG_PROMPT
            | self.llm
            | StrOutputParser()
        )
        print("[RAG Agent] Ready.")

    # ── Vectorless lookup ─────────────────────────────────────
    def _vectorless_lookup(self, query: str) -> str | None:
        q = query.lower()
        for keyword, answer in VECTORLESS_RULES.items():
            if keyword in q:
                return answer
        return None

    # ── LangGraph node ────────────────────────────────────────
    def run(self, state: AgentState) -> AgentState:
        query = state["query"]
        print(f"[RAG Agent] Processing: '{query}'")

        # 1. Vectorless retrieval (rule templates) — instant, no LLM call
        quick = self._vectorless_lookup(query)
        if quick:
            print("[RAG Agent] Vectorless hit.")
            return {**state, "rag_response": quick}

        # 2. Vector retrieval (ChromaDB + LLM)
        try:
            answer = self.chain.invoke(query)
            print(f"[RAG Agent] Vector answer generated ({len(answer)} chars).")
            return {**state, "rag_response": answer}
        except Exception as e:
            print(f"[RAG Agent] ERROR: {e}")
            return {**state, "rag_response": "", "error": str(e)}

    def retrieve_only(self, query: str) -> list[dict]:
        """Return raw chunks — useful for debugging."""
        docs = self.retriever.invoke(query)
        return [
            {"content": d.page_content, "page": d.metadata.get("page"),
             "source": d.metadata.get("source")}
            for d in docs
        ]
