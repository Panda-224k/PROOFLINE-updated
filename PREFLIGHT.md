# Gemma preflight
    cd proofline/backend
    python -m venv .venv
    .venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
    pip install -r requirements.txt
    copy .env.example .env          # macOS/Linux: cp .env.example .env
    # edit .env and put your key in it (never paste it into a chat)
    python preflight.py             # or: python preflight.py C:\path\to\your_photo.jpg
