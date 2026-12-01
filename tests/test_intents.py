import pytest

from app.intents import build_reply, detect_intent


@pytest.mark.parametrize(
    "text, intent",
    [
        ("Hola", "saludo"),
        ("Buenas tardes!", "saludo"),
        ("buen día", "saludo"),
        ("¿Cuánto sale el ibuprofeno?", "precio"),
        ("precio del paracetamol", "precio"),
        ("cuanto cuesta la amoxicilina", "precio"),
        ("Hola, quiero pedir 2 ibuprofenos", "pedido"),
        ("quiero hacer un pedido", "pedido"),
        ("quiero comprar paracetamol", "pedido"),
        ("¿Dónde está mi pedido?", "estado"),
        ("estado de mi pedido", "estado"),
        ("mi pedido ya salió?", "estado"),
        ("asdf", "desconocido"),
        ("gracias", "desconocido"),
    ],
)
def test_detect_intent(text, intent):
    assert detect_intent(text) == intent


def test_price_reply_uses_catalog():
    assert build_reply("precio", "cuánto sale el ibuprofeno") == "El ibuprofeno cuesta $3.500."


def test_price_reply_without_product_lists_catalog():
    assert "paracetamol" in build_reply("precio", "precio?")


def test_status_reply_without_orders():
    assert build_reply("estado", "mi pedido", None) == "Todavía no tenés pedidos."
