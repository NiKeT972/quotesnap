"""Synthetic handwritten order notes + ground truth, and "what to write" sheets for real photos.

    python scripts/generate_notes.py synthetic            # 25 images -> data/synthetic_notes/
    python scripts/generate_notes.py synthetic --n 40     # more
    python scripts/generate_notes.py real-sheets          # 15 labelled scripts -> data/real_notes/

Each synthetic note:
  * a dealer's order list (header, 4-12 numbered lines, sometimes a crossed-out line),
  * written in one of 7 open-licence (OFL) handwriting fonts from Google Fonts, downloaded on first run,
  * with dealer-style text: abbreviations, ½ / ¾ fractions, mm sizes, Hindi/Marathi trade words,
    spelling mistakes, and quantities like "10 pcs", "5 nos", "2 dozen", "3 bundle", "30 mtr",
  * then made to look like a phone photo: lined/cream paper, perspective tilt, rotation, shadow, blur,
    sensor noise and JPEG compression.
The ground truth (SKU + quantity in the product's own unit, plus line polygons) is saved next to each image.

Deterministic: a fixed seed gives the same images every time (fonts are fetched once into scripts/.fonts_cache/).
"""
from __future__ import annotations

import argparse
import csv
import math
import random
import sys
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
import yaml
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from app.groundtruth import GTLine, GTNote, GTStruck  # noqa: E402

FONT_CACHE = Path(__file__).resolve().parent / ".fonts_cache"
SYN_DIR = ROOT / "data" / "synthetic_notes"
REAL_DIR = ROOT / "data" / "real_notes"
SEED = 7_2026

# (file name, Google Fonts repo path, relative size, has ½ ¾ glyphs). All SIL Open Font License.
FONTS = [
    ("Caveat.ttf", "ofl/caveat/Caveat%5Bwght%5D.ttf", 1.15, True),
    ("Kalam-Regular.ttf", "ofl/kalam/Kalam-Regular.ttf", 0.95, True),
    ("PatrickHand-Regular.ttf", "ofl/patrickhand/PatrickHand-Regular.ttf", 1.0, True),
    ("IndieFlower-Regular.ttf", "ofl/indieflower/IndieFlower-Regular.ttf", 1.1, True),
    ("ShadowsIntoLight.ttf", "ofl/shadowsintolight/ShadowsIntoLight.ttf", 1.0, True),
    ("ArchitectsDaughter-Regular.ttf", "ofl/architectsdaughter/ArchitectsDaughter-Regular.ttf", 0.85, True),
    ("NanumPenScript-Regular.ttf", "ofl/nanumpenscript/NanumPenScript-Regular.ttf", 1.25, False),
]
FONT_BASE_URL = "https://raw.githubusercontent.com/google/fonts/main/"

DIFFICULTY = {  # per-level knobs
    "easy":   dict(lines=(4, 6),  typo=0.0,  slang=0.05, struck=0.0, tilt=0.03, rot=3,  blur=(0.0, 0.5),
                   noise=3,  jpeg=(85, 92), shadow=0.15, rot90=0.0),
    "medium": dict(lines=(6, 9),  typo=0.10, slang=0.20, struck=0.35, tilt=0.06, rot=6,  blur=(0.4, 1.0),
                   noise=6,  jpeg=(70, 85), shadow=0.30, rot90=0.0),
    "hard":   dict(lines=(8, 12), typo=0.22, slang=0.35, struck=0.70, tilt=0.10, rot=10, blur=(0.9, 1.6),
                   noise=10, jpeg=(45, 65), shadow=0.45, rot90=0.25),
}


# =============================================================================
# Data
# =============================================================================
def load_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def ensure_fonts() -> None:
    """Download the handwriting fonts once (they are not committed to the repo)."""
    FONT_CACHE.mkdir(exist_ok=True)
    for fname, path, _, _ in FONTS:
        dest = FONT_CACHE / fname
        if not dest.exists():
            print(f"  downloading font {fname} ...")
            with urllib.request.urlopen(FONT_BASE_URL + path, timeout=60) as r:
                dest.write_bytes(r.read())


# =============================================================================
# How dealers write things
# =============================================================================
INCH_WRITE = {  # nominal size -> (plain, with ", glyph, word form, mm, trade slang)
    '1/2"': ("1/2", '1/2"', "½", "1/2 inch", "15mm", "half inch"),
    '3/4"': ("3/4", '3/4"', "¾", "3/4 inch", "20mm", "pona inch"),
    '1"': ("1", '1"', '1"', "1 inch", "25mm", "ek inch"),
    '1-1/4"': ("1 1/4", '1-1/4"', "1¼", "1.25 inch", "32mm", "sava inch"),
    '1-1/2"': ("1 1/2", '1-1/2"', "1½", "1.5 inch", "40mm", "dedh inch"),
    '2"': ("2", '2"', '2"', "2 inch", "50mm", "do inch"),
    '2-1/2"': ("2 1/2", '2-1/2"', "2½", "2.5 inch", "65mm", "adhai inch"),
    '3"': ("3", '3"', '3"', "3 inch", "80mm", "teen inch"),
}

SYSTEM = {
    "CPVC": ["CPVC", "cpvc", "Cpvc", "C.P.V.C", "CPVC"],
    "uPVC": ["UPVC", "upvc", "uPVC", "U.P.V.C", "pvc"],
    "SWR": ["SWR", "swr", "S.W.R", "SWR"],
}
PIPE = ["pipe", "pipe", "pipes", "paip"]
PIPE_SLANG = ["nali", "nalli"]

FITTING_WORDS = {
    "elbow 90°": ["elbow", "elbow", "elbo", "L-bow", "elbow 90", "90° elbow"],
    "elbow 45°": ["45 elbow", "elbow 45", "45° bend", "45 elbo"],
    "equal tee": ["tee", "Tee", "T", "tee joint"],
    "coupler": ["coupler", "coupling", "socket", "coupler"],
    "end cap": ["end cap", "cap", "end cap"],
    "union": ["union", "union joint"],
    "male threaded adapter": ["MTA", "M.T.A", "male adaptor", "MTA"],
    "female threaded adapter": ["FTA", "F.T.A", "female adaptor", "FTA"],
    "reducer": ["reducer", "reducer socket", "reducing socket"],
    "reducing tee": ["reducing tee", "red. tee", "reducer tee"],
    "tank connector": ["tank connector", "tank nipple"],
    "brass mta": ["brass MTA", "brass male adaptor"],
    "brass fta": ["brass FTA", "brass female adaptor"],
    "brass elbow": ["brass elbow", "brass elbo"],
    "ball valve": ["ball valve", "ball valve", "B/V", "valve"],
    # SWR fittings
    "bend 87.5°": ["bend", "87.5 bend", "bend"],
    "door bend": ["door bend", "D bend"],
    "single y": ["single Y", "Y", "wye"],
    "single tee": ["single tee", "tee"],
    "p-trap": ["P trap", "P-trap", "trap"],
    "pipe clip": ["clip", "clamp", "pipe clip"],
}
FITTING_SLANG = {"end cap": ["dhakkan", "dhakan"], "coupler": ["jod", "jod"], "tank connector": ["tanki connector"]}

# Words a typo may never touch (they carry the identity of the item)
PROTECTED = {"cpvc", "upvc", "pvc", "swr", "mta", "fta", "sdr", "sch", "tee", "cap", "type", "loft", "brass",
             "male", "female", "door", "single", "reducing", "reducer", "union", "trap", "layer"}


def typo(word: str, rng: random.Random) -> str:
    """One realistic slip: drop a vowel, double a letter, swap two letters, or a phonetic swap."""
    w = word
    if len(w) < 5 or not w.isalpha() or w.lower() in PROTECTED:
        return w
    phonetic = [("ow", "o"), ("er", "ar"), ("ve", "v"), ("le", "el"), ("ent", "ant"), ("ck", "k"), ("ph", "f")]
    kind = rng.choice(["drop", "double", "swap", "phon"])
    i = rng.randint(1, len(w) - 2)
    if kind == "drop":
        vowels = [k for k in range(1, len(w) - 1) if w[k] in "aeiou"]
        if vowels:
            k = rng.choice(vowels)
            return w[:k] + w[k + 1:]
    if kind == "double":
        return w[:i] + w[i] + w[i:]
    if kind == "swap":
        return w[:i] + w[i + 1] + w[i] + w[i + 2:]
    for a, b in phonetic:
        if a in w:
            return w.replace(a, b, 1)
    return w


def size_text(size: str, rng: random.Random, frac_ok: bool, slang: float) -> str:
    if size.endswith("mm"):
        mm = size[:-2]
        return rng.choice([f"{mm}mm", f"{mm} mm", f"{mm}mm", mm])
    plain, quoted, glyph, word, mm, trade = INCH_WRITE[size]
    if rng.random() < slang:
        return rng.choice([trade, mm])
    opts = [plain, plain, quoted, word] + ([glyph] if frac_ok else [])
    return rng.choice(opts)


def pair_size_text(size: str, rng: random.Random, frac_ok: bool, slang: float) -> str:
    big, small = [s.strip() for s in size.split(" x ")]
    sep = rng.choice([" x ", "x", " by ", " X "])
    # same style for both halves keeps it readable
    r = rng.random()
    return f"{size_text(big, random.Random(r), frac_ok, slang)}{sep}{size_text(small, random.Random(r), frac_ok, slang)}"


def item_text(p: dict, rng: random.Random, lvl: dict, frac_ok: bool) -> str:
    """Write the product the way a dealer might, keeping every attribute that identifies the SKU."""
    cat, sub, size, cls = p["category"], p["subcategory"], p["size"], p["pressure_class"]
    sl = lvl["slang"]
    S = lambda: size_text(size, rng, frac_ok, sl)  # noqa: E731

    if cat == "CPVC pipe":
        sdr = cls.replace(" ", rng.choice(["", " ", "-"]))
        sdr = sdr.lower() if rng.random() < 0.4 else sdr
        pipe = rng.choice(PIPE_SLANG if rng.random() < sl else PIPE)
        sysw = rng.choice(SYSTEM["CPVC"])
        return rng.choice([f"{sysw} {pipe} {S()} {sdr}", f"{S()} {sysw} {pipe} {sdr}", f"{sysw} {S()} {sdr} {pipe}"])
    if cat == "uPVC pipe" and sub == "pipe":
        sch = cls.replace(" ", rng.choice(["", " ", "-"]))
        sch = sch.lower() if rng.random() < 0.5 else sch
        pipe = rng.choice(PIPE_SLANG if rng.random() < sl else PIPE)
        sysw = rng.choice(SYSTEM["uPVC"])
        return rng.choice([f"{sysw} {pipe} {S()} {sch}", f"{S()} {sysw} {pipe} {sch}"])
    if cat == "uPVC pipe":  # pressure pipe, class like "6 kgf/cm²"
        kg = cls.split()[0]
        clsw = rng.choice([f"{kg}kg", f"{kg} kg", f"{kg}kgf", f"{kg} kg/cm2"])
        pre = rng.choice(["", "pvc ", "agri ", "pressure "])
        return rng.choice([f"{pre}{S()} pipe {clsw}", f"{pre}pipe {S()} {clsw}"]).strip()
    if cat == "SWR pipe":
        t = cls[-1]
        typ = rng.choice([f"type {t}", f"{t} type", f"typ-{t}", f"({t})"])
        ln = int(float(p["length_m"]))
        lenw = rng.choice([f"{ln}m", f"{ln} mtr", f"{ln}mtr", "10ft" if ln == 3 else "20ft"])
        return rng.choice([f"SWR pipe {S()} {typ} {lenw}", f"swr {S()} {typ} {lenw} pipe"])
    if cat == "Tank":
        litres = size[:-1]
        ltr = rng.choice(["ltr", "L", "lit", "litre", "ltr"])
        tank = rng.choice(["tanki", "taaki"]) if rng.random() < sl else "tank"
        if sub == "loft tank":
            return rng.choice([f"loft {tank} {litres} {ltr}", f"{litres}{ltr} loft {tank}"])
        n = cls[0]
        lay = rng.choice([f"{n} layer", f"{n}-layer", f"{n} lyr"] + (["triple layer"] if n == "3" else []))
        return rng.choice([f"{litres} {ltr} {tank} {lay}", f"{tank} {litres}{ltr} {lay}"])
    if cat == "Solvent cement":
        sysw = rng.choice(SYSTEM[p["description"].split()[0]])
        word = rng.choice(["solvent", "solvent cement", "solution", "gum", "solvent"])
        amount = size.replace(" ml", rng.choice(["ml", " ml"])).replace("1 L", rng.choice(["1 ltr", "1L", "1 litre"]))
        return rng.choice([f"{sysw} {word} {amount}", f"{amount} {sysw} {word}"])

    # ---- fittings and valves
    sys_name = "SWR" if cat == "SWR fitting" else p["description"].split()[0]  # CPVC / uPVC
    sysw = rng.choice(SYSTEM[sys_name])
    words = FITTING_WORDS[sub]
    if sub in FITTING_SLANG and rng.random() < sl * 1.5:
        words = FITTING_SLANG[sub]
    word = rng.choice(words)
    sz = pair_size_text(size, rng, frac_ok, sl) if " x " in size else S()
    return rng.choice([f"{sysw} {word} {sz}", f"{sz} {sysw} {word}", f"{sysw} {sz} {word}"])


def bundle_size(p: dict, units: dict) -> int | None:
    if p["category"] not in ("CPVC pipe", "uPVC pipe") or p["subcategory"] != "pipe" or not p["size_mm"]:
        return None
    for row in units["bundle_lengths"]:
        if int(p["size_mm"]) <= row["max_size_mm"]:
            return row["lengths"]
    return None


def quantity(p: dict, rng: random.Random, units: dict) -> tuple[str, int]:
    """(as written, quantity in the product's unit)."""
    cat = p["category"]
    if p["unit"] == "length":
        n = rng.choice([2, 3, 4, 5, 6, 8, 10, 10, 12, 15, 20, 20, 25, 30, 40, 50])
        b = bundle_size(p, units)
        r = rng.random()
        if b and n % b == 0 and r < 0.3:
            k = n // b
            return f"{k} {rng.choice(['bundle', 'bundles', 'bndl', 'bdl'] if k > 1 else ['bundle', 'bndl'])}", n
        if r < 0.45 and p["length_m"]:
            m = int(n * float(p["length_m"]))
            return f"{m} {rng.choice(['mtr', 'mtrs', 'meter', 'm'])}", n
        return rng.choice([f"{n} len", f"{n} lengths", f"{n} pipes", f"{n} nos", f"{n} pcs", f"{n} Nos."]), n
    if cat == "Tank":
        n = rng.choice([1, 1, 2, 2, 3, 4, 5, 6, 10])
    elif cat == "Solvent cement":
        n = rng.choice([2, 4, 5, 6, 10, 12, 24])
    elif cat == "Valve":
        n = rng.choice([2, 4, 5, 6, 10, 12, 20, 24])
    else:
        n = rng.choice([5, 10, 12, 15, 20, 24, 25, 30, 36, 40, 50, 60, 75, 100, 120, 150, 200])
    if n % 12 == 0 and rng.random() < 0.45:
        return f"{n // 12} {rng.choice(['dozen', 'dz', 'doz', 'dozen'])}", n
    return rng.choice([f"{n} pcs", f"{n} nos", f"{n} no", f"{n} pc", f"{n} Nos.", f"qty {n}", f"{n} nag"]), n


def apply_typos(text: str, rng: random.Random, p_typo: float) -> str:
    return " ".join(typo(w, rng) if rng.random() < p_typo else w for w in text.split(" "))


def styled_case(text: str, rng: random.Random) -> str:
    r = rng.random()
    if r < 0.15:
        return text.upper()
    if r < 0.35:
        return text[:1].upper() + text[1:]
    return text


# =============================================================================
# Building one note
# =============================================================================
@dataclass
class Line:
    text: str
    item: str = ""
    qty_written: str = ""
    sku: str | None = None
    quantity: int = 0
    unit: str = "piece"
    kind: str = "item"  # item | struck | header | footer
    poly: list = field(default_factory=list)


def pick_products(products: list[dict], n: int, rng: random.Random) -> list[dict]:
    """Weighted towards what dealers order most: fittings and pipes."""
    weight = {"CPVC fitting": 5, "uPVC fitting": 4, "CPVC pipe": 3, "uPVC pipe": 3, "SWR pipe": 1.5,
              "SWR fitting": 1.5, "Valve": 1.5, "Tank": 1, "Solvent cement": 1.5}
    chosen: dict[str, dict] = {}
    while len(chosen) < n:
        p = rng.choices(products, weights=[weight[x["category"]] for x in products])[0]
        chosen.setdefault(p["sku"], p)
    return list(chosen.values())


def compose(products, dealers, units, rng: random.Random, level: str, frac_ok: bool) -> tuple[list[Line], dict]:
    lvl = DIFFICULTY[level]
    dealer = rng.choice(dealers)
    lines: list[Line] = []
    # header
    title = rng.choice(["ORDER", "Order list", "Material required", "Order", "Requirement"])
    lines.append(Line(title, kind="header"))
    if rng.random() < 0.7:
        lines.append(Line(rng.choice(["To, Aqualine Industries", "To Aqualine", "To: Aqualine Ind."]), kind="header"))
    dealer_written = dealer["name"] if rng.random() < 0.7 else dealer["name"].split()[0] + " " + dealer["name"].split()[-1]
    lines.append(Line(f"{rng.choice(['From', 'From:', 'Party:', ''])} {dealer_written}, {dealer['city']}".strip(),
                      kind="header"))
    lines.append(Line(f"Date {rng.randint(1, 28)}/{rng.randint(1, 12)}/{rng.choice(['26', '2026'])}", kind="header"))

    numbering = rng.choice(["{i}.", "{i})", "({i})", "-", ""])
    n_items = rng.randint(*lvl["lines"])
    items = pick_products(products, n_items + 1, rng)
    struck_at = rng.randint(1, n_items - 1) if rng.random() < lvl["struck"] else -1
    i = 0
    for k, p in enumerate(items[:n_items]):
        if k == struck_at:  # a crossed-out line, numbered like the others
            sp = items[-1]
            q, _ = quantity(sp, rng, units)
            t = styled_case(f"{item_text(sp, rng, lvl, frac_ok)} - {q}", rng)
            lines.append(Line(t, kind="struck"))
        i += 1
        it = styled_case(apply_typos(item_text(p, rng, lvl, frac_ok), rng, lvl["typo"]), rng)
        qw, qn = quantity(p, rng, units)
        sep = rng.choice([" - ", " -- ", "  ", " = ", " : ", " - "])
        num = numbering.format(i=i)
        body = f"{qw}  {it}" if rng.random() < 0.12 else f"{it}{sep}{qw}"
        lines.append(Line(f"{num} {body}".strip(), item=it, qty_written=qw, sku=p["sku"], quantity=qn,
                          unit=p["unit"]))
    if rng.random() < 0.5:
        lines.append(Line(rng.choice(["Pls send rate", "Send quotation pls", "Thanks", "Urgent", "Pls quote best rate"]),
                          kind="footer"))
    return lines, dealer | {"written": dealer_written}


# =============================================================================
# Rendering
# =============================================================================
INKS = [(22, 38, 140), (18, 30, 95), (25, 25, 30), (40, 40, 48), (20, 55, 160)]


def paper(w: int, h: int, rng: random.Random) -> tuple[Image.Image, int | None, int]:
    """Blank page: white / cream / lined. Returns (image, line spacing if lined, left margin)."""
    base = rng.choice([(250, 250, 247), (246, 240, 222), (244, 244, 238), (252, 252, 252)])
    img = Image.new("RGB", (w, h), base)
    d = ImageDraw.Draw(img)
    margin = rng.randint(90, 140)
    spacing = None
    if rng.random() < 0.55:
        spacing = rng.randint(62, 74)
        for y in range(rng.randint(150, 200), h - 40, spacing):
            d.line([(0, y), (w, y)], fill=(170, 195, 225), width=2)
        d.line([(margin - 20, 0), (margin - 20, h)], fill=(225, 140, 140), width=2)
    # fibre noise
    arr = np.asarray(img).astype(np.int16)
    arr += np.random.default_rng(rng.randint(0, 2**31)).normal(0, 2.5, arr.shape).astype(np.int16)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)), spacing, margin


def render_line(text: str, font: ImageFont.FreeTypeFont, ink, rng: random.Random, jitter: float) -> Image.Image:
    """Draw word by word with small baseline/spacing wobble, then a slight slant. Returns an RGBA tile."""
    words = text.split(" ")
    size = font.size
    tile = Image.new("RGBA", (int(len(text) * size * 0.75) + 80, int(size * 2.2)), (0, 0, 0, 0))
    d = ImageDraw.Draw(tile)
    x, y0 = 20, int(size * 0.5)
    for w in words:
        if w:
            dy = rng.uniform(-jitter, jitter) * size * 0.06
            d.text((x, y0 + dy), w, font=font, fill=ink + (rng.randint(215, 255),))
            x += d.textlength(w, font=font)
        x += d.textlength(" ", font=font) * rng.uniform(0.8, 1.5)
    bbox = tile.getbbox() or (0, 0, 1, 1)
    tile = tile.crop((max(0, bbox[0] - 6), max(0, bbox[1] - 6), bbox[2] + 6, bbox[3] + 6))
    tile = tile.rotate(rng.uniform(-1.2, 1.2) * jitter, resample=Image.Resampling.BICUBIC, expand=True)
    return tile.filter(ImageFilter.GaussianBlur(0.35))


def strike(tile: Image.Image, ink, rng: random.Random) -> Image.Image:
    """Cross out a line: one or two strokes, sometimes a scribble."""
    t = tile.copy()
    d = ImageDraw.Draw(t)
    w, h = t.size
    for _ in range(rng.choice([1, 1, 2])):
        y1, y2 = h * rng.uniform(0.4, 0.6), h * rng.uniform(0.4, 0.6)
        d.line([(4, y1), (w - 4, y2)], fill=ink + (255,), width=rng.randint(3, 5))
    if rng.random() < 0.3:
        pts = [(x, h * (0.35 if k % 2 else 0.65)) for k, x in enumerate(range(6, w - 6, 18))]
        d.line(pts, fill=ink + (255,), width=3)
    return t


def render_page(lines: list[Line], font_path: Path, rel: float, rng: random.Random, level: str):
    W, H = 1240, 1754  # A4 at 150 dpi
    page, spacing, margin = paper(W, H, rng)
    ink = rng.choice(INKS)
    size = int(rng.randint(46, 56) * rel)
    jitter = {"easy": 0.6, "medium": 1.0, "hard": 1.5}[level]
    y = rng.randint(110, 160)
    step = spacing or int(size * 1.55)
    last_header = max(k for k, ln in enumerate(lines) if ln.kind == "header")
    for k, ln in enumerate(lines):
        font = ImageFont.truetype(str(font_path), size + (6 if ln.kind == "header" and ln is lines[0] else 0))
        tile = render_line(ln.text, font, ink, rng, jitter)
        # shrink long lines so they fit
        max_w = W - margin - 50
        if tile.width > max_w:
            s = max_w / tile.width
            tile = tile.resize((int(tile.width * s), int(tile.height * s)), Image.Resampling.LANCZOS)
        if ln.kind == "struck":
            tile = strike(tile, ink, rng)
        x = margin + rng.randint(0, 25) + (40 if ln.kind not in ("header",) and rng.random() < 0.3 else 0)
        top = int(y - tile.height * 0.72) if spacing else y
        page.paste(tile, (x, top), tile)
        ln.poly = [(x, top), (x + tile.width, top), (x + tile.width, top + tile.height), (x, top + tile.height)]
        y += step + (step // 2 if k == last_header else 0)  # small gap after the header block
        if y > H - 120:
            raise ValueError("note too long for the page")
    return page


# =============================================================================
# Photo effects
# =============================================================================
def photo_effects(page: Image.Image, lines: list[Line], rng: random.Random, level: str):
    lvl = DIFFICULTY[level]
    nrng = np.random.default_rng(rng.randint(0, 2**31))
    src = cv2.cvtColor(np.asarray(page), cv2.COLOR_RGB2BGR)
    h, w = src.shape[:2]

    # background (table / bedsheet colours) bigger than the page
    pad = int(0.12 * max(w, h))
    BW, BH = w + 2 * pad, h + 2 * pad
    bg_col = np.array(rng.choice([(70, 95, 130), (60, 70, 80), (120, 140, 160), (40, 60, 90), (150, 160, 170)]))
    bg = (np.ones((BH, BW, 3)) * bg_col + nrng.normal(0, 8, (BH, BW, 3))).clip(0, 255).astype(np.uint8)
    bg = cv2.GaussianBlur(bg, (0, 0), 3)

    # perspective: move each corner randomly, plus an overall rotation
    t = lvl["tilt"]
    corners = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    jit = np.float32([[rng.uniform(-t, t) * w, rng.uniform(-t, t) * h] for _ in range(4)])
    ang = math.radians(rng.uniform(-lvl["rot"], lvl["rot"]))
    c, s = math.cos(ang), math.sin(ang)
    centre = np.float32([w / 2, h / 2])
    dst = []
    for p, j in zip(corners, jit):
        q = p + j - centre
        dst.append([c * q[0] - s * q[1] + BW / 2, s * q[0] + c * q[1] + BH / 2])
    dst = np.float32(dst)
    M = cv2.getPerspectiveTransform(corners, dst)
    warped = cv2.warpPerspective(src, M, (BW, BH), borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
    mask = cv2.warpPerspective(np.full((h, w), 255, np.uint8), M, (BW, BH))
    out = np.where(mask[..., None] > 0, warped, bg)

    # transform the line polygons with the same matrix
    for ln in lines:
        if ln.poly:
            pts = cv2.perspectiveTransform(np.float32([ln.poly]), M)[0]
            ln.poly = [(float(x), float(y)) for x, y in pts]

    # uneven lighting: linear gradient + soft shadow blob (e.g. the phone's shadow)
    out = out.astype(np.float32)
    yy, xx = np.mgrid[0:BH, 0:BW].astype(np.float32)
    gdir = rng.uniform(0, 2 * math.pi)
    grad = (xx * math.cos(gdir) + yy * math.sin(gdir))
    grad = (grad - grad.min()) / (grad.max() - grad.min() + 1e-6)
    out *= (1 - lvl["shadow"] * 0.6 * grad)[..., None]
    if rng.random() < 0.6:
        cx, cy = rng.uniform(0.2, 0.8) * BW, rng.uniform(0.2, 0.8) * BH
        r = rng.uniform(0.25, 0.5) * max(BW, BH)
        blob = np.exp(-(((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * r * r)))
        out *= (1 - lvl["shadow"] * blob)[..., None]
    # warm/cool tint and brightness
    out *= np.array([rng.uniform(0.9, 1.0), rng.uniform(0.95, 1.02), rng.uniform(1.0, 1.08)])[None, None, :]
    out = out * rng.uniform(0.85, 1.1) + rng.uniform(-10, 10)

    # focus blur, sometimes slight motion blur on hard notes
    sigma = rng.uniform(*lvl["blur"])
    if sigma > 0.05:
        out = cv2.GaussianBlur(out, (0, 0), sigma)
    if level == "hard" and rng.random() < 0.4:
        k = np.zeros((9, 9), np.float32)
        k[4, :] = 1.0  # a short streak, rotated to a random direction
        k = cv2.warpAffine(k, cv2.getRotationMatrix2D((4, 4), rng.uniform(0, 180), 1.0), (9, 9))
        out = cv2.filter2D(out, -1, k / k.sum())
    out = out + nrng.normal(0, lvl["noise"], out.shape)
    out = np.clip(out, 0, 255).astype(np.uint8)

    # optional 90/180/270 degree turn (photo taken sideways): ingest must fix it
    turns = 0
    if rng.random() < lvl["rot90"]:
        turns = rng.choice([1, 2, 3])
        for _ in range(turns):
            Hh, Ww = out.shape[:2]
            out = cv2.rotate(out, cv2.ROTATE_90_CLOCKWISE)
            for ln in lines:  # (x, y) -> (H-1-y, x) for a clockwise turn
                ln.poly = [(Hh - 1 - y, x) for x, y in ln.poly]

    # phone-like resolution, then JPEG
    long_side = rng.randint(1280, 1600)
    scale = long_side / max(out.shape[:2])
    out = cv2.resize(out, (int(out.shape[1] * scale), int(out.shape[0] * scale)), interpolation=cv2.INTER_AREA)
    for ln in lines:
        ln.poly = [(int(round(x * scale)), int(round(y * scale))) for x, y in ln.poly]
    q = rng.randint(*lvl["jpeg"])
    ok, buf = cv2.imencode(".jpg", out, [cv2.IMWRITE_JPEG_QUALITY, q])
    assert ok
    effects = {"tilt": round(t, 3), "rotation_deg": round(math.degrees(ang), 1), "quarter_turns": turns,
               "blur_sigma": round(sigma, 2), "noise": lvl["noise"], "jpeg_quality": q,
               "shadow": lvl["shadow"]}
    return buf.tobytes(), effects


# =============================================================================
# Commands
# =============================================================================
def level_for(i: int, n: int) -> str:
    """Roughly 1/3 easy, 1/3 medium, 1/3 hard."""
    return "easy" if i < n * 0.32 else "medium" if i < n * 0.68 else "hard"


def cmd_synthetic(n: int, out_dir: Path, seed: int) -> None:
    ensure_fonts()
    products = load_csv(ROOT / "data" / "products.csv")
    dealers = load_csv(ROOT / "data" / "dealers.csv")
    units = yaml.safe_load((ROOT / "config" / "units.yaml").read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in list(out_dir.glob("syn_*.jpg")) + list(out_dir.glob("syn_*.json")):
        old.unlink()
    for i in range(n):
        rng = random.Random(seed * 1000 + i)
        level = level_for(i, n)
        fname, _, rel, frac_ok = FONTS[i % len(FONTS)]
        lines, dealer = compose(products, dealers, units, rng, level, frac_ok)
        page = render_page(lines, FONT_CACHE / fname, rel, rng, level)
        jpg, effects = photo_effects(page, lines, rng, level)
        nid = f"syn_{i + 1:03d}"
        (out_dir / f"{nid}.jpg").write_bytes(jpg)
        GTNote(
            id=nid, image=f"{nid}.jpg", source="synthetic", difficulty=level,
            dealer_code=dealer["dealer_code"], dealer_name_written=dealer["written"],
            font=fname.rsplit(".", 1)[0], effects=effects,
            lines=[GTLine(sku=ln.sku, quantity=ln.quantity, unit=ln.unit, text=ln.text, item_text=ln.item,
                          qty_written=ln.qty_written, polygon=ln.poly) for ln in lines if ln.kind == "item"],
            struck_lines=[GTStruck(text=ln.text, polygon=ln.poly) for ln in lines if ln.kind == "struck"],
        ).save(out_dir / f"{nid}.json")
        n_items = sum(ln.kind == "item" for ln in lines)
        print(f"  {nid}  {level:<6}  {fname:<32} {n_items:>2} lines  {len(jpg) // 1024:>4} KB")
    print(f"Wrote {n} notes -> {out_dir.relative_to(ROOT)}")


def cmd_real_sheets(n: int, out_dir: Path, seed: int) -> None:
    """Pre-labelled 'what to write' scripts: copy each by hand, photograph it, save as real_XXX.jpg."""
    products = load_csv(ROOT / "data" / "products.csv")
    dealers = load_csv(ROOT / "data" / "dealers.csv")
    units = yaml.safe_load((ROOT / "config" / "units.yaml").read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)
    md = ["# Real handwritten notes: what to write", "",
          "Write each note by hand on paper (any pen, any paper), **in your own handwriting**.",
          "Copy the lines below; small changes in spelling are fine, they make the test more realistic.",
          "If you change an item or a quantity, edit the matching `real_XXX.json` so it stays correct.",
          "Photograph each note with your phone and save it here as `real_001.jpg`, `real_002.jpg`, ...",
          "(The photos are git-ignored: they stay on your machine and are never pushed.)", ""]
    for i in range(n):
        rng = random.Random(seed * 7000 + i)
        level = ["easy", "medium", "hard"][i % 3]
        lvl = dict(DIFFICULTY[level], lines=(5, 8), struck=0.3 if level != "easy" else 0.0)
        DIFFICULTY["_real"] = lvl
        lines, dealer = compose(products, dealers, units, rng, "_real", True)
        nid = f"real_{i + 1:03d}"
        GTNote(
            id=nid, image=f"{nid}.jpg", source="real", difficulty="real", dealer_code=dealer["dealer_code"],
            dealer_name_written=dealer["written"],
            lines=[GTLine(sku=ln.sku, quantity=ln.quantity, unit=ln.unit, text=ln.text, item_text=ln.item,
                          qty_written=ln.qty_written) for ln in lines if ln.kind == "item"],
            struck_lines=[GTStruck(text=ln.text) for ln in lines if ln.kind == "struck"],
            notes="Pre-filled from the 'what to write' script. Edit if what you wrote differs.",
        ).save(out_dir / f"{nid}.json")
        md += [f"## {nid}", "", "```"] + [
            ("~~ " + ln.text + " ~~   <- write it, then cross it out" if ln.kind == "struck" else ln.text)
            for ln in lines] + ["```", ""]
    DIFFICULTY.pop("_real", None)
    (out_dir / "WHAT_TO_WRITE.md").write_text("\n".join(md), encoding="utf-8")
    print(f"Wrote {n} labelled scripts + WHAT_TO_WRITE.md -> {out_dir.relative_to(ROOT)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("synthetic", help="generate synthetic note images + ground truth")
    a.add_argument("--n", type=int, default=25)
    a.add_argument("--seed", type=int, default=SEED)
    a.add_argument("--out", type=Path, default=SYN_DIR)
    b = sub.add_parser("real-sheets", help="pre-labelled scripts for real handwritten photos")
    b.add_argument("--n", type=int, default=15)
    b.add_argument("--seed", type=int, default=SEED)
    b.add_argument("--out", type=Path, default=REAL_DIR)
    args = ap.parse_args()
    if args.cmd == "synthetic":
        cmd_synthetic(args.n, args.out, args.seed)
    else:
        cmd_real_sheets(args.n, args.out, args.seed)


if __name__ == "__main__":
    main()
