from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class RasulCreate(BaseModel):
    institution_id: str
    customer_id: str
    request_id: str = Field(min_length=1, max_length=128)
    product: Literal["financing", "deposit"]
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    profit_rate: Decimal = Field(ge=0, le=1, max_digits=9, decimal_places=8)
    tenor: int = Field(ge=1, le=120)
    currency: str = Field(min_length=3, max_length=8)
    casa_account: str = Field(min_length=1, max_length=64)
    commodity: str = Field(min_length=1, max_length=128)
    supplier: str = Field(min_length=1, max_length=128)
    purchaser: str = Field(min_length=1, max_length=128)
    product_code: str = Field(min_length=1, max_length=30)
    delivery_mode: Literal["constructive", "physical"] = "constructive"
    maturity_date: date | None = None
    sedania_fee_bps: int = Field(0, ge=0, le=10000)
    buruuj_fee_bps: int = Field(0, ge=0, le=10000)

    @model_validator(mode="after")
    def distinct_parties(self):
        if self.supplier.strip().casefold() == self.purchaser.strip().casefold():
            raise ValueError("Supplier and purchaser must be distinct.")
        if self.product == "deposit" and self.maturity_date is None:
            raise ValueError("Deposit maturity date is required.")
        if self.sedania_fee_bps + self.buruuj_fee_bps > 10000:
            raise ValueError("Combined fees cannot exceed the principal.")
        return self


class StepEvidence(BaseModel):
    reference: str = Field(min_length=1, max_length=256)
    documents: dict[str, str] = Field(default_factory=dict)


class PostingConfirmation(BaseModel):
    reference: str = Field(min_length=1, max_length=256)
    amount: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    currency: str = Field(min_length=3, max_length=8)


class RasulRead(BaseModel):
    id: str
    institution_id: str
    customer_id: str
    request_id: str
    product: str
    amount: Decimal
    profit_rate: Decimal
    profit_amount: Decimal
    deferred_price: Decimal
    tenor: int
    currency: str
    casa_account: str
    commodity: str
    supplier: str
    purchaser: str
    product_code: str
    delivery_mode: str
    maturity_date: date | None
    sedania_fee_bps: int
    buruuj_fee_bps: int
    sedania_fee_amount: Decimal
    buruuj_fee_amount: Decimal
    status: str
    steps: list[str]
    evidence: dict[str, dict]
    next_step: str | None
    as_sidq_ref: str | None
    as_sidq_result: dict | None
    created_at: datetime
    completed_at: datetime | None
