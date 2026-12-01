from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException

from app.db import get_db
from app.models import Conversation, ConversationSummary
from app.routers.orders import LIST_LIMIT

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationSummary])
async def list_conversations(phone: str | None = None, since: datetime | None = None, db=Depends(get_db)):
    query = {}
    if phone:
        query["phone"] = phone
    if since:
        query["updated_at"] = {"$gte": since}
    # Projection {"messages": 0}: the list does not load each conversation's full history.
    cursor = db.conversations.find(query, {"messages": 0}).sort("updated_at", -1).limit(LIST_LIMIT)
    return await cursor.to_list()


@router.get("/{phone}", response_model=Conversation)
async def get_conversation(phone: str, db=Depends(get_db)):
    doc = await db.conversations.find_one({"phone": phone})
    if doc is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return doc
