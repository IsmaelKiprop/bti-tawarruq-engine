"""Evidence based execution of the BTI Advisory Rasul process."""
import json
from datetime import UTC, datetime
from decimal import Decimal, ROUND_HALF_UP

from fastapi import HTTPException
from sqlalchemy.orm import Session

from tawarruq.models.bti_rasul import BuruujRasulFacility, RasulPosting
from tawarruq.services.shariah_audit_service import log_shariah_step
from tawarruq.integrations.sedania.client import (
    STATUS_COMPLETE, STATUS_KEEP, STATUS_NOT_FOUND, SedaniaTradeSubmit,
    get_sedania_client, parse_asidq_response,
)
from tawarruq.models.customer import Customer


def money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def fee_amount(principal: Decimal, bps: int) -> Decimal:
    return money(principal * Decimal(bps or 0) / Decimal(10000))


def steps_for(facility: BuruujRasulFacility) -> list[str]:
    steps = ["contract_cmp", "buruuj_rasul_appointment"]
    if facility.product == "deposit":
        steps.insert(0, "deposit_received")
    steps += ["supplier_purchase", "customer_possession", "murabahah_sale"]
    if facility.product == "deposit":
        steps += ["ifi_possession"]
    if facility.delivery_mode == "physical":
        return steps + ["full_settlement", "physical_delivery"]
    return steps + ["resale_rasul_appointment", "spot_resale", "muqassah", "casa_credit"]


def evidence_for(facility: BuruujRasulFacility) -> dict:
    return json.loads(facility.evidence_json or "{}")


def save_asidq_result(db: Session, facility: BuruujRasulFacility, result) -> None:
    if result.ref_no and result.ref_no != facility.as_sidq_ref:
        raise HTTPException(409, "As-Sidq reference does not match.")
    previous = parse_asidq_response(json.loads(facility.as_sidq_result or "{}"))
    if previous.callback and previous.complete and not result.callback:
        return
    facility.as_sidq_result = json.dumps(result.raw, default=str)
    db.flush()


def submit_asidq(db: Session, facility: BuruujRasulFacility, customer: Customer) -> None:
    evidence = evidence_for(facility)
    if "buruuj_rasul_appointment" not in evidence:
        raise HTTPException(409, "Record the contract and Rasul appointment first.")
    client = get_sedania_client()
    if facility.as_sidq_ref:
        previous = client.get_status(facility.as_sidq_ref)
        if previous.status_code != STATUS_NOT_FOUND:
            save_asidq_result(db, facility, previous)
            return
    facility.as_sidq_ref = facility.as_sidq_ref or "BR" + facility.id.replace("-", "")
    # Persist the reference before contacting the partner so a timeout can be reconciled.
    db.commit()
    result = client.submit_trade(SedaniaTradeSubmit(
        ref_no=facility.as_sidq_ref,
        cust_name=customer.full_name[:100],
        cust_id=(customer.national_id or customer.id)[:100],
        trading_amount=facility.amount,
        product_code=facility.product_code,
        currency=facility.currency,
        profit_amount=facility.profit_amount,
        keep_commodity="Y" if facility.delivery_mode == "physical" else "N",
    ))
    save_asidq_result(db, facility, result)


def receive_rasul_callback(db: Session, payload: dict) -> BuruujRasulFacility | None:
    result = parse_asidq_response(payload)
    if not result.ref_no:
        return None
    facility = db.query(BuruujRasulFacility).filter_by(as_sidq_ref=result.ref_no).first()
    if facility:
        save_asidq_result(db, facility, result)
    return facility


def record_step(db: Session, facility: BuruujRasulFacility, step: str, reference: str,
                documents: dict[str, str], *, posting_confirmed: bool = False) -> None:
    reference = reference.strip()
    if not reference:
        raise HTTPException(422, "An evidence reference is required.")
    evidence = evidence_for(facility)
    if step in evidence:
        if evidence[step]["reference"] != reference or evidence[step].get("documents", {}) != documents:
            raise HTTPException(409, "This step already has a different reference.")
        return
    pending = [s for s in steps_for(facility) if s not in evidence]
    if not pending or step != pending[0]:
        raise HTTPException(409, "Complete the next required step first.")
    if step in {"muqassah", "casa_credit"} and not posting_confirmed:
        raise HTTPException(409, "Confirm the institution posting instruction for this step.")
    if step == "supplier_purchase":
        result = parse_asidq_response(json.loads(facility.as_sidq_result or "{}"))
        expected = STATUS_KEEP if facility.delivery_mode == "physical" else STATUS_COMPLETE
        if result.status_code != expected or not result.callback:
            raise HTTPException(409, "Refresh AS SIDQ status and obtain the completed trade evidence first.")
        supplier = result.callback.get("supplying_party")
        if supplier and str(supplier).strip().casefold() != facility.supplier.strip().casefold():
            raise HTTPException(409, "The partner supplier differs from the facility supplier.")
    if step == "spot_resale":
        result = parse_asidq_response(json.loads(facility.as_sidq_result or "{}"))
        purchaser = (result.callback or {}).get("buying_party")
        if purchaser and str(purchaser).strip().casefold() != facility.purchaser.strip().casefold():
            raise HTTPException(409, "The partner purchaser differs from the predetermined purchaser.")
    required_docs = {
        "supplier_purchase": {"purchase_order", "commodity_invoice"},
        "customer_possession": {"delivery_order"},
        "murabahah_sale": {"trading_ecert"},
    }.get(step, set())
    if set(documents) != required_docs or any(not value.strip() or len(value) > 256 for value in documents.values()):
        raise HTTPException(422, "Provide the document references required for this step: " + ", ".join(sorted(required_docs)))
    parties = {
        "buruuj_rasul_appointment": "BURUUJ_FINTECH",
        "supplier_purchase": "BURUUJ_FINTECH",
        "murabahah_sale": "BURUUJ_FINTECH",
        "resale_rasul_appointment": (
            "SEDANIA_AS_SALAM_CAPITAL" if facility.product == "financing" else "BURUUJ_FINTECH"
        ),
    }
    evidence[step] = {
        "reference": reference,
        "recorded_at": datetime.now(UTC).isoformat(),
        "party": parties.get(step),
        "documents": documents,
    }
    facility.evidence_json = json.dumps(evidence)
    log_shariah_step(
        db,
        step_id="BTI_RASUL_" + step.upper(),
        entity_type="buruuj_rasul_facility",
        entity_id=facility.id,
        actor_from=parties.get(step) or "institution_operations",
        actor_to=facility.product,
        institution_id=facility.institution_id,
        payload={"reference": reference, "product": facility.product, "step": step, "documents": documents},
    )
    if len(evidence) == len(steps_for(facility)):
        facility.status = "completed"
        facility.completed_at = datetime.now(UTC)
        for kind, bps in (("sedania_fee", facility.sedania_fee_bps), ("buruuj_fee", facility.buruuj_fee_bps)):
            amount = fee_amount(facility.amount, bps)
            if amount:
                db.add(RasulPosting(
                    facility_id=facility.id, institution_id=facility.institution_id,
                    kind=kind, amount=amount, currency=facility.currency, status="pending",
                ))
    if step in {"spot_resale", "muqassah"}:
        kind = "muqassah" if step == "spot_resale" else "casa_credit"
        amount = facility.amount if kind == "muqassah" or facility.product == "financing" else facility.profit_amount
        if kind == "casa_credit" and facility.product == "deposit" and not facility.maturity_date:
            raise HTTPException(409, "Deposit maturity date is required before posting.")
        db.add(RasulPosting(
            facility_id=facility.id, institution_id=facility.institution_id,
            kind=kind, amount=amount, currency=facility.currency, status="pending",
        ))
    db.flush()


def posting_read(posting: RasulPosting, facility: BuruujRasulFacility) -> dict:
    return {
        "id": posting.id, "facility_id": facility.id, "institution_id": posting.institution_id,
        "product": facility.product,
        "kind": posting.kind, "amount": str(posting.amount), "currency": posting.currency,
        "status": posting.status, "external_reference": posting.external_reference,
        "notified_at": posting.notified_at,
        "casa_account": facility.casa_account if posting.kind == "casa_credit" else None,
        "supplier": facility.supplier, "purchaser": facility.purchaser,
        "payer": facility.purchaser if posting.kind == "muqassah" else None,
        "payee": facility.supplier if posting.kind == "muqassah" else None,
        "beneficiary": {"sedania_fee": "SEDANIA_AS_SALAM_CAPITAL", "buruuj_fee": "BURUUJ_FINTECH"}.get(posting.kind),
        "due_date": facility.maturity_date if posting.kind == "casa_credit" and facility.product == "deposit" else None,
    }


def confirm_posting(db: Session, posting: RasulPosting, facility: BuruujRasulFacility,
                    reference: str, amount: Decimal, currency: str) -> None:
    reference = reference.strip()
    if not reference or amount != posting.amount or currency != posting.currency:
        raise HTTPException(409, "Posting reference, amount or currency does not match the instruction.")
    if posting.status == "confirmed":
        if posting.external_reference != reference:
            raise HTTPException(409, "Posting already confirmed with another reference.")
        return
    if posting.kind == "casa_credit" and facility.product == "deposit":
        if not facility.maturity_date or datetime.now(UTC).date() < facility.maturity_date:
            raise HTTPException(409, "Deposit profit cannot be confirmed before the recorded maturity date.")
    if posting.kind in {"sedania_fee", "buruuj_fee"}:
        log_shariah_step(
            db, step_id="BTI_RASUL_" + posting.kind.upper(), entity_type="buruuj_rasul_facility",
            entity_id=facility.id, actor_from="institution_operations", actor_to=posting.kind,
            institution_id=facility.institution_id,
            payload={"reference": reference, "amount": str(amount), "currency": currency},
        )
    else:
        record_step(db, facility, posting.kind, reference, {}, posting_confirmed=True)
    posting.status = "confirmed"
    posting.external_reference = reference
    posting.confirmed_at = datetime.now(UTC)
    db.flush()


def read_facility(facility: BuruujRasulFacility) -> dict:
    evidence = evidence_for(facility)
    steps = steps_for(facility)
    return {
        "id": facility.id,
        "institution_id": facility.institution_id,
        "customer_id": facility.customer_id,
        "request_id": facility.request_id,
        "product": facility.product,
        "amount": facility.amount,
        "profit_rate": facility.profit_rate,
        "profit_amount": facility.profit_amount,
        "deferred_price": money(facility.amount + facility.profit_amount),
        "tenor": facility.tenor,
        "currency": facility.currency,
        "casa_account": facility.casa_account,
        "commodity": facility.commodity,
        "supplier": facility.supplier,
        "purchaser": facility.purchaser,
        "product_code": facility.product_code,
        "delivery_mode": facility.delivery_mode,
        "maturity_date": facility.maturity_date,
        "sedania_fee_bps": facility.sedania_fee_bps,
        "buruuj_fee_bps": facility.buruuj_fee_bps,
        "sedania_fee_amount": fee_amount(facility.amount, facility.sedania_fee_bps),
        "buruuj_fee_amount": fee_amount(facility.amount, facility.buruuj_fee_bps),
        "status": facility.status,
        "steps": steps,
        "evidence": evidence,
        "next_step": next((s for s in steps if s not in evidence), None),
        "as_sidq_ref": facility.as_sidq_ref,
        "as_sidq_result": json.loads(facility.as_sidq_result) if facility.as_sidq_result else None,
        "created_at": facility.created_at,
        "completed_at": facility.completed_at,
    }
