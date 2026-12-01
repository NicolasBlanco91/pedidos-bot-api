from datetime import datetime

from pydantic import BaseModel, Field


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
