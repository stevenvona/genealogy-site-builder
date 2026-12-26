#!/usr/bin/env python3
"""Config-driven website builder for Family-Tree-Template.

Reads family_config.local.json (falling back to family_config.example.json) and builds website/ with:
  - AES-256-GCM encrypted vault for living dates/notes/addresses + full PDF
  - Document scan PDF + JPG previews
  - EXIF-stripped portrait thumbnails
  - Password-protected PHP submission & admin review queue
  - Post-build anti-leak verification via scripts/privacy_check.py
"""

import copy
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageOps

SCRIPT_DIR = Path(__file__).resolve().parent
BASE_DIR = SCRIPT_DIR.parent

sys.path.insert(0, str(SCRIPT_DIR))
import build_family_tree as bft
import privacy_check

CFG = bft.load_config()

OUT_DIR = BASE_DIR
WEB_DIR = BASE_DIR / "website"
VAULT_DIR = WEB_DIR / "vault"
SRC_DOCS_DIR = BASE_DIR / "sources" / "documents"
WEB_DOCS_DIR = WEB_DIR / "docs"
SRC_PHOTOS_DIR = BASE_DIR / "sources" / "photos"
WEB_PHOTOS_DIR = WEB_DIR / "photos"
PHP_SRC_DIR = SCRIPT_DIR / "php"
WEB_API_DIR = WEB_DIR / "api"
WEB_SUB_DIR = WEB_DIR / "submissions"
SCRATCH_DIR = Path(f"/tmp/ft_build_{BASE_DIR.name}")

ADMIN_PASS_FILE = Path(CFG.get("admin_pass_file", "secrets/admin-password.txt"))
if not ADMIN_PASS_FILE.is_absolute():
    ADMIN_PASS_FILE = BASE_DIR / ADMIN_PASS_FILE

PASSPHRASE_FILE = Path(CFG.get("passphrase_file", "secrets/passphrase.txt"))
if not PASSPHRASE_FILE.is_absolute():
    PASSPHRASE_FILE = BASE_DIR / PASSPHRASE_FILE

PBKDF2_ITERS = 250000
PDF_STEM = CFG.get("pdf_filename", "Family_Genealogy")
YEAR_RE = re.compile(r"\b(1[89]\d{2}|20\d{2})\b")
FULL_DATE_RE = re.compile(
    r"\b\d{1,2}\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(1[89]\d{2}|20\d{2})\b"
)


def extract_year(date_str):
    if not date_str:
        return ""
    m = YEAR_RE.search(date_str)
    return m.group(1) if m else ""


def is_deceased(p):
    return privacy_check.is_deceased(p)


def mask_note_dates(note):
    return FULL_DATE_RE.sub(lambda m: m.group(2), note) if note else note


def load_vault_passphrase():
    env_pw = os.environ.get("FAMILY_PASSPHRASE", "").strip()
    if env_pw:
        return env_pw
    if PASSPHRASE_FILE.is_file():
        for line in PASSPHRASE_FILE.read_text(encoding="utf-8").splitlines():
            pw = line.strip()
            if pw and not pw.startswith("#"):
                return pw
    if bft.IS_SAMPLE_DATA:
        print(
            "Notice: using 'sample-demo-passphrase' for placeholder sample build "
            "(set FAMILY_PASSPHRASE or create secrets/passphrase.txt for real data)."
        )
        return "sample-demo-passphrase"
    print(
        f"ERROR: No vault passphrase found.\n"
        f"Create {PASSPHRASE_FILE} (single-line passphrase) or set the FAMILY_PASSPHRASE environment variable.",
        file=sys.stderr,
    )
    sys.exit(1)


def load_or_create_admin_password():
    if ADMIN_PASS_FILE.is_file():
        for line in ADMIN_PASS_FILE.read_text(encoding="utf-8").splitlines():
            if line.lower().startswith("admin password:"):
                pw = line.split(":", 1)[1].strip()
                if pw:
                    return pw
        raw = ADMIN_PASS_FILE.read_text(encoding="utf-8").strip()
        if raw:
            return raw.splitlines()[0].strip()
    words = [
        "alder", "cedar", "olive", "basil", "laurel", "marble",
        "lantern", "garden", "willow", "amber", "cobalt", "sienna",
    ]
    pw = "-".join(secrets.choice(words) for _ in range(4)) + f"-{secrets.randbelow(90) + 10}"
    ADMIN_PASS_FILE.parent.mkdir(parents=True, exist_ok=True)
    ADMIN_PASS_FILE.write_text(f"Admin Password: {pw}\n", encoding="utf-8")
    os.chmod(ADMIN_PASS_FILE, 0o600)
    print(f"Generated admin password in {ADMIN_PASS_FILE} (chmod 600)")
    return pw


def safe_json_for_html(obj):
    return json.dumps(obj, ensure_ascii=False).replace("</", "<\\/")


def write_privacy_files():
    (WEB_DIR / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    (WEB_DIR / ".htaccess").write_text(
        "# Privacy & Security Headers\n"
        "<IfModule mod_headers.c>\n"
        "  Header set X-Robots-Tag \"noindex, nofollow, noarchive\"\n"
        "  Header set X-Content-Type-Options \"nosniff\"\n"
        "  Header set Referrer-Policy \"no-referrer\"\n"
        "</IfModule>\n\n"
        "Options -Indexes\n\n"
        "# Force HTTPS (required for browser Web Crypto password unlock)\n"
        "<IfModule mod_rewrite.c>\n"
        "  RewriteEngine On\n"
        "  RewriteCond %{HTTPS} !=on\n"
        "  RewriteCond %{HTTP:X-Forwarded-Proto} !https\n"
        "  RewriteRule ^ https://%{HTTP_HOST}%{REQUEST_URI} [L,R=301]\n"
        "</IfModule>\n",
        encoding="utf-8",
    )
    (WEB_SUB_DIR / ".htaccess").write_text(
        "Options -Indexes\n"
        "<IfModule mod_authz_core.c>\n"
        "  Require all denied\n"
        "</IfModule>\n"
        "<IfModule !mod_authz_core.c>\n"
        "  Order allow,deny\n"
        "  Deny from all\n"
        "</IfModule>\n",
        encoding="utf-8",
    )
    for php_file in ("submit.php", "review.php", ".htaccess"):
        src = PHP_SRC_DIR / php_file
        if not src.is_file():
            raise FileNotFoundError(f"Missing PHP asset: {src}")
        shutil.copy2(src, WEB_API_DIR / php_file)


def main():
    for _d in (
        SCRATCH_DIR, WEB_DIR, VAULT_DIR, WEB_DOCS_DIR,
        SRC_PHOTOS_DIR, WEB_PHOTOS_DIR, WEB_API_DIR, WEB_SUB_DIR,
    ):
        _d.mkdir(parents=True, exist_ok=True)

    passphrase = load_vault_passphrase()

    # Ensure full PDF exists
    full_pdf_path = OUT_DIR / f"{PDF_STEM}.pdf"
    if not full_pdf_path.exists():
        bft.build_pdf(people=bft.PEOPLE, families=bft.FAMILIES, sources=bft.SOURCES, out_dir=OUT_DIR, config=CFG)

    public_people, public_families = {}, {}
    private_vault = {"people": {}, "families": {}}
    living_count = 0
    masked_count = 0

    for pid, p in bft.PEOPLE.items():
        pub = copy.deepcopy(p)
        deceased = is_deceased(p)
        pub["living"] = not deceased
        priv = {}
        if not deceased:
            living_count += 1
            if pub.get("residences"):
                priv["residences"] = pub["residences"]
                pub["residences"] = []
                masked_count += 1
            if p.get("birth"):
                yr = extract_year(p["birth"])
                if yr != p["birth"]:
                    priv["birth"] = p["birth"]
                    pub["birth"] = yr
                    masked_count += 1
            if p.get("notes"):
                mn = mask_note_dates(p["notes"])
                if mn != p["notes"]:
                    priv["notes"] = p["notes"]
                    pub["notes"] = mn
                    masked_count += 1
        if priv:
            private_vault["people"][pid] = priv
        public_people[pid] = pub

    for fid, f in bft.FAMILIES.items():
        pub_f = copy.deepcopy(f)
        h_dec = (not f["husb"]) or (not public_people[f["husb"]]["living"])
        w_dec = (not f["wife"]) or (not public_people[f["wife"]]["living"])
        if f.get("marr") and not (h_dec and w_dec):
            yr = extract_year(f["marr"])
            if yr != f["marr"]:
                private_vault["families"][fid] = {"marr": f["marr"]}
                pub_f["marr"] = yr
                masked_count += 1
        public_families[fid] = pub_f

    # Web-safe PDF (living years only, living residences stripped)
    bft.build_pdf(
        people=public_people,
        families=public_families,
        sources=bft.SOURCES,
        out_dir=SCRATCH_DIR,
        config=CFG,
    )
    (WEB_DIR / f"{PDF_STEM}_Web.pdf").write_bytes((SCRATCH_DIR / f"{PDF_STEM}.pdf").read_bytes())

    # Encrypt vault via Node Web Crypto
    dates_plain = SCRATCH_DIR / "vault_dates_plain.json"
    dates_plain.write_text(json.dumps(private_vault, ensure_ascii=False), encoding="utf-8")
    dates_enc = VAULT_DIR / "dates.enc.json"
    pdf_enc = VAULT_DIR / "full_report.pdf.enc"
    node_js = r"""
const fs = require('fs');
const { webcrypto } = require('crypto');
const subtle = webcrypto.subtle;
const norm = p => p.trim().toLowerCase().replace(/\s+/g, ' ');
async function enc(buf, pass, iter) {
  const salt = webcrypto.getRandomValues(new Uint8Array(16));
  const iv = webcrypto.getRandomValues(new Uint8Array(12));
  const bk = await subtle.importKey('raw', new TextEncoder().encode(norm(pass)), 'PBKDF2', false, ['deriveKey']);
  const k = await subtle.deriveKey({ name: 'PBKDF2', salt, iterations: iter, hash: 'SHA-256' }, bk, { name: 'AES-GCM', length: 256 }, false, ['encrypt']);
  const ct = await subtle.encrypt({ name: 'AES-GCM', iv }, k, buf);
  return { v: 1, kdf: 'PBKDF2-SHA256', iter, alg: 'AES-256-GCM', salt: Buffer.from(salt).toString('base64'), iv: Buffer.from(iv).toString('base64'), ct: Buffer.from(ct).toString('base64') };
}
(async () => {
  const [pass, iterStr, dIn, dOut, pIn, pOut] = process.argv.slice(1);
  const iter = parseInt(iterStr, 10);
  fs.writeFileSync(dOut, JSON.stringify(await enc(fs.readFileSync(dIn), pass, iter)));
  fs.writeFileSync(pOut, JSON.stringify(await enc(fs.readFileSync(pIn), pass, iter)));
  console.log('AES-256-GCM vault written.');
})();
"""
    r = subprocess.run(
        ["node", "-e", node_js, passphrase, str(PBKDF2_ITERS), str(dates_plain), str(dates_enc), str(full_pdf_path), str(pdf_enc)],
        capture_output=True,
        text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(r.stderr)
    print(r.stdout.strip())

    # Documents
    docs_catalog = {}
    if SRC_DOCS_DIR.exists():
        for p in bft.PEOPLE.values():
            for d in p.get("documents", []):
                src_pdf = SRC_DOCS_DIR / d["src_file"]
                if not src_pdf.exists():
                    continue
                dst_pdf = WEB_DOCS_DIR / src_pdf.name
                dst_jpg = WEB_DOCS_DIR / f"{src_pdf.stem}.jpg"
                shutil.copy2(src_pdf, dst_pdf)
                if not dst_jpg.exists():
                    tmp_prefix = SCRATCH_DIR / f"doc_{src_pdf.stem}"
                    subprocess.run(
                        ["pdftoppm", "-jpeg", "-r", "150", "-f", "1", "-l", "1", "-singlefile", str(src_pdf), str(tmp_prefix)],
                        check=True,
                    )
                    img = Image.open(f"{tmp_prefix}.jpg").convert("RGB")
                    if img.width > 1400:
                        img = img.resize((1400, int(img.height * 1400 / img.width)), Image.Resampling.LANCZOS)
                    img.save(dst_jpg, "JPEG", quality=82, optimize=True)
                docs_catalog.setdefault(d["id"], {
                    "id": d["id"],
                    "title": d["title"],
                    "year": d.get("year", ""),
                    "citation": d.get("citation", ""),
                    "pdf_url": f"docs/{src_pdf.name}",
                    "img_url": f"docs/{src_pdf.stem}.jpg",
                })

    # Portraits (EXIF stripped via JPEG re-encode)
    photo_exts = {".jpg", ".jpeg", ".png", ".webp"}
    photo_idx = (
        {f.stem.lower(): f for f in SRC_PHOTOS_DIR.iterdir() if f.is_file() and f.suffix.lower() in photo_exts}
        if SRC_PHOTOS_DIR.exists()
        else {}
    )
    for pid, pub in public_people.items():
        sp = photo_idx.get(pid.lower())
        if sp:
            img = ImageOps.exif_transpose(Image.open(sp)).convert("RGB")
            f_img = img.copy()
            f_img.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
            f_img.save(WEB_PHOTOS_DIR / f"{pid}.jpg", "JPEG", quality=85, optimize=True)
            t_img = ImageOps.fit(img, (240, 240), method=Image.Resampling.LANCZOS, centering=(0.5, 0.25))
            t_img.save(WEB_PHOTOS_DIR / f"{pid}_thumb.jpg", "JPEG", quality=82, optimize=True)
            pub["photo"] = f"photos/{pid}.jpg"
            pub["photo_thumb"] = f"photos/{pid}_thumb.jpg"
        else:
            pub["photo"] = ""
            pub["photo_thumb"] = ""

    # Privacy headers, robots.txt, PHP endpoints, hashed admin config
    write_privacy_files()
    admin_pw = load_or_create_admin_password()
    salt = hashlib.sha256(b"ft-admin-v1:" + admin_pw.encode("utf-8")).hexdigest()[:32]
    ahash = hashlib.sha256((salt + ":" + admin_pw).encode("utf-8")).hexdigest()
    (WEB_API_DIR / "config.php").write_text(
        f"<?php\n$ADMIN_SALT = '{salt}';\n$ADMIN_HASH = '{ahash}';\n"
        "$SUBMISSIONS_DIR = dirname(__DIR__) . '/submissions';\n",
        encoding="utf-8",
    )

    site_title = CFG.get("site_title", "Family Heritage")
    monogram = CFG.get("monogram", "FH")

    # Render review.html from template
    people_index = []
    for pid, p in public_people.items():
        byr = extract_year(p.get("birth", ""))
        dyr = extract_year(p.get("death", ""))
        if byr and dyr:
            dates_lbl = f"{byr}–{dyr}"
        elif byr:
            dates_lbl = f"b. {byr}"
        elif dyr:
            dates_lbl = f"d. {dyr}"
        else:
            dates_lbl = "Living" if p.get("living") else ""
        people_index.append({"id": pid, "name": p["name"], "dates": dates_lbl, "line": p.get("line", "")})
    people_index.sort(key=lambda x: x["name"].lower())

    review_tpl = (SCRIPT_DIR / "review_template.html").read_text(encoding="utf-8")
    if "/*__PEOPLE_INDEX__*/[]" not in review_tpl:
        raise RuntimeError("review_template.html missing /*__PEOPLE_INDEX__*/[] placeholder")
    review_html = (
        review_tpl.replace("/*__PEOPLE_INDEX__*/[]", safe_json_for_html(people_index))
        .replace("__SITE_TITLE__", site_title)
        .replace("__MONOGRAM__", monogram)
    )
    (WEB_DIR / "review.html").write_text(review_html, encoding="utf-8")

    # Render index.html from template
    public_data = {
        "config": {
            "site_title": site_title,
            "site_short_title": CFG.get("site_short_title", "Family"),
            "site_subtitle": CFG.get("site_subtitle", "Family Heritage"),
            "monogram": monogram,
            "default_focus_id": CFG.get("default_focus_id", next(iter(public_people))),
            "default_branch": CFG.get("default_branch", "branch1"),
            "branches": CFG.get("branches", []),
            "ancestral_origins": CFG.get("ancestral_origins", []),
            "web_pdf": f"{PDF_STEM}_Web.pdf",
        },
        "people": public_people,
        "families": public_families,
        "sources": bft.SOURCES,
        "documents": list(docs_catalog.values()),
    }
    tpl = (SCRIPT_DIR / "website_template.html").read_text(encoding="utf-8")
    html = (
        tpl.replace("/*__PUBLIC_DATA__*/", safe_json_for_html(public_data))
        .replace("/*__ENCRYPTED_DATES__*/", dates_enc.read_text(encoding="utf-8").replace("</", "<\\/"))
        .replace("__SITE_TITLE__", site_title)
        .replace("__MONOGRAM__", monogram)
    )
    (WEB_DIR / "index.html").write_text(html, encoding="utf-8")
    print(f"Privacy split: {living_count} living, {masked_count} items masked; wrote {WEB_DIR / 'index.html'}")
    print(f"Wrote PHP submission queue ({WEB_API_DIR}), locked {WEB_SUB_DIR}/.htaccess, and {WEB_DIR / 'review.html'}")

    # Mandatory post-build anti-leak verification
    if not privacy_check.check_build(
        BASE_DIR,
        WEB_DIR,
        people=bft.PEOPLE,
        passphrase=passphrase,
        admin_password=admin_pw,
    ):
        sys.exit(1)


if __name__ == "__main__":
    main()
