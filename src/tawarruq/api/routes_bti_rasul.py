from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from tawarruq.api.deps import require_tenant_access, require_write_ops, tenant_filter_institution_id
from tawarruq.database import get_db
from tawarruq.models.bti_rasul import BuruujRasulFacility, RasulPosting
from tawarruq.models.customer import Customer
from tawarruq.models.institution import Institution
from tawarruq.schemas.bti_rasul import RasulCreate, RasulRead, StepEvidence, PostingConfirmation
from tawarruq.services.bti_rasul_service import (
    confirm_posting, money, posting_read, read_facility, record_step, save_asidq_result, submit_asidq,
)
from tawarruq.integrations.sedania.client import get_sedania_client
from tawarruq.integrations.base import IntegrationError
from tawarruq.services.shariah_audit_service import log_shariah_step

router = APIRouter(prefix="/bti/rasul", tags=["Buruuj Rasul"])


@router.get("/postings")
def list_postings(request: Request, institution_id: str | None = None, facility_id: str | None = None,
                  status: str = "pending", limit: int = Query(100, ge=1, le=200), db: Session = Depends(get_db)):
    scoped = tenant_filter_institution_id(request, institution_id)
    query = db.query(RasulPosting, BuruujRasulFacility).join(
        BuruujRasulFacility, RasulPosting.facility_id == BuruujRasulFacility.id
    )
    if scoped:
        query = query.filter(RasulPosting.institution_id == scoped)
    if facility_id:
        query = query.filter(RasulPosting.facility_id == facility_id)
    if status:
        query = query.filter(RasulPosting.status == status)
    return [posting_read(p, f) for p, f in query.order_by(RasulPosting.created_at).limit(limit)]


@router.post("/postings/{posting_id}/confirm")
def confirm_institution_posting(posting_id: str, payload: PostingConfirmation,
                                request: Request, db: Session = Depends(get_db)):
    require_write_ops(request)
    posting = db.query(RasulPosting).filter_by(id=posting_id).with_for_update().first()
    if not posting:
        raise HTTPException(404, "Posting instruction not found.")
    require_tenant_access(request, posting.institution_id)
    facility = db.query(BuruujRasulFacility).filter_by(id=posting.facility_id).with_for_update().one()
    confirm_posting(db, posting, facility, payload.reference, payload.amount, payload.currency)
    db.commit()
    return posting_read(posting, facility)


@router.post("", response_model=RasulRead, status_code=201)
def create_facility(payload: RasulCreate, request: Request, db: Session = Depends(get_db)):
    require_write_ops(request)
    require_tenant_access(request, payload.institution_id)
    if not db.get(Institution, payload.institution_id):
        raise HTTPException(404, "Institution not found.")
    customer = db.get(Customer, payload.customer_id)
    if not customer or customer.institution_id != payload.institution_id:
        raise HTTPException(404, "Customer not found for this institution.")
    existing = db.query(BuruujRasulFacility).filter_by(
        institution_id=payload.institution_id, request_id=payload.request_id
    ).first()
    if existing:
        fields = payload.model_dump()
        if any(getattr(existing, key) != value for key, value in fields.items()):
            raise HTTPException(409, "Request ID already used with different details.")
        return read_facility(existing)
    facility = BuruujRasulFacility(
        **payload.model_dump(), profit_amount=money(payload.amount * payload.profit_rate)
    )
    db.add(facility)
    db.flush()
    log_shariah_step(
        db, step_id="BTI_RASUL_CREATED", entity_type="buruuj_rasul_facility",
        entity_id=facility.id, actor_from="institution_operations", actor_to=payload.product,
        institution_id=facility.institution_id,
        payload={"request_id": facility.request_id, "amount": str(facility.amount)},
    )
    db.commit()
    db.refresh(facility)
    return read_facility(facility)


@router.get("", response_model=list[RasulRead])
def list_facilities(request: Request, institution_id: str | None = None,
                    limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)):
    scoped = tenant_filter_institution_id(request, institution_id)
    query = db.query(BuruujRasulFacility)
    if scoped:
        query = query.filter_by(institution_id=scoped)
    return [read_facility(f) for f in query.order_by(BuruujRasulFacility.created_at.desc()).limit(limit)]


@router.get("/{facility_id}", response_model=RasulRead)
def get_facility(facility_id: str, request: Request, db: Session = Depends(get_db)):
    facility = db.get(BuruujRasulFacility, facility_id)
    if not facility:
        raise HTTPException(404, "Facility not found.")
    require_tenant_access(request, facility.institution_id)
    return read_facility(facility)


@router.post("/{facility_id}/trade", response_model=RasulRead)
def submit_trade(facility_id: str, request: Request, db: Session = Depends(get_db)):
    require_write_ops(request)
    facility = db.query(BuruujRasulFacility).filter_by(id=facility_id).with_for_update().first()
    if not facility:
        raise HTTPException(404, "Facility not found.")
    require_tenant_access(request, facility.institution_id)
    customer = db.get(Customer, facility.customer_id)
    if not customer:
        raise HTTPException(404, "Customer not found.")
    try:
        submit_asidq(db, facility, customer)
    except IntegrationError as exc:
        raise HTTPException(502, str(exc)) from exc
    db.commit()
    return read_facility(facility)


@router.post("/{facility_id}/trade/status", response_model=RasulRead)
def refresh_trade(facility_id: str, request: Request, db: Session = Depends(get_db)):
    require_write_ops(request)
    facility = db.get(BuruujRasulFacility, facility_id)
    if not facility:
        raise HTTPException(404, "Facility not found.")
    require_tenant_access(request, facility.institution_id)
    if not facility.as_sidq_ref:
        raise HTTPException(409, "No As-Sidq reference exists.")
    try:
        save_asidq_result(db, facility, get_sedania_client().get_status(facility.as_sidq_ref))
    except IntegrationError as exc:
        raise HTTPException(502, str(exc)) from exc
    db.commit()
    return read_facility(facility)


@router.get("/{facility_id}/certificate")
def download_certificate(facility_id: str, request: Request, db: Session = Depends(get_db)):
    import json

    facility = db.get(BuruujRasulFacility, facility_id)
    if not facility:
        raise HTTPException(404, "Facility not found.")
    require_tenant_access(request, facility.institution_id)
    result = json.loads(facility.as_sidq_result or "{}")
    callback = result.get("callback") or {}
    url = callback.get("cert") if isinstance(callback, dict) else None
    if not url:
        raise HTTPException(409, "The partner has not supplied a certificate.")
    try:
        content = get_sedania_client().download_certificate(url)
    except IntegrationError as exc:
        raise HTTPException(502, str(exc)) from exc
    return Response(content, media_type="application/pdf")


@router.get("/{facility_id}/documents/{kind}")
def download_record(facility_id: str, kind: str, request: Request, db: Session = Depends(get_db)):
    from tawarruq.services.rasul_documents import render_rasul_record

    facility = db.get(BuruujRasulFacility, facility_id)
    if not facility:
        raise HTTPException(404, "Facility not found.")
    require_tenant_access(request, facility.institution_id)
    return Response(render_rasul_record(db, facility, kind), media_type="text/html")


@router.post("/{facility_id}/steps/{step}", response_model=RasulRead)
def record_evidence(facility_id: str, step: str, payload: StepEvidence,
                    request: Request, db: Session = Depends(get_db)):
    require_write_ops(request)
    facility = db.query(BuruujRasulFacility).filter_by(id=facility_id).with_for_update().first()
    if not facility:
        raise HTTPException(404, "Facility not found.")
    require_tenant_access(request, facility.institution_id)
    record_step(db, facility, step, payload.reference, payload.documents)
    db.commit()
    return read_facility(facility)
