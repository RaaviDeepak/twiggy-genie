FROM python:3.11-slim

WORKDIR /app

COPY mcp-server/requirements.txt /app/mcp-server/requirements.txt
RUN pip install --no-cache-dir -r /app/mcp-server/requirements.txt

COPY mcp-server /app/mcp-server

WORKDIR /app/mcp-server
EXPOSE 8001

CMD ["python", "server.py"]
