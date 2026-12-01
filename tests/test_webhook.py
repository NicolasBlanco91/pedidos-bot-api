import pytest

pytestmark = pytest.mark.anyio

PHONE = "5491112345678"


def message(message_id: str, text: str) -> dict:
    return {
        "message_id": message_id,
        "from": PHONE,
        "name": "Juan",
        "text": text,
        "timestamp": "2026-12-01T14:30:00Z",
    }


async def test_new_message_is_saved_with_bot_reply(client, db):
    response = await client.post("/webhook/messages", json=message("wamid.1", "Hola"))

    assert response.status_code == 200
    assert response.json()["intent"] == "saludo"
    conversation = await db.conversations.find_one({"phone": PHONE})
    assert conversation["name"] == "Juan"
    assert [(m["direction"], m["intent"]) for m in conversation["messages"]] == [("in", "saludo"), ("out", "saludo")]


async def test_repeated_message_id_is_not_duplicated(client, db):
    first = await client.post("/webhook/messages", json=message("wamid.1", "quiero pedir 2 ibuprofenos"))
    second = await client.post("/webhook/messages", json=message("wamid.1", "quiero pedir 2 ibuprofenos"))

    assert second.status_code == 200
    assert second.json() == first.json()
    conversation = await db.conversations.find_one({"phone": PHONE})
    assert len(conversation["messages"]) == 2
    assert await db.orders.count_documents({}) == 1


async def test_order_message_creates_order(client, db):
    response = await client.post("/webhook/messages", json=message("wamid.1", "Hola, quiero pedir 2 ibuprofenos"))

    order = await db.orders.find_one({"phone": PHONE})
    assert order["status"] == "pendiente"
    assert order["text"] == "Hola, quiero pedir 2 ibuprofenos"
    assert [h["status"] for h in order["history"]] == ["pendiente"]
    assert str(order["_id"]) in response.json()["reply"]


async def test_status_message_returns_latest_order(client):
    await client.post("/webhook/messages", json=message("wamid.1", "quiero pedir paracetamol"))
    response = await client.post("/webhook/messages", json=message("wamid.2", "¿dónde está mi pedido?"))

    assert response.json()["intent"] == "estado"
    assert "pendiente" in response.json()["reply"]


async def test_missing_field_is_rejected(client):
    payload = message("wamid.1", "hola")
    del payload["from"]

    response = await client.post("/webhook/messages", json=payload)

    assert response.status_code == 422


async def test_conversation_history_and_list(client):
    await client.post("/webhook/messages", json=message("wamid.1", "Hola"))

    detail = await client.get(f"/conversations/{PHONE}")
    listing = await client.get("/conversations", params={"phone": PHONE})

    assert [m["direction"] for m in detail.json()["messages"]] == ["in", "out"]
    assert listing.json() == [{"phone": PHONE, "name": "Juan", "updated_at": detail.json()["updated_at"]}]
    assert (await client.get("/conversations/999")).status_code == 404
