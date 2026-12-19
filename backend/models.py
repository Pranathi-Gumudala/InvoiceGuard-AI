"""The extraction contract. Null means unknown, never a guessed value."""
from pydantic import BaseModel, Field, ConfigDict

class LineItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: str | None = None
    quantity: str | None = None
    unit_price: str | None = None
    amount: str | None = None

class Invoice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    vendor: str | None = None
    invoice_number: str | None = None
    invoice_date: str | None = None
    due_date: str | None = None
    currency: str | None = None
    subtotal: str | None = None
    tax: str | None = None
    total: str | None = None
    line_items: list[LineItem] = Field(default_factory=list, max_length=200)

class Review(BaseModel):
    invoice: Invoice
    confirmed: bool = False
    note: str = Field(default="", max_length=2000)
    revision: int
