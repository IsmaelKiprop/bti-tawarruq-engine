"""Printable records of the evidence supplied for a Rasul facility."""
from fastapi import HTTPException
from sqlalchemy.orm import Session

from tawarruq.models.bti_rasul import BuruujRasulFacility
from tawarruq.models.customer import Customer
from tawarruq.models.institution import Institution
from tawarruq.services.bti_rasul_service import evidence_for, fee_amount
from tawarruq.services.document_brand import kv_sections, render_branded_document

DOCUMENT_STEPS = {
    "purchase_order": "supplier_purchase",
    "commodity_invoice": "supplier_purchase",
    "delivery_order": "customer_possession",
    "trading_ecert": "murabahah_sale",
    "contract_cmp": "contract_cmp",
    "buruuj_rasul_appointment": "buruuj_rasul_appointment",
    "resale_rasul_appointment": "resale_rasul_appointment",
    "muqassah": "muqassah",
    "casa_credit": "casa_credit",
    "physical_delivery": "physical_delivery",
}


def render_rasul_record(db: Session, facility: BuruujRasulFacility, kind: str) -> str:
    evidence = evidence_for(facility)
    if kind == "facility_pack":
        ref = facility.id
    else:
        step = DOCUMENT_STEPS.get(kind)
        if not step:
            raise HTTPException(404, "Unknown document.")
        item = evidence.get(step)
        if not item:
            raise HTTPException(409, "This document has not been recorded.")
        ref = item.get("documents", {}).get(kind) or item["reference"]
    institution = db.get(Institution, facility.institution_id)
    customer = db.get(Customer, facility.customer_id)
    sections = kv_sections([
        ("Facility", [
            ("Facility", facility.id), ("Product", facility.product), ("Status", facility.status),
            ("Institution", institution.name if institution else facility.institution_id),
            ("Customer", customer.full_name if customer else facility.customer_id),
            ("Commodity", facility.commodity), ("Supplier", facility.supplier),
            ("Purchaser", facility.purchaser), ("AS SIDQ reference", facility.as_sidq_ref),
            ("Principal", f"{facility.currency} {facility.amount}"),
            ("Profit", f"{facility.currency} {facility.profit_amount}"),
            ("Deferred price", f"{facility.currency} {facility.amount + facility.profit_amount}"),
            ("Maturity", facility.maturity_date), ("CASA", facility.casa_account),
            ("Sedania fee", fee_amount(facility.amount, facility.sedania_fee_bps)),
            ("Buruuj fee", fee_amount(facility.amount, facility.buruuj_fee_bps)),
        ]),
        ("Recorded evidence", [
            (name.replace("_", " "), f"{entry['reference']} · {entry['recorded_at']}")
            for name, entry in evidence.items()
        ]),
        ("Trade document references", [
            (name.replace("_", " "), value)
            for entry in evidence.values() for name, value in entry.get("documents", {}).items()
        ]),
    ])
    return render_branded_document(
        title=kind.replace("_", " ").title(), subtitle="Buruuj Rasul facility record",
        doc_ref=ref, eyebrow="Buruuj · Rasul records", sections_html=sections,
        note="This record summarizes the evidence references supplied by the institution. Partner certificates and signed contracts remain the authoritative documents.",
    )
