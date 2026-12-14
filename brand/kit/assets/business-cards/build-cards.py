"""Build one business card per row of numbers.csv, each with its own tracking number.

Run from anywhere:  python build-cards.py
Needs Microsoft Edge (or Chrome), Python with Pillow, and an internet connection for the fonts.

For every row it writes, into a folder named after the label:
  585-business-card-<label>-print.pdf     front + back with 0.125 in bleed, for printers that take a PDF
  585-business-card-<label>-front-print.png / .jpg   front with bleed, 1125 x 675 at 300 dpi, for printers that take images
  585-business-card-<label>-front.png     front at trim size, to check it
The back is the same on every card: back-print.png / .jpg sit once in this folder.
"""
import csv, re, shutil, subprocess, sys, tempfile, urllib.parse
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "585-business-card.html"

def find_browser():
    for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe"):
        if Path(p).exists():
            return p
    sys.exit("Could not find Edge or Chrome.")

BROWSER = find_browser()

def shoot(query, *args):
    url = SOURCE.as_uri() + "?" + urllib.parse.urlencode(query)
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run([BROWSER, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
                        "--virtual-time-budget=8000", "--run-all-compositor-stages-before-draw",
                        f"--user-data-dir={profile}", *args, url], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def image(query, out_png, size):
    w, h = size
    shoot(query, f"--window-size={w},{h}", "--force-device-scale-factor=3.125", f"--screenshot={out_png}")
    im = Image.open(out_png).convert("RGB")
    im.save(out_png, dpi=(300, 300))
    return im

def print_set(query, out_png):
    im = image(query, out_png, (360, 216))
    im.save(out_png.with_suffix(".jpg"), quality=95, subsampling=0, dpi=(300, 300))

def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")

def main():
    lines = [l for l in (HERE / "numbers.csv").read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]
    rows = list(csv.DictReader(lines))
    if not rows:
        sys.exit("numbers.csv has no rows.")
    seen = set()
    for row in rows:
        label, phone, name = (row.get("label") or "").strip(), (row.get("phone") or "").strip(), (row.get("name") or "").strip()
        digits = re.sub(r"\D", "", phone)
        if len(digits) == 11 and digits.startswith("1"):
            digits = digits[1:]
        if not label or len(digits) != 10:
            sys.exit(f"Row needs a label and a 10-digit phone number: {row}")
        s = slug(label)
        if s in seen:
            sys.exit(f"Two rows share the label '{label}'.")
        seen.add(s)
        folder = HERE / s
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir()
        q = {"phone": digits, **({"name": name} if name else {})}
        base = folder / f"585-business-card-{s}"
        shoot(q, "--no-pdf-header-footer", f"--print-to-pdf={base}-print.pdf")
        image({**q, "side": "front"}, Path(f"{base}-front.png"), (336, 192))
        print_set({**q, "bleed": "front"}, Path(f"{base}-front-print.png"))
        print(f"{label}: ({digits[:3]}) {digits[3:6]}-{digits[6:]} -> {folder.name}/")
    print_set({"bleed": "back"}, HERE / "585-business-card-back-print.png")
    print("Back: 585-business-card-back-print.png / .jpg")

if __name__ == "__main__":
    main()
