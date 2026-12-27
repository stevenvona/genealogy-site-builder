#!/usr/bin/env python3
"""Generate synthetic vintage archival PDFs and portrait cards for --demo builds.

Writes ONLY to the caller-supplied scratch directories (never to sources/ or Git).
All records depicted are 100% fictional.
"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def _load_font(size, bold=False, serif=True):
    candidates = []
    if serif and bold:
        candidates = [
            "/usr/share/fonts/liberation-serif/LiberationSerif-Bold.ttf",
            "/usr/share/fonts/dejavu-serif-fonts/DejaVuSerif-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        ]
    elif serif:
        candidates = [
            "/usr/share/fonts/liberation-serif/LiberationSerif-Regular.ttf",
            "/usr/share/fonts/dejavu-serif-fonts/DejaVuSerif.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        ]
    elif bold:
        candidates = [
            "/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf",
            "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
    else:
        candidates = [
            "/usr/share/fonts/liberation-sans/LiberationSans-Regular.ttf",
            "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    for path in candidates:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _make_archival_pdf(out_path, header, subheader, ref_code, fields, footer_note):
    w, h = 1275, 1650  # 8.5 x 11 at 150 DPI
    img = Image.new("RGB", (w, h), (244, 236, 217))
    draw = ImageDraw.Draw(img)

    # Subtle paper edge shading
    draw.rectangle([28, 28, w - 28, h - 28], outline=(168, 146, 108), width=4)
    draw.rectangle([42, 42, w - 42, h - 42], outline=(196, 178, 142), width=2)

    # Diagonal light watermark stamp across center
    f_stamp = _load_font(44, bold=True, serif=False)
    draw.rectangle([w // 2 - 330, 122, w // 2 + 330, 182], outline=(156, 70, 56), width=3)
    draw.text((w // 2, 152), "FICTIONAL SAMPLE RECORD", fill=(156, 70, 56), font=f_stamp, anchor="mm")

    f_title = _load_font(48, bold=True, serif=True)
    f_sub = _load_font(26, bold=False, serif=True)
    f_ref = _load_font(22, bold=True, serif=False)
    f_lbl = _load_font(22, bold=True, serif=False)
    f_val = _load_font(27, bold=False, serif=True)
    f_foot = _load_font(20, bold=False, serif=True)

    y = 250
    draw.text((w // 2, y), header, fill=(28, 38, 56), font=f_title, anchor="mm")
    y += 52
    draw.text((w // 2, y), subheader, fill=(84, 74, 58), font=f_sub, anchor="mm")
    y += 44
    draw.text((w // 2, y), ref_code, fill=(138, 100, 38), font=f_ref, anchor="mm")
    y += 38
    draw.line([(96, y), (w - 96, y)], fill=(120, 102, 74), width=3)
    y += 46

    for label, value in fields:
        draw.text((110, y), label.upper(), fill=(104, 90, 68), font=f_lbl)
        y += 32
        draw.text((110, y), value, fill=(24, 30, 42), font=f_val)
        y += 48
        draw.line([(110, y), (w - 110, y)], fill=(208, 194, 168), width=2)
        y += 34

    # Official-looking fictional seal
    cx, cy, r = w - 240, h - 250, 96
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(24, 50, 87), width=5)
    draw.ellipse([cx - r + 12, cy - r + 12, cx + r - 12, cy + r - 12], outline=(184, 134, 43), width=3)
    f_seal = _load_font(20, bold=True, serif=True)
    draw.text((cx, cy - 18), "DEMO", fill=(24, 50, 87), font=f_seal, anchor="mm")
    draw.text((cx, cy + 8), "SAMPLE", fill=(24, 50, 87), font=f_seal, anchor="mm")
    draw.text((cx, cy + 34), "ARCHIVE", fill=(184, 134, 43), font=f_seal, anchor="mm")

    draw.text((110, h - 180), footer_note, fill=(96, 86, 68), font=f_foot)
    draw.text(
        (110, h - 142),
        "Generated automatically for the open-source Genealogy Site Builder live demo.",
        fill=(116, 104, 84),
        font=f_foot,
    )

    img.save(out_path, "PDF", resolution=150.0)


def _make_portrait_card(out_path, initials, full_name, era, bg_rgb, accent_rgb):
    w, h = 640, 640
    img = Image.new("RGB", (w, h), bg_rgb)
    draw = ImageDraw.Draw(img)

    # Subtle layered vignette bands
    border_col = (
        min(255, bg_rgb[0] + 30),
        min(255, bg_rgb[1] + 28),
        min(255, bg_rgb[2] + 24),
    )
    draw.rectangle([20, 20, w - 20, h - 20], outline=accent_rgb, width=4)
    draw.rectangle([34, 34, w - 34, h - 34], outline=border_col, width=2)

    # Stylized vintage cameo silhouette
    cx, cy = w // 2, 270
    draw.ellipse([cx - 145, cy - 165, cx + 145, cy + 165], fill=(246, 241, 229), outline=accent_rgb, width=5)
    # Shoulders & head silhouette
    sil = (bg_rgb[0] // 2 + 24, bg_rgb[1] // 2 + 24, bg_rgb[2] // 2 + 26)
    draw.ellipse([cx - 52, cy - 92, cx + 52, cy + 12], fill=sil)
    draw.pieslice([cx - 110, cy + 18, cx + 110, cy + 195], 180, 360, fill=sil)

    # Monogram pill overlay inside cameo base
    draw.rounded_rectangle([cx - 56, cy + 56, cx + 56, cy + 106], radius=22, fill=accent_rgb)
    f_mono = _load_font(30, bold=True, serif=True)
    draw.text((cx, cy + 81), initials, fill=(255, 255, 255), font=f_mono, anchor="mm")

    f_name = _load_font(34, bold=True, serif=True)
    f_era = _load_font(22, bold=False, serif=False)
    f_tag = _load_font(16, bold=True, serif=False)
    draw.text((w // 2, 492), full_name, fill=(250, 246, 238), font=f_name, anchor="mm")
    draw.text((w // 2, 534), era, fill=(224, 214, 194), font=f_era, anchor="mm")
    draw.text((w // 2, 580), "SAMPLE PORTRAIT", fill=accent_rgb, font=f_tag, anchor="mm")

    img.save(out_path, "JPEG", quality=88, optimize=True)


def generate_demo_assets(out_docs_dir, out_photos_dir):
    docs_dir = Path(out_docs_dir)
    photos_dir = Path(out_photos_dir)
    docs_dir.mkdir(parents=True, exist_ok=True)
    photos_dir.mkdir(parents=True, exist_ok=True)

    documents = [
        (
            "1922_SS_Aurelia_Manifest_Sample.pdf",
            "PASSENGER MANIFEST — SS AURELIA",
            "Port of Southampton to Boston Harbor  |  14 April 1922",
            "FOLIO 18  •  LINES 4–5  •  FICTIONAL EXHIBIT",
            [
                ("Line 4 — Passenger Name", "Holloway, Thomas  (Age 28, Male, Married, Rope Maker)"),
                ("Line 5 — Passenger Name", "Holloway, Clara (née Bennett)  (Age 24, Female, Seamstress)"),
                ("Last Permanent Residence", "Bridport, Dorset, England"),
                ("Final Destination", "Millbrook, Massachusetts, USA"),
                ("Passage Paid By", "Self  •  Second Cabin  •  In Good Health"),
                ("Remarks", "Traveling with two steamer trunks and family correspondence box."),
            ],
            "Source ID: S2  •  Synthetic sample image (no real individual depicted).",
        ),
        (
            "1930_Millbrook_Census_Sample.pdf",
            "POPULATION CENSUS EXTRACT — 1930",
            "Town of Millbrook, County of Essex, Massachusetts",
            "ENUMERATION DISTRICT 12  •  SHEET 7A",
            [
                ("Dwelling Address", "14 Harbor View St., Millbrook, MA  (Owned, Frame House)"),
                ("Head of Household", "Thomas Holloway  |  Age 36  |  Machinist  |  b. England"),
                ("Wife", "Clara Holloway  |  Age 32  |  Dressmaker  |  b. England"),
                ("Son", "Arthur Holloway  |  Age 6  |  At School  |  b. Massachusetts"),
                ("Daughter", "Evelyn Holloway  |  Age 3  |  b. Massachusetts"),
                ("Immigration Year", "1922  •  English spoken in home  •  Radio set: Yes"),
            ],
            "Source ID: S3  •  Synthetic sample image (no real individual depicted).",
        ),
        (
            "1934_Castellano_Naturalization_Sample.pdf",
            "PETITION FOR NATURALIZATION",
            "District Court of Eastern Massachusetts  |  1934",
            "PETITION NO. 4821  •  CERTIFICATE STUB",
            [
                ("Full Name of Petitioner", "Matteo Castellano"),
                ("Residence", "42 Orchard Alley, Millbrook, Massachusetts"),
                ("Occupation", "Baker & Former Stone Mason"),
                ("Birthplace & Date", "Lucca, Tuscany, Italy  •  19 April 1896"),
                ("Spouse", "Lucia Conti Castellano  •  m. 15 September 1924"),
                ("Children Listed", "Elena (b. 1925)  and  Marco (b. 1929)"),
            ],
            "Source ID: S4  •  Synthetic sample image (no real individual depicted).",
        ),
        (
            "1948_Holloway_Castellano_Marriage_Sample.pdf",
            "PARISH MARRIAGE REGISTER",
            "St. Jude Parish, Millbrook, Massachusetts  |  1948",
            "VOLUME 4  •  ENTRY NO. 119",
            [
                ("Date of Marriage", "18 September 1948"),
                ("Groom", "Arthur Holloway  (Son of Thomas Holloway & Clara Bennett)"),
                ("Bride", "Elena Castellano  (Daughter of Matteo Castellano & Lucia Conti)"),
                ("Groom's Occupation", "Architectural Draftsman"),
                ("Bride's Occupation", "Bookkeeper, Castellano Family Bakery"),
                ("Witnesses", "Evelyn Holloway  and  Marco Castellano"),
            ],
            "Source ID: S5  •  Synthetic sample image (no real individual depicted).",
        ),
    ]

    for fname, header, sub, ref, fields, foot in documents:
        _make_archival_pdf(docs_dir / fname, header, sub, ref, fields, foot)

    portraits = [
        ("I_H_G1_M.jpg", "TH", "Thomas Holloway", "1894 – 1971  •  Bridport, UK", (26, 48, 79), (184, 134, 43)),
        ("I_H_G1_F.jpg", "CB", "Clara Bennett", "1897 – 1978  •  Bridport, UK", (44, 62, 82), (194, 148, 72)),
        ("I_C_G1_M.jpg", "MC", "Matteo Castellano", "1896 – 1969  •  Lucca, Italy", (68, 42, 38), (196, 145, 58)),
        ("I_C_G1_F.jpg", "LC", "Lucia Conti", "1900 – 1983  •  Lucca, Italy", (82, 52, 46), (206, 160, 82)),
        ("I_H_G2_M.jpg", "AH", "Arthur Holloway", "1923 – 2001  •  Millbrook, MA", (30, 56, 72), (184, 134, 43)),
        ("I_C_G2_F.jpg", "EC", "Elena Castellano", "1925 – 2008  •  Millbrook, MA", (72, 54, 48), (196, 148, 70)),
        ("I_H_G3_M.jpg", "RH", "Robert Holloway", "1950 – 2020  •  Cambridge, MA", (36, 62, 60), (184, 134, 43)),
        ("I_ROOT.jpg", "JH", "Jordan Holloway", "b. 1981  •  Archive Maintainer", (22, 44, 74), (212, 166, 74)),
    ]

    for fname, initials, name, era, bg, accent in portraits:
        _make_portrait_card(photos_dir / fname, initials, name, era, bg, accent)

    return docs_dir, photos_dir


if __name__ == "__main__":
    out_root = Path("/tmp/ft_demo_assets_preview")
    d, p = generate_demo_assets(out_root / "docs", out_root / "photos")
    print(f"Generated synthetic demo docs in {d} and portraits in {p}")
