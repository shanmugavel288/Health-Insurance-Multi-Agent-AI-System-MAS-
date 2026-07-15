# run_cli.py
# Interactive CLI for the Health Insurance MAS

from agents.graph import run_query
import json

BANNER = """
╔══════════════════════════════════════════════════════════════╗
║        HEALTH INSURANCE MAS — AGENTIC AI ASSISTANT          ║
║  Manager Node + Hybrid RAG Agent + Live Agent + MCP Server  ║
╠══════════════════════════════════════════════════════════════╣
║  Type your question and press Enter.                         ║
║  Prefix with  token:<your_token>  to include an auth token.  ║
║  Type 'exit' or 'quit' to stop.                              ║
╚══════════════════════════════════════════════════════════════╝
"""

SAMPLE_QUERIES = [
    "What is health insurance?",
    "What is a deductible?",
    "What policies cover chronic illness?",
    "Show me available sessions in Chennai.",
    "What is health insurance and can I book a session for chronic illness?",
    "Tell me about the Premium Comprehensive plan and book a session.",
    "What is a co-pay?",
    "Are there family plans available?",
]


def main():
    print(BANNER)
    print("Sample queries:")
    for i, q in enumerate(SAMPLE_QUERIES, 1):
        print(f"  {i}. {q}")
    print()
    print("Demo auth token: demo1234  (prefix: token:demo1234 your question)\n")

    while True:
        try:
            raw = input("You: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n[Exiting] Goodbye!")
            break

        if not raw:
            continue
        if raw.lower() in ("exit", "quit", "q"):
            print("[Exiting] Goodbye!")
            break

        # Parse optional token prefix
        token = ""
        query = raw
        if raw.startswith("token:"):
            parts = raw.split(" ", 1)
            token = parts[0].replace("token:", "").strip()
            query = parts[1].strip() if len(parts) > 1 else ""

        if not query:
            print("Please provide a question after the token.\n")
            continue

        print("\n" + "─" * 62)
        result = run_query(query, token)
        print(f"[Intent Detected]  {result['intent'].upper()}")
        print("─" * 62)
        print(f"Assistant:\n{result['final_response']}")
        if result.get("booking_options"):
            print(f"\n[Booking Options] {len(result['booking_options'])} slot(s) found.")
        if result.get("booking_result"):
            br = result["booking_result"]
            print(f"[Booking Confirmed] ID={br.get('booking_id')} Status={br.get('status')}")
        if result.get("error"):
            print(f"\n[Warning] {result['error']}")
        print("─" * 62 + "\n")


if __name__ == "__main__":
    main()
