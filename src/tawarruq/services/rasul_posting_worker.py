"""Deliver due Rasul instructions to the institution's subscribed endpoint."""
import asyncio
import json
import logging
from datetime import UTC, datetime

from sqlalchemy import or_

from tawarruq.database import SessionLocal
from tawarruq.models.bti_rasul import BuruujRasulFacility, RasulPosting
from tawarruq.models.integration import WebhookSubscription
from tawarruq.services.bti_rasul_service import posting_read
from tawarruq.services.webhook_service import deliver_signed_webhook

logger = logging.getLogger(__name__)
EVENT = "rasul.posting.ready"


def deliver_due_postings() -> None:
    with SessionLocal() as db:
        ids = [
            row[0] for row in db.query(RasulPosting.id).join(
                BuruujRasulFacility, RasulPosting.facility_id == BuruujRasulFacility.id
            ).filter(
                RasulPosting.status == "pending", RasulPosting.notified_at.is_(None),
                or_(RasulPosting.kind != "casa_credit", BuruujRasulFacility.product != "deposit",
                    BuruujRasulFacility.maturity_date <= datetime.now(UTC).date()),
            ).order_by(RasulPosting.created_at).all()
        ]
    for posting_id in ids:
        with SessionLocal() as db:
            posting = db.query(RasulPosting).filter_by(id=posting_id).with_for_update(skip_locked=True).first()
            if not posting or posting.status != "pending" or posting.notified_at:
                continue
            facility = db.get(BuruujRasulFacility, posting.facility_id)
            if not facility:
                continue
            subscriptions = db.query(WebhookSubscription).filter_by(
                institution_id=posting.institution_id, active=True
            ).all()
            destinations = [s for s in subscriptions if EVENT in {v.strip() for v in s.events.split(",")}]
            if len(destinations) != 1:
                continue
            sub = destinations[0]
            payload = json.dumps({"event": EVENT, "data": posting_read(posting, facility)}, default=str).encode()
            if deliver_signed_webhook(url=sub.url, secret=sub.secret, payload=payload, event_name=EVENT):
                posting.notified_at = datetime.now(UTC)
                db.commit()


async def run_posting_worker() -> None:
    while True:
        try:
            await asyncio.to_thread(deliver_due_postings)
        except Exception:
            logger.exception("Rasul posting delivery failed")
        await asyncio.sleep(30)
