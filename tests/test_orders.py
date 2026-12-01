from datetime import datetime, timezone

import pytest
from bson import ObjectId

pytestmark = pytest.mark.anyio


async def insert_order(db, status="pendiente", phone="5491112345678", created_at=None) -> str:
    created_at = created_at or datetime.now(timezone.utc)
    result = await db.orders.insert_one(
        {
            "phone": phone,
            "name": "Juan",
            "text": "quiero pedir 2 ibuprofenos",
            "status": status,
            "history": [{"status": status, "at": created_at}],
            "created_at": created_at,
        }
    )
    return str(result.inserted_id)


async def test_list_filters_by_status(client, db):
    pending = await insert_order(db, "pendiente")
    await insert_order(db, "entregado")

    response = await client.get("/orders", params={"status": "pendiente"})

    assert response.status_code == 200
    assert [o["id"] for o in response.json()] == [pending]


async def test_list_filters_by_phone_and_since(client, db):
    await insert_order(db, phone="111", created_at=datetime(2026, 1, 1, tzinfo=timezone.utc))
    recent = await insert_order(db, phone="111", created_at=datetime(2026, 12, 1, tzinfo=timezone.utc))
    await insert_order(db, phone="222", created_at=datetime(2026, 12, 1, tzinfo=timezone.utc))

    response = await client.get("/orders", params={"phone": "111", "since": "2026-06-01T00:00:00Z"})

    assert [o["id"] for o in response.json()] == [recent]


async def test_get_order_detail(client, db):
    order_id = await insert_order(db)

    response = await client.get(f"/orders/{order_id}")

    assert response.status_code == 200
    assert response.json()["status"] == "pendiente"


async def test_valid_transition_updates_status_and_history(client, db):
    order_id = await insert_order(db, "pendiente")

    response = await client.patch(f"/orders/{order_id}/status", json={"status": "confirmado"})

    assert response.status_code == 200
    assert response.json()["status"] == "confirmado"
    assert [h["status"] for h in response.json()["history"]] == ["pendiente", "confirmado"]


@pytest.mark.parametrize(
    "current, target",
    [("pendiente", "entregado"), ("entregado", "cancelado"), ("cancelado", "confirmado"), ("confirmado", "pendiente")],
)
async def test_invalid_transition_returns_409(client, db, current, target):
    order_id = await insert_order(db, current)

    response = await client.patch(f"/orders/{order_id}/status", json={"status": target})

    assert response.status_code == 409
    assert (await db.orders.find_one({"_id": ObjectId(order_id)}))["status"] == current


@pytest.mark.parametrize("order_id", [str(ObjectId()), "not-an-id"])
async def test_unknown_order_returns_404(client, order_id):
    assert (await client.get(f"/orders/{order_id}")).status_code == 404
    assert (await client.patch(f"/orders/{order_id}/status", json={"status": "confirmado"})).status_code == 404


async def test_unknown_status_value_returns_422(client, db):
    order_id = await insert_order(db)

    response = await client.patch(f"/orders/{order_id}/status", json={"status": "volando"})

    assert response.status_code == 422
