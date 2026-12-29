# PROOFLINE
Don't just report that the job is done. Show what the evidence actually supports.

Gemma 4 (`gemma-4-26b-a4b-it`, Gemini API, `google-genai`) maps work-order requirements to photographs as
SUPPORTED, MISMATCH, MISSING or UNCLEAR. A human supervisor makes every approval decision.

## Run (two terminals)
Backend (first create `backend/.env` as described in PREFLIGHT.md):

    cd backend
    .venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
    pip install -r requirements.txt
    python preflight.py
    uvicorn main:app --port 8000

Frontend:

    cd frontend
    npm install
    npm run dev                     # http://localhost:5173

Tests (Gemma stubbed): `pip install pytest httpx`, then `python -m pytest backend/tests`

## How statuses are decided
- MISSING by rule: no photo tagged to the requirement and no untagged photo. Gemma may also report it.
- Gemma's reply is validated. Unknown requirement or image IDs reject the whole reply.
- SUPPORTED or MISMATCH that Gemma marks uncertain becomes UNCLEAR.
- With an expected model number, the value Gemma reads must agree with the status, else UNCLEAR.

## Limits
- No user accounts: the supervisor name is typed, not authenticated. Local demo only.
- Gemma sees the expected model in its prompt, which could bias how it reads a poor label. Check blurry cases.
- Audit log is ordinary SQLite, not tamper-proof. Nothing here certifies physical safety or repair quality.

## Provenance
Written from an empty directory on December 29, 2026 during HACKCEMBER'26, with Claude (an AI coding
assistant) generating the code. Claude is not used at runtime. Files in `samples/` are synthetic.
