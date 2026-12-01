# pedidos-bot-api

![tests](https://github.com/NicolasBlanco91/pedidos-bot-api/actions/workflows/tests.yml/badge.svg)

API en **Python + FastAPI** que recibe mensajes de un bot de WhatsApp por **webhook**, detecta qué quiere el cliente (saludo, precio, pedido o estado), guarda las conversaciones y los pedidos en **MongoDB** y expone endpoints para consultarlos y cambiar el estado de los pedidos. Todo corre con **Docker Compose**.

No se conecta a WhatsApp de verdad: el webhook recibe un JSON con el formato de un mensaje, y se prueba con `curl`, con Swagger o con los tests.

## Cómo funciona

```mermaid
flowchart LR
    WA[Bot de WhatsApp] -->|POST /webhook/messages| API[FastAPI]
    API --> DUP{¿message_id<br/>ya recibido?}
    DUP -->|sí| ORIG[Devuelve la<br/>respuesta original]
    DUP -->|no| INT[intents.py<br/>detecta la intención]
    INT -->|pedido| ORD[(orders)]
    INT -->|estado| ORD
    INT --> CONV[(conversations)]
    CONV --> RESP[Respuesta del bot]
    OP[Operador] -->|GET /orders<br/>PATCH /orders/id/status| ORD
```

## Stack

- Python 3.12, FastAPI, Pydantic v2
- MongoDB 7 con PyMongo (cliente async `AsyncMongoClient`)
- Docker y Docker Compose
- pytest y httpx para los tests
- GitHub Actions para la integración continua (CI)

## Cómo correrlo

Requisito: tener [Docker Desktop](https://www.docker.com/products/docker-desktop/) instalado y abierto.

```bash
docker compose up --build
```

- API: http://localhost:8000
- Documentación interactiva (Swagger): http://localhost:8000/docs

Para ver los datos de Mongo desde el navegador, levantá también mongo-express. Queda en http://localhost:8081, con usuario `admin` y contraseña `pass`:

```bash
docker compose --profile dev up --build
```

Para apagar todo: `docker compose down`. Los datos quedan guardados en el volumen `mongo_data`.

![Swagger](docs/swagger.png)

## Ejemplos con curl

> En Windows, correlos desde **Git Bash**. PowerShell maneja distinto las comillas del JSON.

**Estado de la API:**

```bash
curl -s localhost:8000/health
# {"status":"ok","mongo":"ok"}
```

**Llega un mensaje de pedido:**

```bash
curl -s -X POST localhost:8000/webhook/messages \
  -H "Content-Type: application/json" \
  -d '{"message_id": "wamid.123", "from": "5491112345678", "name": "Juan", "text": "Hola, quiero pedir 2 ibuprofenos", "timestamp": "2026-12-01T14:30:00Z"}'
# {"message_id":"wamid.123","intent":"pedido","reply":"¡Listo! Tu pedido es el número 6b0f...a1. Te avisamos cuando lo confirmemos."}
```

Si mandás el mismo comando otra vez, la respuesta es idéntica y no se crea un segundo pedido.

**Consulta de precio:**

```bash
curl -s -X POST localhost:8000/webhook/messages \
  -H "Content-Type: application/json" \
  -d '{"message_id": "wamid.124", "from": "5491112345678", "name": "Juan", "text": "Cuanto sale el paracetamol?", "timestamp": "2026-12-01T14:31:00Z"}'
# {"message_id":"wamid.124","intent":"precio","reply":"El paracetamol cuesta $2.800."}
```

**Pedidos pendientes:**

```bash
curl -s "localhost:8000/orders?status=pendiente"
```

**Confirmar un pedido** (reemplazá `ID_DEL_PEDIDO` por el `id` que devolvió el comando anterior):

```bash
curl -s -X PATCH localhost:8000/orders/ID_DEL_PEDIDO/status \
  -H "Content-Type: application/json" \
  -d '{"status": "confirmado"}'
```

Si después intentás volverlo a `pendiente`, la API responde `409 Conflict`.

**Historial de la conversación:**

```bash
curl -s localhost:8000/conversations/5491112345678
```

## Endpoints

| Método | Ruta | Qué hace |
|---|---|---|
| `POST` | `/webhook/messages` | Recibe un mensaje, lo guarda, detecta la intención y devuelve la respuesta del bot. Si la intención es un pedido, lo crea. |
| `GET` | `/conversations` | Lista las conversaciones, sin los mensajes. Filtros: `phone`, `since`. |
| `GET` | `/conversations/{phone}` | Historial de mensajes de un teléfono. |
| `GET` | `/orders` | Lista los pedidos. Filtros: `status`, `phone`, `since`. |
| `GET` | `/orders/{id}` | Detalle de un pedido con su historial de estados. |
| `PATCH` | `/orders/{id}/status` | Cambia el estado. Devuelve `409` si la transición no es válida y `404` si el pedido no existe. |
| `GET` | `/health` | Estado de la API y de la conexión a Mongo (`503` si Mongo no responde). |

Los listados devuelven hasta 100 resultados, del más nuevo al más viejo.

### Estados de un pedido

```mermaid
stateDiagram-v2
    [*] --> pendiente
    pendiente --> confirmado
    pendiente --> cancelado
    confirmado --> entregado
    confirmado --> cancelado
```

### Intenciones

| Intención | Palabras clave | Respuesta |
|---|---|---|
| `saludo` | hola, buenas, buen día | Menú de opciones |
| `precio` | precio, cuánto sale, cuesta | Precio del producto (catálogo fijo) o lista de productos |
| `pedido` | quiero pedir, pedido, comprar | Crea el pedido y responde con su número |
| `estado` | estado, mi pedido, dónde está | Estado del último pedido de ese teléfono |
| `desconocido` | cualquier otra cosa | Mensaje de ayuda |

## Tests

Los tests usan un Mongo real. Cada test crea una base temporal y la borra al terminar.

```bash
docker compose up -d mongo
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt   # en Linux o Mac: .venv/bin/pip
.venv/Scripts/python -m pytest -v
```

En GitHub Actions corren en cada push, con Mongo levantado como servicio del workflow.

## Decisiones técnicas

- **Idempotencia sin condiciones de carrera.** WhatsApp puede reenviar un mensaje si el servidor tarda en responder. El mensaje se guarda con una sola operación atómica: un `update_one` con `upsert` que solo agrega el mensaje si la conversación todavía no tiene ese `message_id`. Si ya lo tiene, el índice único en `phone` frena la inserción y la API devuelve la respuesta original. No hay un paso de "leer y después escribir" que dos requests simultáneos puedan pisar.
- **Transiciones de estado atómicas.** `PATCH /orders/{id}/status` actualiza el pedido solo si su estado actual permite el cambio, en la misma operación (`find_one_and_update`). Las transiciones válidas están en un diccionario (`TRANSITIONS`), que funciona como una máquina de estados.
- **Intenciones como funciones puras.** `intents.py` no toca la base ni la red: recibe texto y devuelve la intención y la respuesta. Así se testea sin Mongo y se puede reemplazar por un LLM sin cambiar los routers.
- **Documentos en vez de tablas.** Cada conversación es un documento con sus mensajes adentro, porque siempre se leen juntos. Los pedidos van en una colección aparte porque se consultan y se filtran por su cuenta.
- **PyMongo async en vez de Motor.** MongoDB marcó Motor como obsoleto en 2025 y recomienda el cliente async nativo de PyMongo.
- **Docker.** La imagen usa `python:3.12-slim` y corre con un usuario sin privilegios de root. Mongo y mongo-express solo escuchan en `127.0.0.1`, porque no tienen autenticación.

## Próximos pasos

- Clasificar la intención con un LLM, manteniendo las reglas como respaldo.
- Validar la firma HMAC del webhook para aceptar solo mensajes del proveedor real.
- Guardar mensaje y pedido en una transacción, que requiere Mongo en modo replica set.
- Paginación en los listados.

## Estructura

```
app/
├── main.py           # app FastAPI, conexión a Mongo, /health
├── config.py         # variables de entorno
├── db.py             # índices y dependencia get_db
├── models.py         # modelos Pydantic de entrada y salida
├── intents.py        # reglas de intención (funciones puras)
└── routers/
    ├── webhook.py
    ├── conversations.py
    └── orders.py
tests/                # pytest + httpx contra un Mongo real
```
