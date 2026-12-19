# AI usage and accountability
ChatGPT assisted in planning, generating the React/TypeScript and FastAPI code, fixture generation, tests, documentation and debugging. The developer must review, understand and own every line before submission. No claim that Pranathi completed independent manual code review or interviewed a customer.

Runtime: Gemini is optional and receives the supplied document bytes and extraction prompt, returning schema-constrained JSON. Pydantic validates the output shape. Money/date/duplicate checks are independent Python code. The document is untrusted and instructions embedded in it should be ignored; prompting is not a security boundary. No tools or payment actions are exposed to the model.

Verification: local mode genuinely reads PDF text or Tesseract OCR, then uses a small label parser. It is not an AI-LLM extraction result. Gemini request shape and parsing were exercised with a mocked response only. No API key was available, so no live model accuracy results or endpoint availability are claimed. See the verification log and rerun with synthetic files in Gemini mode before submitting if possible.

Suggested human review: walk through extraction.py, validation.py, main.py and main.tsx in that order; inspect tests and compare every synthetic PDF/scan with ground_truth.json. Verify approved JSON against original. Never enter a real council invoice into this prototype.
