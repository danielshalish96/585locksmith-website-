"""Build the Meta ads again with a tracking number in place of the main line, one set per row of numbers.csv.

Run from anywhere:  python build-ads.py
Needs Microsoft Edge (or Chrome), Python with Pillow, and an internet connection for the fonts.

For every row it writes a folder named after the label (Meta, Yelp, Google...), holding each chosen ad in three sizes
(square 1080 x 1080, portrait 1080 x 1350, story 1080 x 1920; landscape 1200 x 800 when asked for) with the tracking number on the image, plus the ad text
with the same number. Every file name says the platform and the number, e.g. yelp-ad-lockout-square-1080x1080-585-844-5823.png.
"""
import csv, re, shutil, subprocess, sys, tempfile, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "585-meta-ad.html"
COPY = HERE.parent / "585-meta-ads-copy.md"
MAIN = "(585) 454-9740"
ADS = ["lockout", "rekey", "smart-lock", "landlords", "students", "emergency", "homeowners"]
FORMATS = {"square": (540, 540, "1080x1080"), "portrait": (540, 675, "1080x1350"), "story": (540, 960, "1080x1920"), "landscape": (600, 400, "1200x800")}
DEFAULT_FORMATS = ["square", "portrait", "story"]

def find_browser():
    for p in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe"):
        if Path(p).exists():
            return p
    sys.exit("Could not find Edge or Chrome.")

BROWSER = find_browser()

def render(job):
    ad, fmt, digits, out = job
    w, h, _ = FORMATS[fmt]
    url = SOURCE.as_uri() + "?" + urllib.parse.urlencode({"ad": ad, "format": fmt, "phone": digits})
    with tempfile.TemporaryDirectory() as profile:
        subprocess.run([BROWSER, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars",
                        "--virtual-time-budget=8000", "--run-all-compositor-stages-before-draw",
                        f"--user-data-dir={profile}", f"--window-size={w},{h}", "--force-device-scale-factor=2",
                        f"--screenshot={out}", url], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    im = Image.open(out)
    if im.size != (w * 2, h * 2):
        sys.exit(f"{out.name} came out {im.size}, expected {(w * 2, h * 2)}.")
    return out

# Narrow a build with any mix of ad names, sizes and platform labels, e.g.
#   python build-ads.py homeowners square landscape yelp
# builds only the homeowners ad, square and as a 3:2 banner, for Yelp only.
ARGS = [a.lower() for a in sys.argv[1:]]
ONLY = [a for a in ARGS if a in ADS]
ONLY_FORMATS = [a for a in ARGS if a in FORMATS] or DEFAULT_FORMATS
ONLY_ROWS = [a for a in ARGS if a not in ADS and a not in FORMATS]

def main():
    lines = [l for l in (HERE / "numbers.csv").read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]
    rows = list(csv.DictReader(lines))
    if not rows:
        sys.exit("numbers.csv has no rows yet: add one line per tracking number under the header.")
    jobs, seen = [], set()
    if ONLY_ROWS:
        rows = [r for r in rows if (r.get("label") or "").strip().lower() in ONLY_ROWS]
        if not rows:
            sys.exit(f"No row in numbers.csv is labelled {', '.join(ONLY_ROWS)}.")
    for row in rows:
        label, phone = (row.get("label") or "").strip(), (row.get("phone") or "").strip()
        ads = (row.get("ads") or "").split() or ADS
        digits = re.sub(r"\D", "", phone)
        if len(digits) == 11 and digits.startswith("1"):
            digits = digits[1:]
        if not label or len(digits) != 10:
            sys.exit(f"Row needs a label and a 10-digit phone number: {row}")
        bad = [a for a in ads if a not in ADS]
        if bad:
            sys.exit(f"Unknown ad {bad} in row '{label}'. Use: {', '.join(ADS)}")
        slug = re.sub(r"[^a-z0-9]+", "-", label.lower()).strip("-")
        if slug in seen:
            sys.exit(f"Two rows share the label '{label}'.")
        seen.add(slug)
        folder = HERE / re.sub(r'[<>:"/\\|?*]+', "", label).strip()  # the folder keeps the label as written, e.g. Yelp
        folder.mkdir(exist_ok=True)  # builds into the folder, replacing only the images it makes
        pretty = f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
        dashed = f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"
        # the ad text, with this platform's number, title and file names
        text = COPY.read_text(encoding="utf-8").replace(MAIN, pretty).replace("585-454-9740", dashed)
        text = text.replace("meta-ad-", f"{slug}-ad-").replace("In `ads/Meta/`", f"In `ads/{folder.name}/`")
        text = re.sub(r"^# .*", f"# 585 Locksmith {label} ads, tracking number {pretty}", text, count=1)
        (folder / f"{slug}-ad-text-{dashed}.md").write_text(text, encoding="utf-8")
        for ad in [a for a in ads if not ONLY or a in ONLY]:
            for fmt in ONLY_FORMATS:
                size = FORMATS[fmt][2]
                jobs.append((ad, fmt, digits, folder / f"{slug}-ad-{ad}-{fmt}-{size}-{dashed}.png"))
        print(f"{label}: {pretty}, {', '.join(ads)}")
    print(f"Rendering {len(jobs)} images...")
    with ThreadPoolExecutor(4) as pool:
        for out in pool.map(render, jobs):
            print("  " + out.relative_to(HERE).as_posix())

if __name__ == "__main__":
    main()
