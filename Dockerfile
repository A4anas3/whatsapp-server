FROM golang:bookworm AS builder

WORKDIR /build
COPY whatsapp-bridge/go.mod whatsapp-bridge/go.sum ./
RUN go mod download

COPY whatsapp-bridge/ ./
RUN CGO_ENABLED=1 go build -o /app/whatsapp-bridge main.go

FROM python:3.11-slim-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    ca-certificates \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY --from=builder /app/whatsapp-bridge /app/whatsapp-bridge
COPY whatsapp-mcp-server/ /app/whatsapp-mcp-server/
COPY telegram-mcp-server/ /app/telegram-mcp-server/
COPY unified_mcp.py /app/unified_mcp.py

RUN pip install --no-cache-dir httpx pydantic "mcp[cli]" telethon python-dotenv cryptography pillow

RUN mkdir -p /app/store/telegram

EXPOSE 8080

CMD ["/app/whatsapp-bridge"]
