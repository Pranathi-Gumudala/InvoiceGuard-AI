# Questions & assumptions — InvoiceGuard AI
**Discovery status:** No council interview was available. These are questions I would ask, not answers supplied by the council. Assumptions are prototype decisions and must not be treated as policy.

| Priority | Question for council | Assumption in prototype / impact |
|---|---|---|
| P0 | Which mandatory fields prevent a payment? Are PO, vendor ID, bank details or tax numbers required? | Vendor, invoice number, invoice date, GBP, subtotal, VAT, total and complete line items are mandatory. PO and bank details excluded; no payment authorization. |
| P0 | How do you define a duplicate? Can invoice numbers recur annually or across supplier entities? Is there existing payment history? | Exact bytes or normalized supplier + invoice number blocks; same supplier/date/total is a review warning. Compare only this database. |
| P0 | Who can approve, correct, reject, or override a duplicate? Is segregation of duties required? | Single clerk in local demo; exact/business duplicates cannot be overridden. Reject an earlier erroneous pending record with reason if needed. Production needs identities, roles and dual control. |
| P0 | May PDFs and scans containing personal/bank data leave council infrastructure? Which AI provider, region, retention and DPA are approved? | Only fictional invoices; Gemini is opt-in via server API key. No public sharing of real documents. |
| P0 | What tolerance is permitted between line amounts, VAT and total? How do discounts, retention, shipping and VAT-inclusive items work? | GBP, VAT-exclusive lines, explicit decimal subtotal/tax/total; penny tolerance per check. Charges/discounts must be explicit lines; credit notes and other schemes blocked/unsupported. |
| P0 | What should happen if invoice data are uncertain or arithmetic cannot reconcile? | Require a human review; never auto-pay; unresolved blockers cannot be approved. |
| P0 | What constitutes approval vs payment release? What system should receive export and how do we prevent duplicate payment there? | Approval is local, not payment authorization. Approved JSON only; no payment-system connection. |
| P1 | What languages, currencies, scan quality and layout varieties occur? Multi-invoice files? | English, GBP, one invoice per upload, up to ten pages/10 MB; unknown formats need review. |
| P1 | Should invoices be retained? Who can view audit history? What is deletion policy? | Local SQLite retains originals and snapshots for demo; no automated retention or deletion. Do not use real data. |
| P1 | How many invoices/clerk/day, concurrency expectations and peak upload sizes? | Hundreds weekly described; synchronous processing for one at a time. Queue/background jobs deferred. |
| P1 | What is the acceptable false-negative rate for duplicate and critical field errors? How can we establish ground truth? | No acceptable production error rate presumed; validate against council-labeled diverse samples and measure missed critical fields before rollout. |
| P2 | Is accessibility, keyboard navigation, particular browser or screen reader support mandatory? | Desktop-first responsive UI, labeled inputs, status text not just color; formal accessibility testing deferred. |
| P2 | Which hosting, budget, network restrictions and operational monitoring are required? | Local/Docker demo; free hosting only for fictional data, and ephemeral SQLite unsuitable for payments. |

## Scope decisions
- Prefer understandable deterministic controls to an opaque AI confidence percentage.
- Treat missing fields as null; text presence is a supporting signal, not field-level proof.
- Compare duplicate records locally, serializing approval writes to avoid simultaneous approval races.
- Preserve edits, decisions and timestamps; no claim of tamper-proof audit.
