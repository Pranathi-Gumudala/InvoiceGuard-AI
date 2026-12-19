"""Single-user prototype API. SQLite serializes review/approval transactions."""
import hashlib
import json
import os
import sqlite3
import fitz
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from .models import Invoice, Review
from .extraction import extract, MAX_BYTES
from .validation import validate, duplicate_matches

app = FastAPI(title="InvoiceGuard AI")
ROOT = Path(__file__).resolve().parent.parent

def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

@contextmanager
def database():
    path = os.getenv("INVOICE_DB", str(ROOT / "data" / "invoices.db"))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=15)
    db.row_factory = sqlite3.Row
    try:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS invoices (
          id INTEGER PRIMARY KEY, filename TEXT, digest TEXT, mime TEXT, original BLOB,
          text TEXT, scanned INTEGER, engine TEXT, data TEXT, status TEXT,
          revision INTEGER, created TEXT);
        CREATE TABLE IF NOT EXISTS audit (
          id INTEGER PRIMARY KEY, invoice_id INTEGER, at TEXT, action TEXT, note TEXT,
          before_data TEXT, after_data TEXT);
        """)
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

def get_row(db, id_):
    row = db.execute("SELECT * FROM invoices WHERE id=?", (id_,)).fetchone()
    if row is None: raise HTTPException(404,"Invoice not found")
    return row

def audit(db,id_,action,note,before,after):
    db.execute("INSERT INTO audit(invoice_id,at,action,note,before_data,after_data) VALUES(?,?,?,?,?,?)",
               (id_,now(),action,note,before,after))

def decision(db,row,invoice):
    # Earlier active records take priority; already-approved records always count.
    rows = db.execute("""SELECT id,digest,data,status FROM invoices WHERE id<>?
        AND status<>'rejected' AND (id<? OR status='approved')""",(row["id"],row["id"]))
    candidates = duplicate_matches(invoice,row["digest"],
        [(r["id"],r["digest"],Invoice.model_validate_json(r["data"]),r["status"]) for r in rows])
    checks,evidence = validate(invoice,row["text"],bool(row["scanned"]),candidates)
    return checks,evidence,candidates

def detail(db,row):
    invoice = Invoice.model_validate_json(row["data"])
    checks,evidence,duplicates = decision(db,row,invoice)
    history = [dict(r) for r in db.execute("SELECT at,action,note,before_data,after_data FROM audit WHERE invoice_id=? ORDER BY id DESC",(row["id"],))]
    return dict(id=row["id"],filename=row["filename"],created=row["created"],mime=row["mime"],
        pages=page_count(row),status=row["status"],revision=row["revision"],engine=row["engine"],invoice=invoice,
        checks=checks,evidence=evidence,duplicates=duplicates,history=history,source_text=row["text"])

@app.get("/api/health")
def health():
    return {"status":"ok","gemini_configured":bool(os.getenv("GEMINI_API_KEY")) and os.getenv("EXTRACTION_MODE","gemini")=="gemini"}

@app.get("/api/invoices")
def list_invoices():
    with database() as db:
        return [dict(id=r["id"],filename=r["filename"],status=r["status"],created=r["created"],
                     invoice=json.loads(r["data"])) for r in db.execute("SELECT * FROM invoices ORDER BY id DESC")]

@app.post("/api/invoices",status_code=201)
def upload(file: UploadFile = File(...)):
    data=file.file.read(MAX_BYTES+1)
    try:
        invoice,text,scanned,engine,mime=extract(data)
    except Exception as exc:
        # Never return provider internals, keys or document contents.
        if isinstance(exc,ValueError): raise HTTPException(422,"Invalid or unsupported document. Use PDF/PNG/JPEG, up to 10 MB and 10 pages.")
        raise HTTPException(422,"Document extraction failed. Check file quality and extraction configuration; no record was created.")
    digest=hashlib.sha256(data).hexdigest()
    with database() as db:
        cur=db.execute("""INSERT INTO invoices(filename,digest,mime,original,text,scanned,engine,data,status,revision,created)
          VALUES(?,?,?,?,?,?,?,?,?,?,?)""",(Path(file.filename or "invoice").name[:200],digest,mime,data,text,int(scanned),engine,
          invoice.model_dump_json(),"pending",1,now()))
        id_=cur.lastrowid
        audit(db,id_,"extracted",engine,None,invoice.model_dump_json())
        return detail(db,get_row(db,id_))

@app.get("/api/invoices/{id_}")
def get_invoice(id_:int):
    with database() as db: return detail(db,get_row(db,id_))

def page_count(row):
    if row["mime"] != "application/pdf":
        return 1
    with fitz.open(stream=row["original"],filetype="pdf") as doc:
        return len(doc)

@app.get("/api/invoices/{id_}/preview/{page}")
def preview(id_:int,page:int):
    with database() as db:
        row=get_row(db,id_)
        if row["mime"]!="application/pdf":
            raise HTTPException(404,"Preview page is only available for PDFs")
        with fitz.open(stream=row["original"],filetype="pdf") as doc:
            if not 1 <= page <= len(doc):
                raise HTTPException(404,"Page not found")
            pix=doc[page-1].get_pixmap(matrix=fitz.Matrix(1.5,1.5),alpha=False)
            return Response(pix.tobytes("png"),media_type="image/png",
                            headers={"Cache-Control":"no-store"})

@app.get("/api/invoices/{id_}/original")
def original(id_:int):
    with database() as db:
        row=get_row(db,id_)
        return Response(row["original"],media_type=row["mime"],headers={"X-Content-Type-Options":"nosniff","Cache-Control":"no-store"})

@app.post("/api/invoices/{id_}/{action}")
def review(id_:int,action:str,request:Review):
    if action not in {"save","approve","reject"}: raise HTTPException(404,"Unknown action")
    with database() as db:
        row = get_row(db,id_)
        if row["status"]!="pending" or row["revision"]!=request.revision:
            raise HTTPException(409,"Record changed or already finalized. Reload the record.")
        new = request.invoice
        if action=="approve":
            checks,_,_=decision(db,row,new)
            if any(c["level"]=="block" for c in checks):
                raise HTTPException(409,"Resolve blocking checks before approval.")
            if not request.confirmed:
                raise HTTPException(409,"Confirm that you compared all values with the original.")
            if any(c["level"]=="review" for c in checks) and not request.note.strip():
                raise HTTPException(409,"Explain how review warnings were resolved.")
        if action=="reject" and not request.note.strip():
            raise HTTPException(409,"Enter a reason for rejection.")
        if action=="save" and row["data"]!=new.model_dump_json() and not request.note.strip():
            raise HTTPException(409,"Enter a reason for corrections.")
        status={"save":"pending","approve":"approved","reject":"rejected"}[action]
        if action=="reject": new=Invoice.model_validate_json(row["data"])
        if action=="approve" and row["data"]!=new.model_dump_json() and not request.note.strip():
            raise HTTPException(409,"Enter a reason for corrections.")
        db.execute("UPDATE invoices SET data=?,status=?,revision=revision+1 WHERE id=?",(new.model_dump_json(),status,id_))
        audit(db,id_,action,request.note,row["data"],new.model_dump_json())
        return detail(db,get_row(db,id_))

@app.get("/api/invoices/{id_}/export")
def export(id_:int):
    with database() as db:
        row=get_row(db,id_)
        if row["status"]!="approved": raise HTTPException(409,"Approve before export.")
        return Response(row["data"],media_type="application/json",headers={"Content-Disposition":f'attachment; filename="invoice-{id_}.json"'})

if (ROOT/"frontend"/"dist").exists():
    app.mount("/",StaticFiles(directory=ROOT/"frontend"/"dist",html=True),name="frontend")
