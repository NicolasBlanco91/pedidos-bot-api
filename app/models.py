from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Status = Literal["pendiente", "confirmado", "entregado", "cancelado"]


class IncomingMessage(BaseModel):
    """Payload sent by the WhatsApp bot to the webhook."""

    message_id: str = Field(min_length=1, examples=["wamid.123"])
    # "from" is a Python keyword, so the field is called phone and reads the "from" key of the JSON.
    phone: str = Field(alias="from", min_length=1, examples=["5491112345678"])
    name: str | None = Field(default=None, examples=["Juan"])
    text: str = Field(examples=["Hola, quiero pedir 2 ibuprofenos"])
    timestamp: datetime


class WebhookResponse(BaseModel):
    message_id: str
    intent: str
    # None only if a duplicate arrives while the original is still being processed.
    reply: str | None


class StatusChange(BaseModel):
    status: Status
    at: datetime


class Order(BaseModel):
    id: str
    phone: str
    name: str | None
    text: str
    status: Status
    history: list[StatusChange]
    created_at: datetime

    @classmethod
    def from_doc(cls, doc: dict) -> "Order":
        # Mongo's ObjectId is not JSON, so the API exposes it as a string "id".
        return cls(id=str(doc["_id"]), **doc)


class StatusUpdate(BaseModel):
    status: Status


class Message(BaseModel):
    message_id: str
    direction: Literal["in", "out"]
    text: str
    intent: str
    at: datetime


class ConversationSummary(BaseModel):
    phone: str
    name: str | None
    updated_at: datetime


class Conversation(ConversationSummary):
    messages: list[Message]
