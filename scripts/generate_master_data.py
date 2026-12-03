"""Generate the fictional product master and dealer master for Aqualine Industries.

Outputs (deterministic: the same seed always gives the same files):
    data/products.csv  ~250 SKUs: pipes, fittings, valves, tanks, solvent cement
    data/dealers.csv   50 fictional dealers with SAMPLE GSTINs (correct format + checksum, not real)

Run:  python scripts/generate_master_data.py

All prices are invented. HSN codes and GST rates follow the Indian GST tariff headings for
plastic pipes/fittings, plastic tanks, valves and adhesives (see data/README.md for the source note).
"""
from __future__ import annotations

import csv
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SEED = 20261203

# ---------------------------------------------------------------------------
# Size tables. Nominal inch size -> nominal mm used in the Indian trade for that system.
# CPVC (copper tube size) and uPVC plumbing (schedule) share the same nominal mapping below.
# ---------------------------------------------------------------------------
INCH_SIZES = ['1/2"', '3/4"', '1"', '1-1/4"', '1-1/2"', '2"']
INCH_TO_MM = {'1/2"': 15, '3/4"': 20, '1"': 25, '1-1/4"': 32, '1-1/2"': 40, '2"': 50,
              '2-1/2"': 65, '3"': 80, '4"': 100}
# Rough size factor used to scale prices (bigger size -> higher price)
INCH_FACTOR = {'1/2"': 1.0, '3/4"': 1.5, '1"': 2.3, '1-1/4"': 3.4, '1-1/2"': 4.6, '2"': 7.0,
               '2-1/2"': 10.5, '3"': 14.0, '4"': 22.0}

# Ways dealers write each inch size (used to build aliases)
INCH_SPELLINGS = {
    '1/2"': ["1/2", "½", "half inch", "15mm"],
    '3/4"': ["3/4", "¾", "pona inch", "20mm"],
    '1"': ["1", "1 inch", "one inch", "25mm"],
    '1-1/4"': ["1 1/4", "1¼", "sava inch", "32mm"],
    '1-1/2"': ["1 1/2", "1½", "dedh inch", "40mm"],
    '2"': ["2", "2 inch", "do inch", "50mm"],
}

# HSN codes (8-digit) and GST rates. 18% applies to all of these headings (see data/README.md).
HSN = {
    "pipe": "39172390",      # tubes, pipes and hoses, rigid, of other plastics (PVC/CPVC)
    "fitting": "39174000",   # fittings of plastics for tubes and pipes
    "valve": "84818090",     # taps, cocks, valves - other
    "tank": "39251000",      # reservoirs, tanks, vats, capacity > 300 litres, of plastics
    "tank_small": "39249090",  # other household articles of plastics (tanks <= 300 L)
    "cement": "35069999",    # prepared glues and adhesives - other
}
GST = 18


def _price(base: float, factor: float) -> float:
    """List price rounded to a realistic retail figure (nearest 0.50 below 100, nearest 1 above)."""
    p = base * factor
    return round(p * 2) / 2 if p < 100 else float(round(p))


def _cost(list_price: float, rng: random.Random) -> float:
    """Fictional cost to company: 58-68% of list, so a big discount can break the margin floor."""
    return round(list_price * rng.uniform(0.58, 0.68), 2)


def build_products(rng: random.Random) -> list[dict]:
    rows: list[dict] = []

    def add(sku, desc, category, sub, size, size_mm, pclass, length, unit, price, hsn, aliases):
        rows.append({
            "sku": sku, "description": desc, "category": category, "subcategory": sub,
            "size": size, "size_mm": size_mm, "pressure_class": pclass, "length_m": length,
            "unit": unit, "list_price": price, "cost_price": _cost(price, rng),
            "hsn_code": hsn, "gst_rate": GST,
            "aliases": "|".join(dict.fromkeys(a.strip() for a in aliases if a.strip())),
        })

    # ---- CPVC pipes: SDR 11 and SDR 13.5, 3 m lengths --------------------
    for sdr, mult in (("SDR 11", 1.0), ("SDR 13.5", 0.85)):
        tag = sdr.replace(" ", "").replace(".", "")
        for s in INCH_SIZES:
            sp = INCH_SPELLINGS[s]
            add(f"CP-PIPE-{tag}-{INCH_TO_MM[s]}", f"CPVC Pipe {s} {sdr}, 3 m", "CPVC pipe", "pipe",
                s, INCH_TO_MM[s], sdr, 3, "length", _price(145 * mult, INCH_FACTOR[s]), HSN["pipe"],
                [f"cpvc pipe {sp[0]}", f"pipe {sp[1]} inch {sdr.lower().replace(' ', '')}",
                 f"cpvc {sp[0]} {sdr.lower()}", f"{sp[0]} cpvc nali", f"{sp[3]} cpvc pipe",
                 f"{sp[2]} cpvc pipe"])

    # ---- uPVC plumbing pipes: Schedule 40 / 80, 6 m ------------------------
    for sch, mult in (("SCH 40", 1.0), ("SCH 80", 1.35)):
        tag = sch.replace(" ", "")
        for s in INCH_SIZES + ['2-1/2"', '3"']:
            sp = INCH_SPELLINGS.get(s, [s.rstrip('"')] * 4)
            add(f"UP-PIPE-{tag}-{INCH_TO_MM[s]}", f"uPVC Pipe {s} {sch}, 6 m", "uPVC pipe", "pipe",
                s, INCH_TO_MM[s], sch, 6, "length", _price(170 * mult, INCH_FACTOR[s]), HSN["pipe"],
                [f"upvc pipe {sp[0]}", f"upvc {sp[0]} {sch.lower()}", f"pvc pipe {sp[0]} inch",
                 f"{sp[0]} upvc nali", f"{sp[1]} pvc pipe"])

    # ---- uPVC pressure (agri / column) pipes by kgf/cm2 class, 6 m ---------
    for cls, mult in (("4 kgf", 0.75), ("6 kgf", 1.0), ("10 kgf", 1.45)):
        for mm in (63, 75, 90, 110, 140, 160):
            add(f"UP-PRS-{cls.split()[0]}K-{mm}", f"uPVC Pressure Pipe {mm}mm {cls}/cm², 6 m", "uPVC pipe",
                "pressure pipe", f"{mm}mm", mm, f"{cls}/cm²", 6, "length",
                _price(3.5 * mult, mm * mm / 28), HSN["pipe"],
                [f"{mm}mm pipe {cls}", f"{mm} mm {cls.replace(' ', '')} pipe", f"agri pipe {mm}",
                 f"{mm}mm nali {cls.split()[0]}kg"])

    # ---- SWR drainage pipes: Type A / Type B, 3 m and 6 m -----------------
    for typ, mult in (("Type A", 1.0), ("Type B", 1.3)):
        for mm in (75, 110, 160):
            for length in (3, 6):
                add(f"SWR-PIPE-{typ[-1]}-{mm}-{length}M", f"SWR Pipe {mm}mm {typ}, {length} m", "SWR pipe",
                    "pipe", f"{mm}mm", mm, typ, length, "length",
                    _price(1.1 * mult * length, mm * mm / 40), HSN["pipe"],
                    [f"swr pipe {mm}", f"{mm}mm swr {typ.lower()}", f"drainage pipe {mm} {length}m",
                     f"{mm} swr {length} mtr", f"{round(mm / 25)} inch swr"])

    # ---- CPVC and uPVC fittings ------------------------------------------
    fittings = [
        # code, name, base price, extra aliases (generic, no size)
        ("ELB90", "Elbow 90°", 11, ["elbow", "L-bow", "elbo", "L", "90 bend"]),
        ("ELB45", "Elbow 45°", 12, ["45 elbow", "45 bend", "half elbow"]),
        ("TEE", "Equal Tee", 14, ["tee", "T", "tea", "tee joint"]),
        ("CPL", "Coupler", 8, ["coupler", "coupling", "socket", "jod"]),
        ("CAP", "End Cap", 7, ["end cap", "cap", "dhakkan", "dhakan"]),
        ("UNI", "Union", 46, ["union", "union joint"]),
        ("MTA", "Male Threaded Adapter", 15, ["MTA", "male adapter", "male thread"]),
        ("FTA", "Female Threaded Adapter", 17, ["FTA", "female adapter", "female thread"]),
    ]
    for sys_code, sys_name, cat, mult in (("CP", "CPVC", "CPVC fitting", 1.0), ("UP", "uPVC", "uPVC fitting", 0.8)):
        for code, name, base, generic in fittings:
            for s in INCH_SIZES:
                sp = INCH_SPELLINGS[s]
                al = [f"{sys_name.lower()} {g} {sp[0]}" for g in generic[:2]]
                al += [f"{sp[0]} {g}" for g in generic]  # every trade word with the plain size
                al += [f"{sp[1]} {generic[-1]}", f"{sp[3]} {generic[0]}", f"{sp[2]} {generic[0]}"]
                add(f"{sys_code}-{code}-{INCH_TO_MM[s]}", f"{sys_name} {name} {s}", cat, name.lower(),
                    s, INCH_TO_MM[s], "", "", "piece", _price(base * mult, INCH_FACTOR[s]), HSN["fitting"], al)

    # ---- CPVC reducers / reducing tees (common pairs) ----------------------
    for big, small in (('3/4"', '1/2"'), ('1"', '1/2"'), ('1"', '3/4"'), ('1-1/4"', '1"'),
                       ('1-1/2"', '1-1/4"'), ('2"', '1-1/2"')):
        b, s_ = INCH_SPELLINGS[big][0], INCH_SPELLINGS[small][0]
        tag = f"{INCH_TO_MM[big]}X{INCH_TO_MM[small]}"
        add(f"CP-RED-{tag}", f"CPVC Reducer Coupler {big} x {small}", "CPVC fitting", "reducer",
            f"{big} x {small}", INCH_TO_MM[big], "", "", "piece", _price(12, INCH_FACTOR[big]), HSN["fitting"],
            [f"reducer {b} x {s_}", f"{b}x{s_} reducer", f"reducing socket {b} {s_}", f"{b} by {s_} reducer"])
        add(f"CP-RTEE-{tag}", f"CPVC Reducing Tee {big} x {small}", "CPVC fitting", "reducing tee",
            f"{big} x {small}", INCH_TO_MM[big], "", "", "piece", _price(17, INCH_FACTOR[big]), HSN["fitting"],
            [f"reducing tee {b} x {s_}", f"{b}x{s_} tee", f"{b} by {s_} tee"])

    # ---- uPVC reducers and tank connectors ----------------------------------
    for big, small in (('3/4"', '1/2"'), ('1"', '1/2"'), ('1"', '3/4"'), ('1-1/4"', '1"'),
                       ('1-1/2"', '1-1/4"'), ('2"', '1-1/2"')):
        b, s_ = INCH_SPELLINGS[big][0], INCH_SPELLINGS[small][0]
        add(f"UP-RED-{INCH_TO_MM[big]}X{INCH_TO_MM[small]}", f"uPVC Reducer Socket {big} x {small}", "uPVC fitting",
            "reducer", f"{big} x {small}", INCH_TO_MM[big], "", "", "piece", _price(9.5, INCH_FACTOR[big]),
            HSN["fitting"], [f"upvc reducer {b} x {s_}", f"pvc {b}x{s_} reducer", f"{b} by {s_} socket"])
    for s in INCH_SIZES:
        sp = INCH_SPELLINGS[s]
        add(f"UP-TCON-{INCH_TO_MM[s]}", f"uPVC Tank Connector {s}", "uPVC fitting", "tank connector", s,
            INCH_TO_MM[s], "", "", "piece", _price(34, INCH_FACTOR[s] ** 0.8), HSN["fitting"],
            [f"tank connector {sp[0]}", f"{sp[1]} tank nipple", f"{sp[0]} tanki connector", f"{sp[3]} tank connector"])

    # ---- Brass-insert transition fittings (CPVC) ---------------------------
    for code, name, base, al in (("BMTA", "Brass MTA", 62, ["brass mta", "brass male adapter"]),
                                 ("BFTA", "Brass FTA", 68, ["brass fta", "brass female adapter"]),
                                 ("BELB", "Brass Elbow", 74, ["brass elbow", "brass L"])):
        for s in INCH_SIZES[:3]:
            sp = INCH_SPELLINGS[s]
            add(f"CP-{code}-{INCH_TO_MM[s]}", f"CPVC {name} {s}", "CPVC fitting", name.lower(), s,
                INCH_TO_MM[s], "", "", "piece", _price(base, INCH_FACTOR[s] ** 0.7), HSN["fitting"],
                [f"{a} {sp[0]}" for a in al] + [f"{sp[1]} {al[0]}"])

    # ---- Valves -----------------------------------------------------------
    for sys_code, sys_name, mult in (("CP", "CPVC", 1.0), ("UP", "uPVC", 0.85)):
        for s in INCH_SIZES:
            sp = INCH_SPELLINGS[s]
            add(f"{sys_code}-BV-{INCH_TO_MM[s]}", f"{sys_name} Ball Valve {s}", "Valve", "ball valve", s,
                INCH_TO_MM[s], "", "", "piece", _price(95 * mult, INCH_FACTOR[s] ** 0.9), HSN["valve"],
                [f"{sys_name.lower()} ball valve {sp[0]}", f"ball valve {sp[1]}", f"{sp[0]} valve",
                 f"{sp[3]} ball valve", f"{sp[2]} valve"])

    # ---- SWR fittings -----------------------------------------------------
    for code, name, base, al in (("BEND", "Bend 87.5°", 38, ["swr bend", "swr elbow"]),
                                 ("DBEND", "Door Bend", 64, ["door bend", "bend with door"]),
                                 ("SY", "Single Y", 72, ["single y", "Y joint", "wye"]),
                                 ("STEE", "Single Tee", 66, ["swr tee", "single tee"]),
                                 ("PTRAP", "P-Trap", 98, ["p trap", "P-trap", "trap"]),
                                 ("CPL", "Coupler", 30, ["swr coupler", "swr socket"]),
                                 ("CLIP", "Pipe Clip", 14, ["swr clip", "pipe clamp"])):
        for mm in (75, 110):
            add(f"SWR-{code}-{mm}", f"SWR {name} {mm}mm", "SWR fitting", name.lower(), f"{mm}mm", mm, "", "",
                "piece", _price(base, (mm / 75) ** 2), HSN["fitting"],
                [f"{a} {mm}" for a in al] + [f"{mm}mm {al[0]}", f"{round(mm / 25)} inch {al[0]}"])

    # ---- Water storage tanks ---------------------------------------------
    for layers, mult in (("3 Layer", 1.0), ("4 Layer", 1.18)):
        for litres in (300, 500, 750, 1000, 1500, 2000, 3000, 5000):
            hsn = HSN["tank"] if litres > 300 else HSN["tank_small"]
            add(f"TNK-{layers[0]}L-{litres}", f"Water Storage Tank {litres} L, {layers}", "Tank",
                "water tank", f"{litres}L", "", layers, "", "piece", _price(7.2 * mult, litres), hsn,
                [f"{litres} ltr tank", f"{litres}L tanki", f"tank {litres} liter {layers.lower()}",
                 f"{litres} lit {layers[0]}layer tank", f"{litres} ltr taaki"])
    for litres in (200, 300, 500):
        add(f"TNK-LOFT-{litres}", f"Loft Tank {litres} L", "Tank", "loft tank", f"{litres}L", "", "", "",
            "piece", _price(8.1, litres), HSN["tank_small"] if litres <= 300 else HSN["tank"],
            [f"loft tank {litres}", f"{litres} ltr loft", f"{litres}L loft tanki"])

    # ---- Solvent cement -----------------------------------------------------
    for sys, mult in (("CPVC", 1.2), ("uPVC", 1.0), ("SWR", 0.9)):
        for ml, label in ((50, "50 ml"), (100, "100 ml"), (250, "250 ml"), (500, "500 ml"), (1000, "1 L")):
            add(f"SC-{sys.upper()}-{ml}", f"{sys} Solvent Cement {label}", "Solvent cement", "solvent cement",
                label, "", "", "", "piece", _price(0.62 * mult, ml ** 0.92), HSN["cement"],
                [f"{sys.lower()} solvent {label}", f"{sys.lower()} solution {label.replace(' ', '')}",
                 f"solvent {ml}ml", f"{label.replace(' ', '')} {sys.lower()} gum", f"{sys.lower()} glue {label}"])

    return rows


# ---------------------------------------------------------------------------
# Dealers
# ---------------------------------------------------------------------------
# GST state codes used for dealers. Company (Aqualine Industries, fictional) is in 27 = Maharashtra.
STATES = [("27", "Maharashtra")] * 22 + [("24", "Gujarat"), ("29", "Karnataka"), ("30", "Goa"),
                                         ("23", "Madhya Pradesh"), ("36", "Telangana"), ("33", "Tamil Nadu"),
                                         ("08", "Rajasthan"), ("07", "Delhi")]
CITIES = {
    "27": ["Pune", "Nashik", "Kolhapur", "Nagpur", "Aurangabad", "Satara", "Thane", "Solapur", "Sangli"],
    "24": ["Surat", "Vadodara"], "29": ["Belagavi", "Hubballi"], "30": ["Margao", "Panaji"],
    "23": ["Indore"], "36": ["Hyderabad"], "33": ["Coimbatore"], "08": ["Jaipur"], "07": ["New Delhi"],
}
NAME_A = ["Sahyadri", "Godavari", "Narmada", "Shubham", "Prakash", "Navratna", "Sagar", "Kaveri", "Tapti",
          "Nirmal", "Unnati", "Pragati", "Sangam", "Jalseva", "Amrut", "Krishna", "Deccan", "Vindhya",
          "Sarita", "Vasundhara", "Indrayani", "Tulsi", "Anand", "Mangal", "Samruddhi"]
NAME_B = ["Pipe House", "Plumbing Mart", "Sanitary Stores", "Hardware & Pipes", "Agro Pipes",
          "Water Solutions", "Traders", "Plumb Centre", "Building Supplies", "Pipe Agencies"]
TIERS = [("Platinum", 4), ("Gold", 10), ("Silver", 16), ("Standard", 20)]
TERMS = ["Advance", "15 days", "30 days", "45 days"]

_GSTIN_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_checksum(first14: str) -> str:
    """Check character of a GSTIN (the standard base-36 weighted algorithm)."""
    total = 0
    for i, ch in enumerate(first14):
        v = _GSTIN_CHARS.index(ch) * (1 if i % 2 == 0 else 2)
        total += v // 36 + v % 36
    return _GSTIN_CHARS[(36 - total % 36) % 36]


def fake_gstin(state_code: str, rng: random.Random) -> str:
    """A correctly formatted, checksum-valid GSTIN that is NOT a real registration (randomly generated)."""
    letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    pan = ("".join(rng.choice(letters) for _ in range(3)) + rng.choice("FCP")  # 4th char: firm/company/person
           + rng.choice(letters) + f"{rng.randint(0, 9999):04d}" + rng.choice(letters))
    body = f"{state_code}{pan}{rng.randint(1, 9)}Z"
    return body + gstin_checksum(body)


def build_dealers(rng: random.Random) -> list[dict]:
    rows, used = [], set()
    tier_pool = [t for t, n in TIERS for _ in range(n)]
    rng.shuffle(tier_pool)
    for i in range(50):
        code, state = STATES[i % len(STATES)] if i < len(STATES) else rng.choice(STATES)
        while True:
            name = f"{rng.choice(NAME_A)} {rng.choice(NAME_B)}"
            if name not in used:
                used.add(name)
                break
        city = rng.choice(CITIES[code])
        rows.append({
            "dealer_code": f"DLR-{i + 1:03d}",
            "name": name,
            "city": city,
            "state": state,
            "state_code": code,
            "gstin": fake_gstin(code, rng),
            "tier": tier_pool[i],
            "credit_terms": rng.choice(TERMS),
            "email": f"orders@dealer{i + 1:03d}.example.com",
            "note": "SAMPLE DATA - fictional dealer, GSTIN is randomly generated and not real",
        })
    return rows


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    rng = random.Random(SEED)
    products = build_products(rng)
    dealers = build_dealers(rng)
    write_csv(DATA / "products.csv", products)
    write_csv(DATA / "dealers.csv", dealers)
    print(f"Wrote {len(products)} products -> data/products.csv")
    print(f"Wrote {len(dealers)} dealers  -> data/dealers.csv")


if __name__ == "__main__":
    main()
