"""Build the Meta ads again with a tracking number in place of the main line, one set per row of numbers.csv.

Run from anywhere:  python build-ads.py
Needs Microsoft Edge (or Chrome), Python with Pillow, and an internet connection for the fonts.

For every row it writes a folder named after the label (Yelp, Google...), holding each chosen ad in three sizes
(square 1080 x 1080, portrait 1080 x 1350, story 1080 x 1920) with the tracking number on the image,
and ad-text.md: the ad text with the same number in place of (585) 454-9740.
"""
import csv, re, shutil, subprocess, sys, tempfile, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "585-meta-ad.html"
COPY = HERE.parent / "585-meta-ads-copy.md"
MAIN = "(585) 454-9740"
ADS = ["lockout", "rekey", "smart-lock", "landlords"]
FORMATS = {"square": (540, 540, "1080x1080"), "portrait": (540, 675, "1080x1350"), "story": (540, 960, "1080x1920")}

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

def main():
    lines = [l for l in (HERE / "numbers.csv").read_text(encoding="utf-8").splitlines() if l.strip() and not l.lstrip().startswith("#")]
    rows = list(csv.DictReader(lines))
    if not rows:
        sys.exit("numbers.csv has no rows yet: add one line per tracking number under the header.")
    jobs, seen = [], set()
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
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir()
        pretty = f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
        text = COPY.read_text(encoding="utf-8").replace(MAIN, pretty)
        (folder / "ad-text.md").write_text(f"<!-- Tracking set: {label}, {pretty} -->\n" + text, encoding="utf-8")
        for ad in ads:
            for fmt, (_, _, size) in FORMATS.items():
                jobs.append((ad, fmt, digits, folder / f"585-{slug}-ad-{ad}-{fmt}-{size}.png"))
        print(f"{label}: {pretty}, {', '.join(ads)}")
    print(f"Rendering {len(jobs)} images...")
    with ThreadPoolExecutor(4) as pool:
        for out in pool.map(render, jobs):
            print("  " + out.relative_to(HERE).as_posix())

if __name__ == "__main__":
    main()
