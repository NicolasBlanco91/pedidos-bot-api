"""Rule-based intent detection.

Pure functions (no database, no I/O) so they are easy to test and can later be replaced by an LLM
without touching the routers.
"""

import unicodedata

# Fixed catalog for the "precio" intent. Prices in ARS.
CATALOG = {"ibuprofeno": 3500, "paracetamol": 2800, "amoxicilina": 9200}

# Checked in order, first match wins:
# - "estado" goes before "pedido" because "mi pedido" contains "pedido".
# - "saludo" goes last so "Hola, quiero pedir..." is detected as "pedido".
RULES = [
    ("estado", ("estado", "mi pedido", "donde esta")),
    ("pedido", ("quiero pedir", "pedido", "comprar")),
    ("precio", ("precio", "cuanto sale", "cuesta", "cuanto vale")),
    ("saludo", ("hola", "buenas", "buen dia")),
]

MENU = (
    "¡Hola! Soy el bot de la farmacia. Podés:\n"
    "- consultar un precio: \"¿cuánto sale el ibuprofeno?\"\n"
    "- hacer un pedido: \"quiero pedir 2 paracetamol\"\n"
    "- ver tu pedido: \"¿dónde está mi pedido?\""
)
HELP = "No te entendí. Escribí \"hola\" para ver las opciones."


def normalize(text: str) -> str:
    """Lowercase and remove accents, so "Cuánto" matches "cuanto"."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def detect_intent(text: str) -> str:
    clean = normalize(text)
    for intent, keywords in RULES:
        if any(keyword in clean for keyword in keywords):
            return intent
    return "desconocido"


def find_product(text: str) -> str | None:
    clean = normalize(text)
    return next((product for product in CATALOG if product in clean), None)


def format_price(amount: int) -> str:
    return "$" + f"{amount:,}".replace(",", ".")


def build_reply(intent: str, text: str, order: dict | None = None) -> str:
    """Bot answer for an intent. `order` is the new order ("pedido") or the latest one ("estado")."""
    if intent == "saludo":
        return MENU
    if intent == "precio":
        product = find_product(text)
        if product is None:
            return "¿De qué producto? Tenemos: " + ", ".join(CATALOG) + "."
        return f"El {product} cuesta {format_price(CATALOG[product])}."
    if intent == "pedido":
        return f"¡Listo! Tu pedido es el número {order['_id']}. Te avisamos cuando lo confirmemos."
    if intent == "estado":
        if order is None:
            return "Todavía no tenés pedidos."
        return f"Tu último pedido ({order['_id']}) está {order['status']}."
    return HELP
