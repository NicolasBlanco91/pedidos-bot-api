from datetime import datetime, timezone

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException
from pymongo import ReturnDocument

from app.db import get_db
from app.models import Order, Status, StatusUpdate

router = APIRouter(prefix="/orders", tags=["orders"])

# Current status -> statuses it can move to.
TRANSITIONS = {
    "pendiente": {"confirmado", "cancelado"},
    "confirmado": {"entregado", "cancelado"},
    "entregado": set(),
    "cancelado": set(),
}

# shortcut: lists return at most this many items, newest first; add pagination if a client needs more.
LIST_LIMIT = 100


def parse_id(order_id: str) -> ObjectId:
    if not ObjectId.is_valid(order_id):
        raise HTTPException(status_code=404, detail="Order not found")
    return ObjectId(order_id)


@router.get("", response_model=list[Order])
async def list_orders(
    status: Status | None = None,
    phone: str | None = None,
    since: datetime | None = None,
    db=Depends(get_db),
):
    query = {}
    if status:
        query["status"] = status
    if phone:
        query["phone"] = phone
    if since:
        query["created_at"] = {"$gte": since}
    docs = await db.orders.find(query).sort("created_at", -1).limit(LIST_LIMIT).to_list()
    return [Order.from_doc(doc) for doc in docs]


@router.get("/{order_id}", response_model=Order)
async def get_order(order_id: str, db=Depends(get_db)):
    doc = await db.orders.find_one({"_id": parse_id(order_id)})
    if doc is None:
        raise HTTPException(status_code=404, detail="Order not found")
    return Order.from_doc(doc)


@router.patch("/{order_id}/status", response_model=Order)
async def change_status(order_id: str, body: StatusUpdate, db=Depends(get_db)):
    oid = parse_id(order_id)
    allowed_from = [current for current, targets in TRANSITIONS.items() if body.status in targets]
    # Atomic: only updates if the current status allows the change, so two parallel PATCHes can't both win.
    doc = await db.orders.find_one_and_update(
        {"_id": oid, "status": {"$in": allowed_from}},
        {
            "$set": {"status": body.status},
            "$push": {"history": {"status": body.status, "at": datetime.now(timezone.utc)}},
        },
        return_document=ReturnDocument.AFTER,
    )
    if doc is not None:
        return Order.from_doc(doc)

    current = await db.orders.find_one({"_id": oid}, {"status": 1})
    if current is None:
        raise HTTPException(status_code=404, detail="Order not found")
    raise HTTPException(status_code=409, detail=f"Cannot change status from {current['status']} to {body.status}")
