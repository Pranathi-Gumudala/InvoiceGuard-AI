"""Optional browser smoke test and screenshot capture. Requires playwright + Chromium.
Start server on 127.0.0.1:8000 with a NEW demo database before running.
"""
import os
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.getenv("DEMO_CAPTURES","test-results"))
OUT.mkdir(parents=True,exist_ok=True)
steps=[]
def capture(page,name,caption):
    page.wait_for_timeout(700)
    page.screenshot(path=str(OUT/f"{name}.png"))
    steps.append((name,caption))
def send(page,name):
    page.locator('input[type=file]').set_input_files(str(ROOT/"tests"/"invoices"/name))
    expect(page.get_by_role("heading",name="Review invoice",exact=True)).to_be_visible(timeout=20000)
    expect(page.get_by_text(name,exact=True)).to_be_visible(timeout=20000)
def queue(page):
    page.get_by_text("← Back to queue").click()
    expect(page.get_by_role("heading",name="Invoice queue")).to_be_visible()
with sync_playwright() as pw:
    executable=os.getenv("CHROMIUM_PATH")
    browser=pw.chromium.launch(executable_path=executable,headless=True,args=["--no-sandbox","--disable-dev-shm-usage","--single-process"])
    page=browser.new_page(viewport={"width":1440,"height":900}, device_scale_factor=1)
    errors=[]
    page.on("pageerror",lambda error: errors.append(str(error)))
    page.goto("http://127.0.0.1:8000")
    expect(page.get_by_role("heading",name="Invoice queue")).to_be_visible()
    capture(page,"01","InvoiceGuard AI | Local OCR demonstration. Upload fictional invoices; no automatic payment.")
    send(page,"01-clean.pdf")
    expect(page.get_by_role("heading",name="Checks passed — confirm against original")).to_be_visible()
    capture(page,"02","A clean invoice: compare the original PDF against the editable extraction. Checks reconcile amounts.")
    page.get_by_text("Validation findings").scroll_into_view_if_needed()
    capture(page,"03","Validation findings and clerk confirmation. Text matching supports review but does not prove correctness.")
    page.get_by_text("I compared all fields and line items").click()
    page.get_by_role("button",name="Approve invoice").click()
    expect(page.get_by_text("Export approved JSON")).to_be_visible()
    page.get_by_text("Export approved JSON").scroll_into_view_if_needed()
    capture(page,"04","Approval is a human decision. The approved record can export JSON; audit history records the change.")
    queue(page);send(page,"06-exact-copy.pdf")
    expect(page.get_by_role("heading",name="Approval blocked")).to_be_visible()
    page.get_by_text("Exact file duplicate candidate",exact=False).scroll_into_view_if_needed()
    capture(page,"05","Exact duplicate upload: matching SHA-256 blocks approval even though totals are correct.")
    queue(page);send(page,"07-reformatted.pdf")
    page.get_by_text("Invoice number duplicate candidate",exact=False).first.scroll_into_view_if_needed()
    capture(page,"06","Different file bytes, same supplier and invoice number: the business-key check also blocks approval.")
    queue(page);send(page,"02-blurry.png")
    expect(page.get_by_role("heading",name="Approval blocked")).to_be_visible()
    capture(page,"07","Messy scan: OCR misses totals and line items. No guessed values and no approval until corrected.")
    page.get_by_text("Validation findings").scroll_into_view_if_needed()
    capture(page,"08","The findings identify missing and invalid values. A clerk must compare the original, not trust OCR blindly.")
    queue(page);send(page,"05-wrong-total.pdf")
    page.get_by_text("Subtotal + tax does not equal total.",exact=True).last.scroll_into_view_if_needed()
    capture(page,"09","The printed total is wrong: extraction reflects the document, but the deterministic arithmetic check blocks approval.")
    page.get_by_placeholder("Describe corrections, warning resolution or rejection reason.").fill("Printed total does not reconcile; request corrected supplier invoice.")
    page.get_by_role("button",name="Reject",exact=True).click()
    expect(page.get_by_text("Rejected",exact=True)).to_be_visible()
    page.get_by_text("Audit history").scroll_into_view_if_needed()
    capture(page,"10","Reject with a reason; decisions and before/after snapshots are preserved in the local audit history.")
    queue(page)
    capture(page,"11","Queue shows the outcomes. Eight fixture tests passed; live Gemini needs an API key. Prototype only.")
    assert not errors, errors
    browser.close()
(OUT/"captions.tsv").write_text("\n".join(f"{name}\t{caption}" for name,caption in steps)+"\n")
print(f"Browser smoke passed: {len(steps)} actual UI captures; no page errors.")
