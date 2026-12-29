"""Run before anything else:  python preflight.py [path/to/equipment_photo.jpg]"""
import sys
import time
from pathlib import Path

import config
from services import gemma_service as gemma

photo = Path(sys.argv[1]) if len(sys.argv) > 1 else config.BASE.parent / "samples" / "synthetic_label_WF-204.jpg"


def run(name, **kwargs):
    print(f"\n=== {name} ===")
    start = time.time()
    try:
        text = gemma.generate(on_retry=print, **kwargs)
    except gemma.GemmaError as e:
        print(f"FAIL after {time.time() - start:.1f}s: {e}")
        return False
    print(f"HTTP 200 in {time.time() - start:.1f}s\n{text}")
    return True


print("Model:", config.MODEL, "| key configured:", config.key_configured())
a = run("TEST A: text only", prompt="Reply with the single word READY.")
if not photo.is_file():
    sys.exit(f"Photo not found: {photo}")
print("\nTest photo:", photo.name)
b = run("TEST B: photo + work order", images=[("IMG-01", photo)],
        prompt="Work order: replace a water purifier filter with model WF-204. "
               "Transcribe the model number visible in IMG-01. If unreadable, say UNREADABLE.")
print(f"\nResult: text={'PASS' if a else 'FAIL'} image={'PASS' if b else 'FAIL'}")
print("Check TEST B's answer against the photo yourself; HTTP 200 alone does not prove it read correctly.")
sys.exit(0 if a and b else 1)
