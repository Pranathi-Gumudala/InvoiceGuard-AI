"""API-level verification against real PDF/PNG fixture bytes, using temporary SQLite."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import app
from backend.models import Invoice
from backend.validation import duplicate_matches
from backend.extraction import gemini_extract

FIXTURES=Path(__file__).parent/"invoices"
TRUTH=json.loads((FIXTURES/"ground_truth.json").read_text())

class Workflow(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.env=patch.dict(os.environ,{"INVOICE_DB":str(Path(self.temp.name)/"test.db"),"EXTRACTION_MODE":"local"})
        self.env.start()
        self.client=TestClient(app)
    def tearDown(self):
        self.env.stop(); self.temp.cleanup()
    def upload(self,name):
        r=self.client.post("/api/invoices",files={"file":(name,(FIXTURES/name).read_bytes())})
        self.assertEqual(r.status_code,201,r.text);return r.json()
    def action(self,r,action,invoice=None,confirmed=True,note="Compared against original."):
        return self.client.post(f"/api/invoices/{r['id']}/{action}",json={
            "invoice":invoice if invoice is not None else r["invoice"],"confirmed":confirmed,"note":note,"revision":r["revision"]})
    def test_eight_documents(self):
        report=[]
        for name,expected in TRUTH.items():
            r=self.upload(name)
            differences={k:{"expected":v,"actual":r["invoice"][k]} for k,v in expected.items() if v!=r["invoice"][k]}
            blockers=[c["message"] for c in r["checks"] if c["level"]=="block"]
            warnings=[c["message"] for c in r["checks"] if c["level"]=="review"]
            approval=self.action(r,"approve")
            should_block=name[:2] in {"02","03","04","05","06","07"}
            self.assertEqual(approval.status_code,409 if should_block else 200,approval.text)
            if name[:2] in {"01","04","05","06","07","08"}: self.assertFalse(differences)
            if name[:2] in {"06","07"}:self.assertTrue(r["duplicates"])
            report.append(dict(name=name,engine=r["engine"],differences=differences,blockers=blockers,
                               warnings=warnings,approval=approval.status_code,actual=r["invoice"]))
        log=Path(os.getenv("VERIFICATION_OUTPUT",str(Path(self.temp.name)/"results.json")))
        log.write_text(json.dumps(report,indent=2)+"\n")
    def test_review_and_export(self):
        r=self.upload("03-rotated.png")
        self.assertEqual(self.action(r,"approve").status_code,409)
        self.assertEqual(self.client.get(f"/api/invoices/{r['id']}/export").status_code,409)
        fixed=TRUTH["03-rotated.png"]
        saved=self.action(r,"save",fixed,note="Transcribed from rotated original.").json()
        self.assertEqual(saved["revision"],2)
        self.assertEqual(self.action(r,"approve",fixed).status_code,409)
        self.assertEqual(self.action(saved,"approve",confirmed=False).status_code,409)
        self.assertEqual(self.action(saved,"approve",note="").status_code,409)
        approved=self.action(saved,"approve")
        self.assertEqual(approved.status_code,200,approved.text)
        self.assertEqual(approved.json()["status"],"approved")
        self.assertEqual(len(approved.json()["history"]),3)
        self.assertEqual(self.client.get(f"/api/invoices/{r['id']}/export").json(),fixed)
        self.assertEqual(self.action(approved.json(),"save").status_code,409)
    def test_duplicate_order_and_rejection(self):
        first=self.upload("01-clean.pdf"); copy=self.upload("06-exact-copy.pdf")
        self.assertEqual(self.action(copy,"approve").status_code,409)
        self.assertEqual(self.action(first,"reject").status_code,200)
        copy=self.client.get(f"/api/invoices/{copy['id']}").json()
        self.assertEqual(self.action(copy,"approve").status_code,200)
        third=self.upload("07-reformatted.pdf")
        self.assertEqual(self.action(third,"approve").status_code,409)
    def test_possible_duplicate(self):
        a=Invoice.model_validate(TRUTH["01-clean.pdf"])
        b=a.model_copy(update={"invoice_number":"NB-104Z"})
        result=duplicate_matches(b,"different",[(1,"orig",a,"approved")])
        self.assertEqual(result[0]["kind"],"possible")
    def test_bad_file(self):
        r=self.client.post("/api/invoices",files={"file":("invalid.pdf",b"not a pdf")})
        self.assertEqual(r.status_code,422)
        self.assertEqual(self.client.get("/api/invoices").json(),[])
    def test_original_bytes(self):
        r=self.upload("02-blurry.png")
        original=self.client.get(f"/api/invoices/{r['id']}/original")
        self.assertEqual(original.content,(FIXTURES/"02-blurry.png").read_bytes())
    def test_gemini_contract_mocked(self):
        expected=TRUTH["01-clean.pdf"]
        with patch.dict(os.environ,{"GEMINI_API_KEY":"fake-test-key"}),patch("backend.extraction.httpx.post") as post:
            post.return_value.json.return_value={"candidates":[{"content":{"parts":[{"text":json.dumps(expected)}]}}]}
            result=gemini_extract(b"fake","application/pdf")
            self.assertEqual(result.model_dump(),expected)
            payload=post.call_args.kwargs["json"]
            self.assertIn("responseSchema",payload["generationConfig"])
            self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"],"fake-test-key")
            self.assertIn("inlineData",payload["contents"][0]["parts"][1])
    def test_validation_missing_and_mismatch(self):
        r=self.upload("01-clean.pdf")
        bad={**r["invoice"],"due_date":"2026-11-01","total":"999.99"}
        self.assertEqual(self.action(r,"approve",bad).status_code,409)
        line={**r["invoice"]["line_items"][0],"amount":"99.00"}
        self.assertEqual(self.action(r,"approve",{**r["invoice"],"line_items":[line]}).status_code,409)

if __name__=="__main__":unittest.main()
