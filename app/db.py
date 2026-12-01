from fastapi import Request


async def create_indexes(db) -> None:
    # Unique phone: one conversation per customer. The webhook relies on it for idempotency.
    await db.conversations.create_index("phone", unique=True)
    await db.conversations.create_index("messages.message_id")
    await db.orders.create_index([("status", 1), ("created_at", -1)])


def get_db(request: Request):
    """FastAPI dependency. Tests override it to point at a temporary database."""
    return request.app.state.db
