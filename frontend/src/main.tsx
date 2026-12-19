import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

type Line = {
  description: string | null;
  quantity: string | null;
  unit_price: string | null;
  amount: string | null;
};
type Invoice = {
  vendor: string | null;
  invoice_number: string | null;
  invoice_date: string | null;
  due_date: string | null;
  currency: string | null;
  subtotal: string | null;
  tax: string | null;
  total: string | null;
  line_items: Line[];
};
type Check = {
  level: "block" | "review" | "pass";
  field: string;
  message: string;
};
type Summary = {
  id: number;
  filename: string;
  status: string;
  created: string;
  invoice: Invoice;
};
type Detail = Summary & {
  mime: string;
  pages: number;
  revision: number;
  engine: string;
  checks: Check[];
  evidence: Record<string, string>;
  source_text: string;
  history: {
    at: string;
    action: string;
    note: string;
    before_data: string | null;
    after_data: string | null;
  }[];
};
type Field = Exclude<keyof Invoice, "line_items">;
const labels: Record<Field, string> = {
  vendor: "Supplier / vendor",
  invoice_number: "Invoice number",
  invoice_date: "Invoice date",
  due_date: "Due date",
  currency: "Currency",
  subtotal: "Subtotal",
  tax: "VAT / tax",
  total: "Total payable",
};
const fields: Field[] = [
  "vendor",
  "invoice_number",
  "invoice_date",
  "due_date",
  "currency",
  "subtotal",
  "tax",
  "total",
];
async function api<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  if (!r.ok) {
    const e = await r.json().catch(() => ({}));
    throw new Error(
      typeof e.detail === "string"
        ? e.detail
        : "Request failed. Please try again.",
    );
  }
  return r.json();
}
const date = (s: string) =>
  new Date(s).toLocaleString("en-GB", {
    dateStyle: "medium",
    timeStyle: "short",
  });
const statusLabel = (s: string) =>
  s === "approved"
    ? "Approved"
    : s === "rejected"
      ? "Rejected"
      : "Pending review";
function Icon({ name }: { name: string }) {
  const paths: Record<string, React.ReactNode> = {
    shield: (
      <>
        <path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z" />
        <path d="m9 12 2 2 4-4" />
      </>
    ),
    upload: (
      <>
        <path d="M12 16V3m-5 5 5-5 5 5M4 16v4h16v-4" />
      </>
    ),
    file: (
      <>
        <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8Z" />
        <path d="M14 2v6h6M8 13h8M8 17h8" />
      </>
    ),
    history: (
      <>
        <path d="M3 12a9 9 0 1 1 2.7 6.4M3 4v8h8M12 7v5l3 2" />
      </>
    ),
    check: <path d="m5 12 4 4L19 6" />,
    alert: (
      <>
        <path d="M12 3 2 21h20L12 3Z" />
        <path d="M12 9v4m0 4h.01" />
      </>
    ),
    close: <path d="m6 6 12 12M18 6 6 18" />,
    chevron: <path d="m9 18 6-6-6-6" />,
    download: (
      <>
        <path d="M12 3v13m-5-5 5 5 5-5M4 17v4h16v-4" />
      </>
    ),
  };
  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
    >
      {paths[name] || paths.file}
    </svg>
  );
}
function App() {
  const [rows, setRows] = useState<Summary[]>([]),
    [record, setRecord] = useState<Detail | null>(null),
    [draft, setDraft] = useState<Invoice | null>(null);
  const [screen, setScreen] = useState<"queue" | "review">("queue"),
    [filter, setFilter] = useState("all"),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [note, setNote] = useState(""),
    [confirmed, setConfirmed] = useState(false),
    [configured, setConfigured] = useState(false),
    [drag, setDrag] = useState(false),
    [source, setSource] = useState(false),
    [page, setPage] = useState(1);
  const file = useRef<HTMLInputElement>(null);
  const refresh = async () => setRows(await api<Summary[]>("/api/invoices"));
  useEffect(() => {
    refresh().catch((e) => setError(e.message));
    api<{ gemini_configured: boolean }>("/api/health")
      .then((r) => setConfigured(r.gemini_configured))
      .catch(() => {});
  }, []);
  function load(r: Detail) {
    setRecord(r);
    setDraft(structuredClone(r.invoice));
    setNote("");
    setConfirmed(false);
    setSource(false);
    setPage(1);
    setScreen("review");
  }
  async function pick(f?: File) {
    if (!f || busy) return;
    setError("");
    if (f.size > 10 * 1024 * 1024) {
      setError("File exceeds 10 MB.");
      return;
    }
    setBusy(true);
    try {
      const body = new FormData();
      body.append("file", f);
      load(await api<Detail>("/api/invoices", { method: "POST", body }));
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      if (file.current) file.current.value = "";
    }
  }
  async function open(id: number) {
    setError("");
    setBusy(true);
    try {
      load(await api<Detail>("/api/invoices/" + id));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function act(action: string) {
    if (!record || !draft) return;
    setError("");
    setBusy(true);
    try {
      load(
        await api<Detail>(`/api/invoices/${record.id}/${action}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            invoice: draft,
            revision: record.revision,
            confirmed,
            note,
          }),
        }),
      );
      await refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const dirty =
    !!record && JSON.stringify(record.invoice) !== JSON.stringify(draft);
  const pending = record?.status === "pending";
  const blocks = record?.checks.filter((c) => c.level === "block") || [],
    warnings = record?.checks.filter((c) => c.level === "review") || [];
  const counts = {
    pending: rows.filter((r) => r.status === "pending").length,
    approved: rows.filter((r) => r.status === "approved").length,
    rejected: rows.filter((r) => r.status === "rejected").length,
  };
  const change = (k: Field, v: string) => {
    if (draft) {
      setDraft({ ...draft, [k]: v || null });
      setConfirmed(false);
    }
  };
  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">
            <Icon name="shield" />
          </div>
          <div>
            InvoiceGuard<span>AI / ACCOUNTS</span>
          </div>
        </div>
        <div className="nav-label">Workspace</div>
        <button
          className={"nav " + (screen === "queue" ? "active" : "")}
          onClick={() => {
            setScreen("queue");
            setError("");
          }}
        >
          <Icon name="file" />
          Invoice queue <b>{counts.pending}</b>
        </button>
        <button
          className="nav"
          onClick={() => file.current?.click()}
          disabled={busy}
        >
          <Icon name="upload" />
          New invoice
        </button>
        <div className="sidebar-bottom">
          <div className="dot" />{" "}
          {configured ? "Gemini configured" : "Local OCR mode"}
          <small>
            Single-clerk demonstration
            <br />
            No payment integration
          </small>
        </div>
      </aside>
      <main>
        <header>
          <div>
            <p className="crumb">
              Accounts workspace {screen === "review" && " / Invoice review"}
            </p>
            <h1>{screen === "queue" ? "Invoice queue" : "Review invoice"}</h1>
          </div>
          <button
            className="primary"
            onClick={() => file.current?.click()}
            disabled={busy}
          >
            <Icon name="upload" />
            {busy ? "Processing…" : "Upload invoice"}
          </button>
        </header>
        <input
          ref={file}
          type="file"
          accept=".pdf,.png,.jpg,.jpeg"
          hidden
          onChange={(e) => pick(e.target.files?.[0])}
        />
        {error && (
          <div className="error" role="alert">
            <Icon name="alert" />
            {error}
            <button aria-label="Dismiss error" onClick={() => setError("")}>
              <Icon name="close" />
            </button>
          </div>
        )}
        {busy && (
          <div className="loading" role="status">
            Working… please wait. Extraction can take up to a minute.
          </div>
        )}
        {screen === "queue" ? (
          <>
            <p className="intro">
              Review supplier invoices, reconcile amounts and catch duplicates
              before export.
            </p>
            <div className="stats">
              {[
                ["All invoices", rows.length, "file"],
                ["Pending review", counts.pending, "alert"],
                ["Approved", counts.approved, "check"],
              ].map(([title, n, icon]) => (
                <div className="stat" key={title}>
                  <div className="stat-icon">
                    <Icon name={String(icon)} />
                  </div>
                  <div>
                    <span>{title}</span>
                    <strong>{n}</strong>
                  </div>
                </div>
              ))}
            </div>
            <div
              className={"drop " + (drag ? "drag" : "")}
              onDragOver={(e) => {
                e.preventDefault();
                setDrag(true);
              }}
              onDragLeave={() => setDrag(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDrag(false);
                pick(e.dataTransfer.files[0]);
              }}
            >
              <div className="drop-icon">
                <Icon name="upload" />
              </div>
              <div>
                <h2>Drop an invoice here</h2>
                <p>PDF, PNG or JPEG · up to 10 MB and 10 pages</p>
              </div>
              <button
                className="secondary"
                onClick={() => file.current?.click()}
                disabled={busy}
              >
                Browse files
              </button>
            </div>
            <section className="panel queue">
              <div className="panel-head">
                <h2>Recent invoices</h2>
                <select
                  aria-label="Filter invoices"
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                >
                  <option value="all">All statuses</option>
                  <option value="pending">Pending review</option>
                  <option value="approved">Approved</option>
                  <option value="rejected">Rejected</option>
                </select>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Supplier / Invoice</th>
                      <th>Uploaded</th>
                      <th>Total</th>
                      <th>Status</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows
                      .filter((r) => filter === "all" || r.status === filter)
                      .map((r) => (
                        <tr key={r.id}>
                          <td>
                            <strong>
                              {r.invoice.vendor || "Unknown supplier"}
                            </strong>
                            <small>
                              {r.invoice.invoice_number || r.filename}
                            </small>
                          </td>
                          <td>{date(r.created)}</td>
                          <td>
                            {r.invoice.currency || ""} {r.invoice.total || "—"}
                          </td>
                          <td>
                            <span className={"pill " + r.status}>
                              {statusLabel(r.status)}
                            </span>
                          </td>
                          <td>
                            <button
                              className="link"
                              onClick={() => open(r.id)}
                              disabled={busy}
                            >
                              Open <Icon name="chevron" />
                            </button>
                          </td>
                        </tr>
                      ))}
                  </tbody>
                </table>
                {!rows.filter((r) => filter === "all" || r.status === filter)
                  .length && (
                  <div className="empty">
                    <Icon name="file" />
                    <h3>No invoices to show</h3>
                    <p>Upload an invoice to start your review.</p>
                  </div>
                )}
              </div>
            </section>
            <p className="foot">
              Prototype only · Use synthetic documents. Original files and
              extracts are stored in the local database.
            </p>
          </>
        ) : (
          record &&
          draft && (
            <>
              <div className="review-top">
                <button className="link" onClick={() => setScreen("queue")}>
                  ← Back to queue
                </button>
                <span className={"pill " + record.status}>
                  {statusLabel(record.status)}
                </span>
                <span className="muted">
                  Record #{record.id} · {record.engine}
                </span>
              </div>
              <div className="review-layout">
                <section className="panel preview">
                  <div className="panel-head">
                    <div>
                      <h2>Original document</h2>
                      <p>{record.filename}</p>
                    </div>
                    <a
                      className="link"
                      href={`/api/invoices/${record.id}/original`}
                      target="_blank"
                      rel="noreferrer"
                    >
                      Open ↗
                    </a>
                  </div>
                  <div className="preview-body">
                    {record.mime === "application/pdf" ? (
                      <img
                        alt={`Original invoice page ${page}`}
                        src={`/api/invoices/${record.id}/preview/${page}`}
                      />
                    ) : (
                      <img
                        alt="Original invoice scan"
                        src={`/api/invoices/${record.id}/original`}
                      />
                    )}
                  </div>
                  {record.pages > 1 && (
                    <div className="page-nav">
                      <button
                        className="secondary"
                        disabled={page === 1}
                        onClick={() => setPage(page - 1)}
                      >
                        Previous
                      </button>
                      <span>
                        Page {page} / {record.pages}
                      </span>
                      <button
                        className="secondary"
                        disabled={page === record.pages}
                        onClick={() => setPage(page + 1)}
                      >
                        Next
                      </button>
                    </div>
                  )}
                  <div className="source">
                    <button className="link" onClick={() => setSource(!source)}>
                      {source ? "Hide" : "Show"} extracted source text
                    </button>
                    {source && (
                      <pre>{record.source_text || "No text available"}</pre>
                    )}
                  </div>
                </section>
                <div className="right">
                  <section
                    className={
                      "decision " +
                      (blocks.length
                        ? "blocked"
                        : warnings.length
                          ? "warning"
                          : "clear")
                    }
                  >
                    <Icon
                      name={
                        blocks.length || warnings.length ? "alert" : "check"
                      }
                    />
                    <div>
                      <h2>
                        {blocks.length
                          ? "Approval blocked"
                          : warnings.length
                            ? "Human review required"
                            : "Checks passed — confirm against original"}
                      </h2>
                      <p>
                        {blocks.length} blocking · {warnings.length} review
                        warnings ·{" "}
                        {record.checks.filter((c) => c.level === "pass").length}{" "}
                        checks passed
                      </p>
                      {dirty && (
                        <p>
                          <b>Unsaved changes:</b> save to recompute checks.
                        </p>
                      )}
                    </div>
                  </section>
                  <section className="panel">
                    <div className="panel-head">
                      <div>
                        <h2>Extracted fields</h2>
                        <p>Compare every value against the invoice.</p>
                      </div>
                      <span className="muted">Editable before approval</span>
                    </div>
                    <div className="fields">
                      {fields.map((k) => {
                        const problem = record.checks.find(
                          (c) => c.field === k && c.level !== "pass",
                        );
                        return (
                          <label key={k}>
                            <span>{labels[k]}</span>
                            <input
                              value={draft[k] ?? ""}
                              placeholder="Not found"
                              onChange={(e) => change(k, e.target.value)}
                              disabled={!pending || busy}
                              className={problem ? "field-warning" : ""}
                            />
                            <small className={problem ? "warn-text" : "muted"}>
                              {dirty
                                ? "Save to recheck"
                                : problem
                                  ? problem.message
                                  : record.evidence[k]}
                            </small>
                          </label>
                        );
                      })}
                    </div>
                  </section>
                  <section className="panel">
                    <div className="panel-head">
                      <h2>Line items</h2>
                      <button
                        className="link"
                        disabled={!pending || busy}
                        onClick={() => {
                          setDraft({
                            ...draft,
                            line_items: [
                              ...draft.line_items,
                              {
                                description: null,
                                quantity: null,
                                unit_price: null,
                                amount: null,
                              },
                            ],
                          });
                          setConfirmed(false);
                        }}
                      >
                        + Add line
                      </button>
                    </div>
                    <div className="table-wrap">
                      <table className="lines">
                        <thead>
                          <tr>
                            <th>Description</th>
                            <th>Qty</th>
                            <th>Unit price</th>
                            <th>Amount</th>
                            <th></th>
                          </tr>
                        </thead>
                        <tbody>
                          {draft.line_items.map((line, i) => (
                            <tr key={i}>
                              {(
                                [
                                  "description",
                                  "quantity",
                                  "unit_price",
                                  "amount",
                                ] as const
                              ).map((k) => (
                                <td key={k}>
                                  <input
                                    aria-label={`Line ${i + 1} ${k}`}
                                    value={line[k] ?? ""}
                                    disabled={!pending || busy}
                                    onChange={(e) => {
                                      setDraft({
                                        ...draft,
                                        line_items: draft.line_items.map(
                                          (l, j) =>
                                            j === i
                                              ? {
                                                  ...l,
                                                  [k]: e.target.value || null,
                                                }
                                              : l,
                                        ),
                                      });
                                      setConfirmed(false);
                                    }}
                                  />
                                </td>
                              ))}
                              <td>
                                <button
                                  aria-label={"Remove line " + (i + 1)}
                                  className="link"
                                  disabled={!pending || busy}
                                  onClick={() => {
                                    setDraft({
                                      ...draft,
                                      line_items: draft.line_items.filter(
                                        (_, j) => j !== i,
                                      ),
                                    });
                                    setConfirmed(false);
                                  }}
                                >
                                  ×
                                </button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                      {!draft.line_items.length && (
                        <p className="empty">
                          No items extracted. Add from the original.
                        </p>
                      )}
                    </div>
                  </section>
                  <section className="panel">
                    <div className="panel-head">
                      <h2>Validation findings</h2>
                    </div>
                    <ul className="checks">
                      {record.checks.map((c, i) => (
                        <li key={i} className={c.level}>
                          <Icon name={c.level === "pass" ? "check" : "alert"} />
                          <span>{c.message}</span>
                        </li>
                      ))}
                    </ul>
                  </section>
                  {pending ? (
                    <section className="panel actions">
                      <h2>Clerk decision</h2>
                      <label>
                        Review / correction note
                        <textarea
                          value={note}
                          onChange={(e) => setNote(e.target.value)}
                          placeholder="Describe corrections, warning resolution or rejection reason."
                          rows={3}
                        />
                      </label>
                      <label className="confirm">
                        <input
                          type="checkbox"
                          checked={confirmed}
                          onChange={(e) => setConfirmed(e.target.checked)}
                        />{" "}
                        I compared all fields and line items against the
                        original document.
                      </label>
                      <div className="actions-row">
                        <button
                          className="secondary danger"
                          disabled={busy || !note.trim()}
                          onClick={() => act("reject")}
                        >
                          Reject
                        </button>
                        <button
                          className="secondary"
                          disabled={busy}
                          onClick={() => act("save")}
                        >
                          Save & recheck
                        </button>
                        <button
                          className="primary"
                          disabled={
                            busy ||
                            dirty ||
                            !!blocks.length ||
                            !confirmed ||
                            (!!warnings.length && !note.trim())
                          }
                          onClick={() => act("approve")}
                        >
                          Approve invoice
                        </button>
                      </div>
                      <p className="muted">
                        Approval is a local review decision, not payment
                        authorization.
                      </p>
                    </section>
                  ) : record.status === "approved" ? (
                    <a
                      className="primary export"
                      href={`/api/invoices/${record.id}/export`}
                    >
                      <Icon name="download" />
                      Export approved JSON
                    </a>
                  ) : null}
                  <section className="panel">
                    <div className="panel-head">
                      <h2>Audit history</h2>
                      <Icon name="history" />
                    </div>
                    <div className="audit">
                      {record.history.map((h, i) => (
                        <details key={i}>
                          <summary>
                            <strong>{h.action}</strong> · {date(h.at)}
                          </summary>
                          <p>{h.note || "No note"}</p>
                          <pre>
                            {h.before_data
                              ? `Before: ${h.before_data}\n\n`
                              : ""}
                            After: {h.after_data}
                          </pre>
                        </details>
                      ))}
                    </div>
                  </section>
                </div>
              </div>
            </>
          )
        )}
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
