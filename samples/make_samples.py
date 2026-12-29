"""Draws SYNTHETIC test images. They are not photographs of real equipment."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).parent


def make(name, lines, blur=0, lamp=None):
    img = Image.new("RGB", (1200, 850), "#9aa3ab")
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((120, 120, 1080, 700), 30, fill="#f4f4f0", outline="#333", width=5)
    y = 190
    for text, size in lines:
        d.text((600, y), text, font=ImageFont.load_default(size), fill="#111", anchor="mm")
        y += size + 45
    if lamp:
        d.ellipse((520, 450, 680, 610), fill=lamp, outline="#222", width=8)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    d = ImageDraw.Draw(img)
    d.text((600, 800), "SYNTHETIC TEST IMAGE", font=ImageFont.load_default(34), fill="#111", anchor="mm")
    img.save(OUT / name, quality=92)


label = lambda m: [("AQUA FILTER CARTRIDGE", 56), (f"MODEL {m}", 120), ("Sediment + Carbon", 44)]
make("synthetic_label_WF-204.jpg", label("WF-204"))
make("synthetic_label_WF-301.jpg", label("WF-301"))
make("synthetic_label_blurry.jpg", label("WF-204"), blur=22)
make("synthetic_status_indicator.jpg", [("FILTER STATUS", 64), ("GREEN = OK", 48)], lamp="#1fbf5b")
