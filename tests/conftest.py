from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pymongo import AsyncMongoClient

from app import config
from app.db import create_indexes, get_db
from app.main import app


@pytest.fixture
def anyio_backend():
    # Async tests run with anyio's pytest plugin (installed with FastAPI), on asyncio.
    return "asyncio"


@pytest.fixture
async def db():
    """A fresh database per test, dropped at the end."""
    client = AsyncMongoClient(config.MONGO_URL, serverSelectionTimeoutMS=2000, tz_aware=True)
    database = client[f"test_{uuid4().hex}"]
    await create_indexes(database)
    yield database
    await client.drop_database(database.name)
    await client.close()


@pytest.fixture
async def client(db):
    app.dependency_overrides[get_db] = lambda: db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        yield http
    app.dependency_overrides.clear()
