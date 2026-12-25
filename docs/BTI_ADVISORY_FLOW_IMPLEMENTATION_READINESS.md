# BTI Advisory Tawarruq implementation readiness

The Buruuj Rasul desk is now available. See [Buruuj Rasul financing and deposits](BURUUJ_RASUL.md) for the implemented routes, operator steps and partner integration boundaries.

Review date: 12 December 2026  
Reference: BTI Advisory deck dated 4 December 2026 and the follow-up meeting email.

Party mapping confirmed by Buruuj: **BTI Advisory is Buruuj Fintech**, and the Tawarruq engine is the Buruuj system. **SASC** refers to Sedania As Salam Capital and is a separate counterparty.

## Scope and decision status

- Financing and Tawarruq deposit are the requested implementation tracks.
- Tego Wolasa confirmed by email that the Shariah board is okay with the Rasul model and that work can proceed. Begin implementation of the Rasul financing and deposit flows. Record the email with the project decisions. The message does not specify individual operating details or authorize live financial transactions.
- Salam financing and Salam deposit are reference-only. The deck says they are indicative and not operational on As-Sidq; the meeting email says there is no current use case. Do not include Salam in this enhancement.
- The Shariah Committee list has been received. Pricing feedback is pending internal discussion.

## What the deck specifies

### Financing (deck pages 2-4)

1. Customer applies to the IFI, signs the Financing contract and enters the Commodity Murabahah Program (CMP). The IFI appoints BTI Advisory as Rasul under a Rasul Agreement, including commodity type and a predetermined ready buyer.
2. After approval, BTI Advisory, acting as Rasul on behalf of the customer through the IFI, purchases the financing amount of commodity on credit from a commodity supplier through AS SIDQ.
3. Commodity is delivered to the customer through the IFI and the customer obtains constructive possession (qabd hukmi).
4. BTI Advisory sells the commodity to the customer on deferred payment for cost plus an agreed profit, acting for the IFI through AS SIDQ.
5. The customer may appoint SASC as Rasul to sell spot to the predetermined commodity purchaser. The purchaser pays the supplier to set off (muqassah).
6. The IFI credits the financing proceeds to the customer's CASA.

The deck also describes an optional physical-delivery choice, which needs to be elected before entering the CMP and delivered after full payment/settlement.

### Tawarruq deposit (deck pages 5-7)

1. Customer places the deposit with the IFI and enters the CMP, appointing BTI Advisory as Rasul to facilitate purchase from a commodity supplier.
2. BTI Advisory buys commodity on credit for the customer through AS SIDQ.
3. Customer takes constructive possession, then sells the commodity to the IFI on deferred terms at the IFI-agreed Murabahah rate.
4. IFI takes constructive possession.
5. IFI may appoint BTI Advisory as Rasul to sell to a predetermined commodity purchaser; purchaser pays the supplier to set off (muqassah).
6. IFI credits the deposit profit to the customer's CASA.

Physical delivery is an optional branch in the deck and requires advance election and post-settlement delivery arrangements.

## Fit with the current engine

| Capability | Current state | Finding |
| --- | --- | --- |
| AS SIDQ connectivity and asynchronous status/callback | Implemented | Reuse the client, callback handling, certificate vault and reconciliation behavior where the partner contract is the same. |
| Bank financing execution | Implemented at `/api/v1/sedania/financing` | It records financing, submits AS SIDQ, handles CASA, documents, audit and optional physical delivery. It is a close technical base, not yet a verified implementation of this deck's party/agency sequence. |
| Existing `aaoifi_rasul` financing option | Implemented | Current docs/code define SASC acting as Rasul and skip muqassah. The deck assigns Buruuj (BTI Advisory) as Rasul for the supplier purchase and deferred customer sale, while SASC may separately act as the customer's Rasul for liquidation. The deck also describes supplier set-off. Do not assume these semantics are equivalent. |
| Tawarruq deposit | No dedicated deposit execution path found | Needs a distinct product flow, since the customer sells to the IFI and the IFI subsequently liquidates the commodity. Do not model it as financing with reversed signs. |
| Salam | No scope for this enhancement | Keep the indicative flows out of build scope. |
| Pricing | Existing commercial settings and Murabahah profit-rate settings exist | The email's 0.50% client charge (0.35% Sedania + 0.15% Buruuj) is not the Murabahah profit. Keep these ledgers and disclosures separate; pricing feedback is still pending. |

## Safe implementation sequence

1. **Now, behind a non-executable draft status:** add a field-by-field process mapping, API contract draft, and partner checklist. Confirm AS SIDQ's required product/trade codes, sequence of trade submissions, certificate evidence, callback statuses, CASA posting ownership, idempotency, and cancellation/reversal behavior.
2. **Implementation can begin:** add a distinct `financing` vs `deposit` product discriminator and explicit party/agency/ownership checkpoints. Reuse the AS SIDQ adapter where its request/response semantics match. Keep each trade and ownership event auditable and make retries idempotent.
3. **Implement the deposit path separately:** model deposit receipt, supplier purchase for customer, customer-to-IFI deferred sale, IFI possession, optional IFI-appointed resale, muqassah/settlement and profit credit. Gate each transition on confirmed evidence; support the agreed optional physical-delivery branch.
4. **Pilot using partner sandbox/manual reconciliation:** run end-to-end against approved examples and reconcile every AS SIDQ trade, certificate, set-off and CASA entry before enabling an FI or customer-facing flow.
5. **Prepare production activation:** retain the committee confirmation, establish agreed contracts and pricing, complete partner UAT, and document operational ownership and support/reconciliation procedures.

## Decisions to close before activating a flow

1. Shariah Committee: Rasul model confirmation received from Tego. Retain the approved deck and email together. Clarify any unresolved details of appointments, possession evidence, set-off and delivery branches during implementation.
2. Business/Operations: use Buruuj Fintech as the canonical system party for BTI Advisory. Confirm which Buruuj service/operator performs and attests each Rasul action, and which steps are performed by SASC as a separate party. Confirm whether muqassah applies on the AAOIFI branch; the deck describes set-off while current `aaoifi_rasul` skips it.
3. Sedania/AS SIDQ: confirm separate trade calls/identifiers for each leg, available product codes, callback statuses, e-cert fields, duplicate/retry recovery and cancellation handling. Confirm whether AS SIDQ supports each deck trade sequence as drawn.
4. FI/Treasury: confirm who posts the financing/deposit CASA entries and when; identify the authoritative posting reference and reconciliation feed.
5. Commercial: confirm the 0.50% client fee and 0.35%/0.15% split, charging basis/timing/refund treatment, and whether it applies to both financing and deposit. Keep it distinct from customer Murabahah profit.
6. Product: confirm currencies, amount/tenor limits, customer eligibility, physical-delivery election timing, settlement event source and required contract/document templates.

## Current implementation boundary

Implementation can proceed using the confirmed Rasul model and the deck. The existing `flow_variant=aaoifi_rasul` still differs from the deck in party roles and set-off behavior. Adapt the financing path and implement the deposit path with separate acceptance criteria. Confirm the remaining operational details before activating live financial processing.
