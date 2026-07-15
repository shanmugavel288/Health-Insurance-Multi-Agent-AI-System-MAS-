# main.py
# Entry point — imports the MCP Server app and starts uvicorn

from mcp_server.server import app
from config.settings import settings

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.MCP_HOST,
        port=settings.MCP_PORT,
        reload=True,
    )
