# Buruuj Rasul financing and deposits

The Buruuj Rasul desk implements the financing and deposit sequences in the BTI Advisory deck dated 4 December 2026. BTI Advisory is Buruuj Fintech. Sedania As Salam Capital is a separate party. Tego's email confirms that the Shariah board accepts the Rasul model and work can proceed.

## Using the desk

With the Sedania product enabled, open **Buruuj Tawarruq → Rasul financing and deposits** in the portal. Select an onboarded customer and enter the amount, profit rate as a fraction, tenor, currency, CASA account, commodity, supplier, predetermined purchaser and partner product code. Choose physical delivery before recording the contract if applicable.

Record the actual contract and appointment references in order. For deposits, first record the deposit receipt and enter the agreed maturity date. Submit the trade to AS SIDQ when the appointment is recorded, then refresh its status. The callback also stores the partner response. Use the partner's evidence and the institution's records to record each remaining step. The desk only accepts the next step and records each reference in the Shariah ledger.

The financing path records the supplier purchase, customer possession, deferred sale, SASC resale appointment, spot resale, set-off and CASA credit. The deposit path additionally records IFI possession and uses Buruuj as the IFI's resale Rasul. The physical branch records full settlement and delivery instead of resale and CASA credit.

After spot resale, the engine creates a set-off instruction. Once the institution confirms it, the engine creates a CASA instruction. Deposit profit is due on the supplied maturity date and cannot be confirmed early. The institution collects pending instructions through the postings API and returns the actual posting reference, amount and currency. Repeated confirmation with the same reference is accepted.

The engine also delivers due instructions to the institution's webhook subscription for `rasul.posting.ready`. Subscribe one destination per institution to that event. The worker retries failed deliveries every 30 seconds. Delivery acknowledgement records receipt of the instruction, and the institution confirms the actual posting through the confirmation API. Use the instruction ID as the institution's deduplication key. Institutions can also collect pending instructions through the API.

Enter agreed fees in basis points when creating a facility. Zero is the default. The proposed financing split is 35 basis points for Sedania and 15 for Buruuj. The engine calculates each fee on principal and creates separate fee instructions when the facility is completed. Fee instructions remain pending until the institution confirms them. Profit and fees are separate amounts.

## API

All routes use the engine API prefix, normally `/api/v1`.

| Method | Route | Purpose |
| --- | --- | --- |
| POST | `/bti/rasul` | Create a financing or deposit record |
| GET | `/bti/rasul` | List records |
| GET | `/bti/rasul/{id}` | Read steps, evidence and partner response |
| POST | `/bti/rasul/{id}/trade` | Submit or recover the existing AS SIDQ reference |
| POST | `/bti/rasul/{id}/trade/status` | Refresh partner status |
| POST | `/bti/rasul/{id}/steps/{step}` | Record a confirmed reference |
| GET | `/bti/rasul/{id}/certificate` | Retrieve the partner certificate when supplied |
| GET | `/bti/rasul/{id}/documents/{kind}` | Download a printable record, including `facility_pack` |
| GET | `/bti/rasul/postings` | Collect pending set-off, CASA and fee instructions |
| POST | `/bti/rasul/postings/{id}/confirm` | Confirm an institution posting with reference, amount and currency |
| POST | `/sedania/callback` | Receive the AS SIDQ outcome |

The posting confirmation body contains `reference`, `amount` and `currency`. The amount and currency must match the instruction. A set-off instruction identifies the purchaser as payer and the supplier as payee. CASA instructions include the destination account. Fee instructions identify the beneficiary.

Create requests require `institution_id`, `customer_id`, `request_id`, `product`, `amount`, `profit_rate`, `tenor`, `currency`, `casa_account`, `commodity`, `supplier`, `purchaser` and `product_code`. `delivery_mode` defaults to `constructive`. Step requests contain a `reference` identifying the actual evidence. The `documents` object contains purchase order and commodity invoice references at `supplier_purchase`, the delivery order reference at `customer_possession`, and the trading e-Cert reference at `murabahah_sale`. Other steps omit `documents` or send an empty object. Reusing a request ID with the same details returns the existing record.

## Integration boundaries

AS SIDQ exposes a bundled trade API. Its acceptance response is not a completed trade. The desk stores the partner response and certificate link. Operators record ownership and appointment evidence from the responsible parties. The institution's core banking system must collect and execute posting instructions and confirm the resulting entries. The engine does not independently verify an institution's posting reference. Facility completion means the required workflow references have been recorded. Fee instructions can still be pending.

Confirm the product codes and how the bundled response corresponds to each deck step with Sedania before live use. The deposit trade mapping and physical delivery terms require partner confirmation. Printable records summarize supplied evidence and do not replace signed contracts or partner certificates. The existing mock partner keeps trades in memory and loses them on restart.

The proposed 0.50% client charge remains subject to commercial feedback. Enter the agreed rates for each facility before creating fee instructions. Salam is outside this enhancement.

## Database

Apply Alembic revisions `023`, `024` and `025` during the normal deployment process. The engine's database initialization also creates the new tables for local installations. Existing Sedania financing and SACCO flows retain their existing routes.
