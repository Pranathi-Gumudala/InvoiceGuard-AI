"""Generate fictional invoices and ground truth; no real supplier information."""
from pathlib import Path
from reportlab.pdfgen import canvas
from PIL import Image, ImageFilter
import fitz
import json
import shutil

DIR=Path(__file__).parent/"invoices"
DIR.mkdir(exist_ok=True)
def invoice(vendor, number, total="120.00", subtotal="100.00", tax="20.00", items=None, due="2026-12-30"):
    return dict(vendor=vendor,invoice_number=number,invoice_date="2026-12-01",due_date=due,
        currency="GBP",subtotal=subtotal,tax=tax,total=total,
        line_items=items or [dict(description="Office paper",quantity="2",unit_price="50.00",amount="100.00")])

def pdf(path,d,multi=False,variant=False):
    c=canvas.Canvas(str(path),pagesize=(595,842),invariant=1)
    c.setFillColorRGB(.12,.24,.20);c.rect(0,752,595,90,fill=1,stroke=0)
    c.setFillColorRGB(1,1,1);c.setFont("Helvetica-Bold",27);c.drawString(42,792,"SUPPLIER INVOICE")
    c.setFillColorRGB(.1,.1,.1);c.setFont("Helvetica",14)
    y=715
    for k,label in [("vendor","Vendor"),("invoice_number","Invoice number"),("invoice_date","Invoice date"),("due_date","Due date"),("currency","Currency")]:
        if d[k] is not None:
            c.drawString(42,y,f"{label}: {d[k]}");y-=27
    c.setFont("Helvetica-Bold",12); c.drawString(42,y-16,"Description | Quantity | Unit price | Amount");y-=48
    c.setFont("Helvetica",13)
    for i,item in enumerate(d["line_items"]):
        if multi and i==1:
            c.showPage();y=750;c.setFont("Helvetica",13);c.drawString(42,790,"Invoice continued – page 2")
        c.drawString(42,y," | ".join(item.values()));y-=31
    c.line(42,y,550,y);y-=32
    for k,label in [("subtotal","Subtotal"),("tax","VAT"),("total","Total")]:
        c.drawString(42,y,f"{label}: {d[k]}");y-=28
    if variant: c.drawString(42,90,"Reformatted supplier copy")
    c.setFont("Helvetica",10);c.drawString(42,42,"FICTIONAL TEST DOCUMENT · NOT FOR PAYMENT")
    c.save()
def scan(src,dst,rotate=False,blur=False):
    with fitz.open(src) as doc:
        pix=doc[0].get_pixmap(matrix=fitz.Matrix(2,2))
        im=Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
    if blur: im=im.resize((700,990)).filter(ImageFilter.GaussianBlur(1.2))
    if rotate: im=im.rotate(90,expand=True)
    im.save(dst)
truth={}
def add(name,d,kind="pdf",**kw):
    truth[name]=d
    if kind=="pdf":pdf(DIR/name,d,**kw)
    else:
        tmp=DIR/"tmp.pdf";pdf(tmp,d);scan(tmp,DIR/name,**kw);tmp.unlink()
d=invoice("Northbank Office Supplies","NB-1042")
add("01-clean.pdf",d)
add("02-blurry.png",invoice("Elm Street Stationery","ES-881"),"scan",blur=True)
add("03-rotated.png",invoice("River Lane Services","RL-510"),"scan",rotate=True)
add("04-missing-number.pdf",invoice("Hillside Traders",None))
add("05-wrong-total.pdf",invoice("Fern Road Supplies","FR-901",total="125.00"))
shutil.copyfile(DIR/"01-clean.pdf",DIR/"06-exact-copy.pdf");truth["06-exact-copy.pdf"]=d
add("07-reformatted.pdf",d,variant=True)
add("08-multipage.pdf",invoice("Maple Works","MW-220",total="156.00",subtotal="130.00",tax="26.00",
    items=[dict(description="Cable",quantity="3",unit_price="40.00",amount="120.00"),dict(description="Delivery",quantity="1",unit_price="10.00",amount="10.00")]),multi=True)
(DIR/"ground_truth.json").write_text(json.dumps(truth,indent=2)+"\n")
