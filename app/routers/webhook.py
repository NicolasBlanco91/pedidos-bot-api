from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from pymongo.errors import DuplicateKeyError

from app.db import get_db
from app.intents import build_reply, detect_intent
from app.models import IncomingMessage, WebhookResponse

router = APIRouter(tags=["webhook"])


def reply_id(message_id: str) -> str:
    """The bot's answer is stored with an id derived from the incoming one, so a duplicate can find it."""
    return f"{message_id}:reply"


@router.post("/webhook/messages", response_model=WebhookResponse)
async def receive_message(msg: IncomingMessage, db=Depends(get_db)):
    intent = detect_intent(msg.text)
    if not await save_incoming(db, msg, intent):
        return await previous_result(db, msg.message_id)

    now = datetime.now(timezone.utc)
    order = None
    if intent == "pedido":
        order = {
            "phone": msg.phone,
            "name": msg.name,
            "text": msg.text,
            "status": "pendiente",
            "history": [{"status": "pendiente", "at": now}],
            "created_at": now,
        }
        await db.orders.insert_one(order)  # adds the generated _id to the dict
    elif intent == "estado":
        order = await db.orders.find_one({"phone": msg.phone}, sort=[("created_at", -1)])

    reply = build_reply(intent, msg.text, order)
    outgoing = {"message_id": reply_id(msg.message_id), "direction": "out", "text": reply, "intent": intent, "at": now}
    await db.conversations.update_one({"phone": msg.phone}, {"$push": {"messages": outgoing}})
    return WebhookResponse(message_id=msg.message_id, intent=intent, reply=reply)


async def save_incoming(db, msg: IncomingMessage, intent: str) -> bool:
    """Append the message to the phone's conversation. Returns False if this message_id was already stored."""
    incoming = {"message_id": msg.message_id, "direction": "in", "text": msg.text, "intent": intent, "at": msg.timestamp}

    async def push():
        # Atomic: the filter matches only a conversation that does not contain this message yet.
        # If it already contains it, the upsert tries to create a second conversation for the same
        # phone and the unique index on phone raises DuplicateKeyError.
        await db.conversations.update_one(
            {"phone": msg.phone, "messages.message_id": {"$ne": msg.message_id}},
            {
                "$push": {"messages": incoming},
                "$set": {"name": msg.name, "updated_at": datetime.now(timezone.utc)},
            },
            upsert=True,
        )

    try:
        await push()
    except DuplicateKeyError:
        if await db.conversations.find_one({"messages.message_id": msg.message_id}, {"_id": 1}):
            return False
        # Not a duplicate: a parallel request created this phone's conversation first. Now the filter matches it.
        await push()
    return True


async def previous_result(db, message_id: str) -> WebhookResponse:
    conversation = await db.conversations.find_one({"messages.message_id": message_id})
    by_id = {m["message_id"]: m for m in conversation["messages"]}
    answer = by_id.get(reply_id(message_id))
    return WebhookResponse(
        message_id=message_id,
        intent=by_id[message_id]["intent"],
        reply=answer["text"] if answer else None,
    )
