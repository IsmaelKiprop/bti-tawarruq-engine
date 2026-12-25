import { FormEvent, useEffect, useRef, useState } from "react";
import { downloadFile, request } from "../api/client";
import { CustomerPicker, type CustomerPickerHandle } from "../components/CustomerPicker";
import { Alert, PageShell } from "../components/PageShell";

type Facility = {
  id: string;
  product: string;
  amount: string;
  currency: string;
  status: string;
  steps: string[];
  evidence: Record<string, { reference: string; party: string | null }>;
  next_step: string | null;
  as_sidq_ref: string | null;
  as_sidq_result: { status_desc?: string; status_code?: number } | null;
};
type Posting = {
  id: string;
  kind: string;
  amount: string;
  currency: string;
  status: string;
  due_date: string | null;
  beneficiary: string | null;
};

const label = (step: string) => step.replace(/_/g, " ");
const stepDocuments: Record<string, string[]> = {
  supplier_purchase: ["purchase_order", "commodity_invoice"],
  customer_possession: ["delivery_order"],
  murabahah_sale: ["trading_ecert"],
};
const documentsFor = (step: string): string[] => stepDocuments[step] || [];

export function BuruujRasulPage() {
  const picker = useRef<CustomerPickerHandle>(null);
  const requestId = useRef(crypto.randomUUID());
  const [product, setProduct] = useState<"financing" | "deposit">("financing");
  const [delivery, setDelivery] = useState<"constructive" | "physical">("constructive");
  const [amount, setAmount] = useState("");
  const [rate, setRate] = useState("");
  const [tenor, setTenor] = useState(12);
  const [currency, setCurrency] = useState("KES");
  const [account, setAccount] = useState("");
  const [commodity, setCommodity] = useState("");
  const [supplier, setSupplier] = useState("");
  const [purchaser, setPurchaser] = useState("");
  const [productCode, setProductCode] = useState("");
  const [maturity, setMaturity] = useState("");
  const [sedaniaBps, setSedaniaBps] = useState(0);
  const [buruujBps, setBuruujBps] = useState(0);
  const [postings, setPostings] = useState<Posting[]>([]);
  const [postingRefs, setPostingRefs] = useState<Record<string, string>>({});
  const [runs, setRuns] = useState<Facility[]>([]);
  const [selected, setSelected] = useState<Facility | null>(null);
  const [reference, setReference] = useState("");
  const [documents, setDocuments] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    request<Facility[]>("/bti/rasul").then(setRuns).catch((e: Error) => setError(e.message));
  }, []);

  useEffect(() => {
    let active = true;
    if (!selected) { setPostings([]); return; }
    request<Posting[]>(`/bti/rasul/postings?facility_id=${selected.id}`)
      .then((rows) => { if (active) setPostings(rows); })
      .catch((e: Error) => { if (active) setError(e.message); });
    return () => { active = false; };
  }, [selected]);

  function update(run: Facility) {
    setSelected(run);
    setRuns((old) => [run, ...old.filter((item) => item.id !== run.id)]);
  }

  async function create(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const customer = await picker.current?.ensureCustomer();
      if (!customer) throw new Error("Select a customer.");
      const run = await request<Facility>("/bti/rasul", {
        method: "POST",
        body: JSON.stringify({
          institution_id: customer.institution_id, customer_id: customer.id,
          request_id: requestId.current, product, amount, profit_rate: rate, tenor,
          currency, casa_account: account, commodity, supplier, purchaser,
          product_code: productCode, delivery_mode: delivery,
          maturity_date: product === "deposit" ? maturity : null,
          sedania_fee_bps: sedaniaBps, buruuj_fee_bps: buruujBps,
        }),
      });
      update(run);
      requestId.current = crypto.randomUUID();
      setReference("");
      setDocuments({});
    } catch (e) { setError(e instanceof Error ? e.message : "Could not create facility."); }
    finally { setBusy(false); }
  }

  async function record(event: FormEvent) {
    event.preventDefault();
    if (!selected?.next_step) return;
    setBusy(true);
    setError("");
    try {
      const run = await request<Facility>(`/bti/rasul/${selected.id}/steps/${selected.next_step}`, {
        method: "POST", body: JSON.stringify({ reference, documents }),
      });
      update(run);
      setReference("");
      setDocuments({});
    } catch (e) { setError(e instanceof Error ? e.message : "Could not record evidence."); }
    finally { setBusy(false); }
  }

  async function trade(refresh: boolean) {
    if (!selected) return;
    setBusy(true);
    setError("");
    try {
      const run = await request<Facility>(`/bti/rasul/${selected.id}/trade${refresh ? "/status" : ""}`, {
        method: "POST",
      });
      update(run);
    } catch (e) { setError(e instanceof Error ? e.message : "As-Sidq request failed."); }
    finally { setBusy(false); }
  }

  async function confirmPosting(posting: Posting) {
    const postingReference = postingRefs[posting.id] || "";
    if (!selected || !postingReference.trim()) return;
    setBusy(true);
    setError("");
    try {
      await request(`/bti/rasul/postings/${posting.id}/confirm`, {
        method: "POST",
        body: JSON.stringify({ reference: postingReference, amount: posting.amount, currency: posting.currency }),
      });
      update(await request<Facility>(`/bti/rasul/${selected.id}`));
      setReference("");
      setPostingRefs({});
      setDocuments({});
    } catch (e) { setError(e instanceof Error ? e.message : "Could not confirm posting."); }
    finally { setBusy(false); }
  }

  async function download(kind: string) {
    if (!selected) return;
    setError("");
    try {
      const certificate = kind === "certificate";
      await downloadFile(
        `/bti/rasul/${selected.id}/${certificate ? "certificate" : `documents/${kind}`}`,
        `${selected.id}-${kind}.${certificate ? "pdf" : "html"}`,
      );
    } catch (e) { setError(e instanceof Error ? e.message : "Download failed."); }
  }

  return <PageShell wide>
    {error && <Alert tone="error">{error}</Alert>}
    <div className="page-grid">
      <section className="panel">
        <h2>New Buruuj Rasul facility</h2>
        <form className="stack gap-md" onSubmit={create}>
          <CustomerPicker ref={picker} />
          <label>Product<select value={product} onChange={(e) => setProduct(e.target.value as typeof product)}>
            <option value="financing">Financing</option><option value="deposit">Deposit</option>
          </select></label>
          <label>Amount<input required type="number" min="0.01" step="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} /></label>
          <label>Profit rate (fraction, e.g. 0.05)<input required type="number" min="0" max="1" step="0.00000001" value={rate} onChange={(e) => setRate(e.target.value)} /></label>
          <label>Tenor in months<input required type="number" min="1" max="120" value={tenor} onChange={(e) => setTenor(Number(e.target.value))} /></label>
          {product === "deposit" && <label>Deposit maturity date
            <input required type="date" value={maturity} onChange={(e) => setMaturity(e.target.value)} />
          </label>}
          <label>Currency<input required minLength={3} maxLength={8} value={currency} onChange={(e) => setCurrency(e.target.value.toUpperCase())} /></label>
          <label>CASA account<input required maxLength={64} value={account} onChange={(e) => setAccount(e.target.value)} /></label>
          <label>Commodity<input required value={commodity} onChange={(e) => setCommodity(e.target.value)} /></label>
          <label>Supplier<input required value={supplier} onChange={(e) => setSupplier(e.target.value)} /></label>
          <label>Predetermined purchaser<input required value={purchaser} onChange={(e) => setPurchaser(e.target.value)} /></label>
          <label>AS SIDQ product code<input required maxLength={30} value={productCode} onChange={(e) => setProductCode(e.target.value)} /></label>
          <label>Sedania agreed fee (basis points)<input type="number" min="0" max="10000" value={sedaniaBps} onChange={(e) => setSedaniaBps(Number(e.target.value))} /></label>
          <label>Buruuj agreed fee (basis points)<input type="number" min="0" max="10000" value={buruujBps} onChange={(e) => setBuruujBps(Number(e.target.value))} /></label>
          <label>Delivery<select value={delivery} onChange={(e) => setDelivery(e.target.value as typeof delivery)}>
            <option value="constructive">Constructive possession</option><option value="physical">Physical delivery</option>
          </select></label>
          <button className="btn btn-primary" disabled={busy}>Create facility</button>
        </form>
      </section>
      <section className="panel">
        <h2>Facility evidence</h2>
        <label>Facility<select value={selected?.id || ""} onChange={(e) => {
          setSelected(runs.find((r) => r.id === e.target.value) || null); setReference(""); setDocuments({});
        }}>
          <option value="">Select a facility</option>
          {runs.map((r) => <option key={r.id} value={r.id}>{r.product} {r.currency} {r.amount} · {r.id.slice(0, 8)}</option>)}
        </select></label>
        {selected && <>
          <p>{selected.status}</p>
          <p>AS SIDQ reference {selected.as_sidq_ref || "Not submitted"}</p>
          {selected.as_sidq_result && <p>Partner status {selected.as_sidq_result.status_desc || selected.as_sidq_result.status_code}</p>}
          <button type="button" className="btn" disabled={busy || !selected.evidence.buruuj_rasul_appointment}
            onClick={() => void trade(false)}>{selected.as_sidq_ref ? "Recover trade" : "Submit AS SIDQ trade"}</button>
          {selected.as_sidq_ref && <button type="button" className="btn" disabled={busy}
            onClick={() => void trade(true)}>Refresh partner status</button>}
          <ol>{selected.steps.map((step) => <li key={step}>
            {label(step)} {selected.evidence[step] ? `✓ ${selected.evidence[step].reference}` : "Pending"}
          </li>)}</ol>
          {postings.map((p) => <div className="panel" key={p.id}>
            <p>{label(p.kind)} · {p.currency} {p.amount} {p.beneficiary || ""}</p>
            {p.due_date && <p>Due {p.due_date}</p>}
            <label>Institution posting reference
              <input value={postingRefs[p.id] || ""} onChange={(e) =>
                setPostingRefs((old) => ({ ...old, [p.id]: e.target.value }))} maxLength={256} />
            </label>
            <button type="button" className="btn btn-primary" disabled={busy || !postingRefs[p.id]?.trim()}
              onClick={() => void confirmPosting(p)}>Confirm posted</button>
          </div>)}
          <div className="stack gap-md">
            <button type="button" className="btn" onClick={() => void download("facility_pack")}>Download facility pack</button>
            {selected.as_sidq_result?.status_desc === "COMPLETE" || selected.as_sidq_result?.status_desc === "KEEP"
              ? <button type="button" className="btn" onClick={() => void download("certificate")}>Download partner certificate</button> : null}
            {["purchase_order", "commodity_invoice", "delivery_order", "trading_ecert", "contract_cmp",
              "buruuj_rasul_appointment", "resale_rasul_appointment", "muqassah", "casa_credit", "physical_delivery"]
              .map((kind) => <button type="button" className="btn" key={kind}
                onClick={() => void download(kind)}>{label(kind)} record</button>)}
          </div>
          {selected.next_step && !["muqassah", "casa_credit"].includes(selected.next_step) && <form className="stack gap-md" onSubmit={record}>
            <label>Evidence reference for {label(selected.next_step)}
              <input required maxLength={256} value={reference} onChange={(e) => setReference(e.target.value)} />
            </label>
            {documentsFor(selected.next_step).map((doc) => <label key={doc}>{label(doc)} reference
              <input required maxLength={256} value={documents[doc] || ""}
                onChange={(e) => setDocuments((old) => ({ ...old, [doc]: e.target.value }))} />
            </label>)}
            <button className="btn btn-primary" disabled={busy}>Record confirmed step</button>
          </form>}
        </>}
      </section>
    </div>
  </PageShell>;
}
