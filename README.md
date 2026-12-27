# Twiggy Genie — AI-Powered Food Ordering Platform (MCP)

Twiggy Genie is an end-to-end, production-style food delivery platform powered by the **Model Context Protocol (MCP)**. Users can discover restaurants, enforce strict dietary/allergy constraints, manage carts, place orders with explicit confirmation, and track simulated deliveries through both **Twiggy's Genie Web App** and **external MCP-compatible AI assistants** (Claude, ChatGPT, Gemini, MCP Inspector).

---

## Architecture

1. **Twiggy Commerce API (`backend/`)**: FastAPI + SQLAlchemy + PostgreSQL/SQLite + JWT Auth + Background Order Status Simulator + Genie SSE Chat Agent.
2. **Twiggy MCP Server (`mcp-server/`)**: Independent remote MCP server using the official Python `mcp` SDK (`MCPServer`) with **Streamable HTTP** transport (`/mcp`), per-user Bearer JWT authentication, and 18 commerce tools.
3. **Genie Web Application (`frontend/`)**: React + TypeScript + Vite + Tailwind CSS + Framer Motion + Lucide React + React Router + Axios.

---

## Quick Start (Local Development)

### 1. Environment Variables
```bash
cp .env.example .env
```
Update `DATABASE_URL` in `.env` for PostgreSQL (e.g. `postgresql://postgres:postgres@localhost:5433/twiggy_genie`) or leave default SQLite for zero-config local testing.

### 2. Seed the Dataset
```bash
python dataset/seed.py
```
Seeds 120 restaurants (`R001`–`R120`), 3,000 dishes (`D0001`–`D3000`), allergens, and a demo user:
- **Email:** `demo@twiggygenie.in`
- **Password:** `Demo@1234`

If the remote dataset ZIP is unavailable, upload `restaurants.json` and `dishes.json` via `POST /api/admin/dataset/import`.

### 3. Run All Services
**Terminal 1 — Commerce API (port 8000):**
```bash
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Swagger / OpenAPI docs: `http://localhost:8000/docs`

**Terminal 2 — Remote MCP Server (port 8001):**
```bash
cd mcp-server
python server.py
```
Streamable HTTP MCP endpoint: `http://localhost:8001/mcp`

**Terminal 3 — React Frontend (port 5173):**
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`

---

## Docker Compose Deployment

```bash
docker compose up --build
```
- **Frontend:** `http://localhost:5173`
- **Commerce API:** `http://localhost:8000` (`http://localhost:8000/docs`)
- **Remote MCP Server:** `http://localhost:8001/mcp`
- **PostgreSQL 16:** `localhost:5432` (initialized with `database/schema.sql`)

---

## External MCP Client Connection Guide

- **MCP Server URL:** `http://localhost:8001/mcp`
- **Transport:** `Streamable HTTP`
- **Authentication:** `Authorization: Bearer <JWT_TOKEN>` (obtain `<JWT_TOKEN>` via `POST /api/auth/login` or `POST /api/auth/register`)

### MCP Inspector
```bash
npx @modelcontextprotocol/inspector
```
1. Select **Streamable HTTP** transport.
2. Enter URL: `http://localhost:8001/mcp`
3. Add Header: `Authorization: Bearer <your_jwt_token>`
4. Click **Connect** and inspect/invoke all 18 tools.

### Example Client Config (Claude / MCP Clients)
```json
{
  "mcpServers": {
    "twiggy-genie": {
      "transport": "streamable-http",
      "url": "http://localhost:8001/mcp",
      "headers": {
        "Authorization": "Bearer <YOUR_JWT_TOKEN>"
      }
    }
  }
}
```

### Exposed MCP Tools (18)
- **Discovery:** `search_restaurants`, `get_restaurant_details`, `search_menu`, `get_menu_item_details`
- **Cart:** `get_cart`, `add_to_cart`, `update_cart_item`, `remove_from_cart`, `clear_cart`, `calculate_cart_total`
- **Orders:** `checkout`, `place_order`, `get_order_details`, `get_order_history`, `track_order`, `cancel_order`
- **User:** `get_user_profile`, `update_user_preferences`

---

## Running Automated Tests

```bash
# Backend Commerce API, Genie AI Agent, and Order Simulator tests
cd backend
pytest -v

# Remote MCP Server Streamable HTTP tests
cd mcp-server
pytest -v
```
