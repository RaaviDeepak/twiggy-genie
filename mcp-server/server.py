import os
import sys
from pathlib import Path

MCP_DIR = Path(__file__).resolve().parent
if str(MCP_DIR) not in sys.path:
    sys.path.insert(0, str(MCP_DIR))

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import JSONResponse
import uvicorn

from auth.jwt_auth import BearerAuthMiddleware
from tools.cart import register_cart_tools
from tools.discovery import register_discovery_tools
from tools.orders import register_order_tools
from tools.user import register_user_tools

mcp = MCPServer(
    name="Twiggy Genie MCP",
    title="Twiggy Genie Food Ordering MCP Server",
    description=(
        "Remote MCP server for Twiggy Genie. Enables authenticated AI assistants "
        "(Claude, ChatGPT, Gemini, Genie) to discover restaurants, search menus, manage carts, "
        "place orders with explicit confirmation, and track deliveries."
    ),
    version="1.0.0",
)

register_discovery_tools(mcp)
register_cart_tools(mcp)
register_order_tools(mcp)
register_user_tools(mcp)


@mcp.custom_route("/health", methods=["GET"])
async def health_route(request):
    return JSONResponse({"status": "healthy", "service": "twiggy-mcp-server", "tools_count": 18})


def create_app():
    app = mcp.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=False,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )
    app.add_middleware(BearerAuthMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Mcp-Session-Id"],
    )
    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("MCP_PORT", "8001"))
    uvicorn.run(app, host="0.0.0.0", port=port)
