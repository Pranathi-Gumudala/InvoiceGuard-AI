"""Deterministic checks are independent of extraction; no model confidence scores."""
from decimal import Decimal, InvalidOperation
from datetime import date
import re
import unicodedata

def normalize(value):
    return "".join(c for c in unicodedata.normalize("NFKC", value or "").casefold() if c.isalnum())

def money(value):
    if value is None or not re.fullmatch(r"-?\d{1,12}(?:\.\d{1,4})?", value.strip()):
        return None
    try:
        return Decimal(value)
    except InvalidOperation:
        return None

def validate(invoice, text, scanned, duplicates):
    checks = []
    def flag(level, field, message):
        checks.append(dict(level=level,field=field,message=message))
    for field in ("vendor","invoice_number","invoice_date","currency","total"):
        if not (getattr(invoice,field) or "").strip():
            flag("block",field,"Required value missing.")
    if invoice.currency != "GBP":
        flag("block","currency","Prototype supports GBP only.")
    dates = {}
    for field in ("invoice_date","due_date"):
        value = getattr(invoice,field)
        if not value:
            if field == "due_date": flag("review",field,"Due date not printed or extracted.")
            continue
        try:
            dates[field] = date.fromisoformat(value)
            if dates[field].isoformat() != value: raise ValueError()
        except ValueError:
            flag("block",field,"Enter an unambiguous date as YYYY-MM-DD.")
    if len(dates)==2 and dates["due_date"] < dates["invoice_date"]:
        flag("block","due_date","Due date is before invoice date.")
    amounts = {f:money(getattr(invoice,f)) for f in ("subtotal","tax","total")}
    for field, val in amounts.items():
        if val is None: flag("block",field,"Missing or invalid decimal amount.")
        elif val < 0: flag("block",field,"Negative totals/credit notes outside scope.")
    if all(v is not None for v in amounts.values()):
        if abs(amounts["subtotal"]+amounts["tax"]-amounts["total"]) > Decimal("0.01"):
            flag("block","total","Subtotal + tax does not equal total.")
        else: flag("pass","total","Subtotal + tax reconciles.")
    if not invoice.line_items:
        flag("block","line_items","No line items. Add them from the original.")
    line_sum = Decimal(0)
    valid = bool(invoice.line_items)
    for i,item in enumerate(invoice.line_items):
        q,p,a = map(money,(item.quantity,item.unit_price,item.amount))
        if not (item.description or "").strip() or None in (q,p,a):
            flag("block","line_items",f"Line {i+1}: missing or invalid field."); valid=False
        elif q <= 0 or abs(q*p-a)>Decimal("0.01"):
            flag("block","line_items",f"Line {i+1}: quantity × price mismatch or invalid quantity."); valid=False
        else: line_sum += a
    if valid and amounts["subtotal"] is not None:
        if abs(line_sum-amounts["subtotal"])>Decimal("0.01"):
            flag("block","subtotal","Sum of line amounts does not equal subtotal.")
        else: flag("pass","subtotal","Line amounts reconcile.")
    if scanned: flag("review","document","Scanned document: OCR can misread characters; compare original.")
    evidence = {}
    # Literal text match is a signal, not proof of correct field association.
    for f,v in invoice.model_dump(exclude={"line_items"}).items():
        found = bool(v and len(normalize(v)) and normalize(v) in normalize(text))
        evidence[f] = "Text match" if found else "Not found in text"
        if v and not found: flag("review",f,"No literal text match; verify against original.")
    for d in duplicates:
        flag("block" if d["kind"] != "possible" else "review","duplicate",
             f'{d["kind"].capitalize()} duplicate candidate: record #{d["id"]} ({d["status"]}).')
    return checks,evidence

def duplicate_matches(invoice, digest, rows):
    result=[]
    for id_, old_hash, old, status in rows:
        same_vendor = bool(normalize(invoice.vendor)) and normalize(invoice.vendor)==normalize(old.vendor)
        if digest==old_hash: kind="exact file"
        elif same_vendor and normalize(invoice.invoice_number) and normalize(invoice.invoice_number)==normalize(old.invoice_number):
            kind="invoice number"
        elif same_vendor and money(invoice.total) is not None and money(invoice.total)==money(old.total) and invoice.invoice_date and invoice.invoice_date==old.invoice_date:
            kind="possible"
        else: continue
        result.append(dict(id=id_,kind=kind,status=status))
    return result
