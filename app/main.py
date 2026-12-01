from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError

from app import config
from app.db import create_indexes
from app.routers import conversations, orders, webhook


@asynccontextmanager
async def lifespan(app: FastAPI):
    # One client for the whole app: it keeps a connection pool, so requests reuse connections.
    # Short server selection timeout so /health answers fast when Mongo is down.
    # tz_aware: dates come back as UTC-aware datetimes, so the JSON shows them with "Z".
    app.state.client = AsyncMongoClient(config.MONGO_URL, serverSelectionTimeoutMS=2000, tz_aware=True)
    app.state.db = app.state.client[config.DB_NAME]
    await create_indexes(app.state.db)
    yield
    await app.state.client.close()


app = FastAPI(title="pedidos-bot-api", lifespan=lifespan)
app.include_router(webhook.router)
app.include_router(conversations.router)
app.include_router(orders.router)


@app.get("/health", tags=["health"])
async def health():
    try:
        await app.state.db.command("ping")
    except PyMongoError:
        return JSONResponse(status_code=503, content={"status": "error", "mongo": "down"})
    return {"status": "ok", "mongo": "ok"}
