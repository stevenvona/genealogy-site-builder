#!/usr/bin/env python3
"""Config- and JSON-driven genealogy data + GEDCOM / PDF builder.

Loads configuration from:
  1. explicit --config path (if provided)
  2. family_config.local.json (gitignored, real family settings)
  3. family_config.example.json (tracked template defaults)

Loads genealogy records from:
  1. explicit --data path (if provided)
  2. config's data_file (e.g. data/family.json, gitignored) if it exists
  3. data/sample_family.json (tracked placeholder dataset)
"""

import argparse
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = BASE_DIR


def load_config(config_path=None):
    """Load local override config if present, otherwise fall back to example config."""
    candidates = []
    if config_path:
        p = Path(config_path)
        candidates.append(p if p.is_absolute() else BASE_DIR / p)
    else:
        candidates.extend([
            BASE_DIR / "family_config.local.json",
            BASE_DIR / "family_config.example.json",
        ])
    for candidate in candidates:
        if candidate.is_file():
            return json.loads(candidate.read_text(encoding="utf-8"))
    raise FileNotFoundError(
        "No configuration file found. Expected family_config.local.json or family_config.example.json."
    )


def load_data(data_path=None, config=None):
    """Load family JSON data, falling back to data/sample_family.json.

    Returns (people, families, sources, is_sample).
    """
    cfg = config if config is not None else CONFIG
    sample_path = BASE_DIR / "data" / "sample_family.json"

    chosen = None
    if data_path:
        p = Path(data_path)
        chosen = p if p.is_absolute() else BASE_DIR / p
        if not chosen.is_file():
            raise FileNotFoundError(f"Data file not found: {chosen}")
    else:
        cfg_data = cfg.get("data_file", "data/family.json")
        real_path = Path(cfg_data)
        if not real_path.is_absolute():
            real_path = BASE_DIR / real_path
        chosen = real_path if real_path.is_file() else sample_path

    if not chosen.is_file():
        raise FileNotFoundError(f"Genealogy data file not found: {chosen}")

    raw = json.loads(chosen.read_text(encoding="utf-8"))
    people = raw.get("people", {})
    families = raw.get("families", {})
    sources = raw.get("sources", {})
    is_sample = chosen.resolve() == sample_path.resolve()
    return people, families, sources, is_sample


CONFIG = load_config()
PEOPLE, FAMILIES, SOURCES, IS_SAMPLE_DATA = load_data(config=CONFIG)


def build_gedcom(people=None, families=None, out_dir=None, config=None):
    cfg = config if config is not None else CONFIG
    ppl = people if people is not None else PEOPLE
    fams = families if families is not None else FAMILIES
    target_dir = Path(out_dir) if out_dir is not None else OUT_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    stem = cfg.get("pdf_filename", "Family_Genealogy")
    out = target_dir / f"{stem}.ged"
    lines = [
        "0 HEAD",
        "1 SOUR Family-Tree-Template",
        "1 GEDC",
        "2 VERS 5.5.1",
        "2 FORM LINEAGE-LINKED",
        "1 CHAR UTF-8",
    ]
    for pid, p in ppl.items():
        lines.append(f"0 @{pid}@ INDI")
        lines.append(f"1 NAME {p['given']} /{p['surname']}/")
        if p.get("sex") in ("M", "F"):
            lines.append(f"1 SEX {p['sex']}")
        if p.get("birth") or p.get("birth_place"):
            lines.append("1 BIRT")
            if p.get("birth"):
                lines.append(f"2 DATE {p['birth']}")
            if p.get("birth_place"):
                lines.append(f"2 PLAC {p['birth_place']}")
        if p.get("death") or p.get("death_place"):
            lines.append("1 DEAT")
            if p.get("death"):
                lines.append(f"2 DATE {p['death']}")
            if p.get("death_place"):
                lines.append(f"2 PLAC {p['death_place']}")
        for r in p.get("residences", []):
            lines.append("1 RESI")
            if r.get("address"):
                lines.append(f"2 ADDR {r['address']}")
            if r.get("year"):
                lines.append(f"2 DATE {r['year']}")
        if p.get("burial") and p["burial"].get("cemetery"):
            lines.append("1 BURI")
            lines.append(f"2 PLAC {p['burial']['cemetery']}")
    for fid, f in fams.items():
        lines.append(f"0 @{fid}@ FAM")
        if f.get("husb"):
            lines.append(f"1 HUSB @{f['husb']}@")
        if f.get("wife"):
            lines.append(f"1 WIFE @{f['wife']}@")
        if f.get("marr"):
            lines.append("1 MARR")
            lines.append(f"2 DATE {f['marr']}")
            if f.get("marr_place"):
                lines.append(f"2 PLAC {f['marr_place']}")
        for c in f.get("children", []):
            lines.append(f"1 CHIL @{c}@")
    lines.append("0 TRLR")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out} ({len(ppl)} individuals, {len(fams)} families)")
    return out


def build_pdf(people=None, families=None, sources=None, out_dir=None, config=None):
    """Generate a clean dependency-free minimal PDF summary."""
    cfg = config if config is not None else CONFIG
    ppl = people if people is not None else PEOPLE
    fams = families if families is not None else FAMILIES
    srcs = sources if sources is not None else SOURCES
    target_dir = Path(out_dir) if out_dir is not None else OUT_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    stem = cfg.get("pdf_filename", "Family_Genealogy")
    out = target_dir / f"{stem}.pdf"
    title = cfg.get("site_title", "Family Heritage")

    def pdf_esc(s):
        return (
            s.encode("latin-1", "replace")
            .decode("latin-1")
            .replace("\\", "\\\\")
            .replace("(", "\\(")
            .replace(")", "\\)")
        )

    rows = [
        f"{title} — Family Register Summary",
        f"{len(ppl)} Individuals | {len(fams)} Families | {len(srcs)} Sources",
        "",
    ]
    for p in ppl.values():
        b = p.get("birth", "")
        d = p.get("death", "")
        span = f"{b} - {d}" if (b and d) else (f"b. {b}" if b else (f"d. {d}" if d else ""))
        rows.append(f"{p['name']} ({span})  {p.get('birth_place', '')}")
    rows.append("")
    rows.append("Sources:")
    for sid, s in srcs.items():
        rows.append(f"[{sid}] {s['title']} — {s['detail']}")

    lines_per_page = 46
    pages = [rows[i : i + lines_per_page] for i in range(0, len(rows), lines_per_page)] or [[""]]

    # Object layout: 1=Catalog, 2=Pages, 3=Font, then (page, content) pairs
    page_obj_ids = [4 + i * 2 for i in range(len(pages))]
    kids_ref = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        f"2 0 obj\n<< /Type /Pages /Kids [{kids_ref}] /Count {len(pages)} >>\nendobj\n".encode("latin-1"),
        b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    for idx_page, page_rows in enumerate(pages):
        p_obj = 4 + idx_page * 2
        c_obj = p_obj + 1
        text_cmds = ["BT", "/F1 10.5 Tf", "50 750 Td", "14.5 TL"]
        for idx, line in enumerate(page_rows):
            safe = pdf_esc(line[:96])
            text_cmds.append(f"({safe}) Tj" if idx == 0 else f"T* ({safe}) Tj")
        text_cmds.append("ET")
        stream = "\n".join(text_cmds).encode("latin-1")
        objs.append(
            f"{p_obj} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {c_obj} 0 R >>\nendobj\n".encode("latin-1")
        )
        objs.append(
            f"{c_obj} 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1")
            + stream
            + b"\nendstream\nendobj\n"
        )
    buf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(buf))
        buf.extend(obj)
    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    buf.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    out.write_bytes(buf)
    print(f"PDF generated: {out}")
    return out


def main():
    ap = argparse.ArgumentParser(description="Build GEDCOM 5.5.1 and summary PDF from family JSON.")
    ap.add_argument("--config", help="Path to config JSON (default: family_config.local.json or example).")
    ap.add_argument("--data", help="Path to family data JSON (default: config data_file or sample_family.json).")
    ap.add_argument("--out-dir", help="Output directory (default: repo root).")
    args = ap.parse_args()

    cfg = load_config(args.config)
    ppl, fams, srcs, is_sample = load_data(args.data, config=cfg)
    out_dir = Path(args.out_dir) if args.out_dir else OUT_DIR
    if is_sample:
        print("Notice: using placeholder data/sample_family.json (no data/family.json found).")
    build_gedcom(people=ppl, families=fams, out_dir=out_dir, config=cfg)
    build_pdf(people=ppl, families=fams, sources=srcs, out_dir=out_dir, config=cfg)


if __name__ == "__main__":
    main()
