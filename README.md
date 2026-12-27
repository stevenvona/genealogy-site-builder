# Family Tree Archive Template (Secure Split Architecture)

A reusable, public-safe framework for building a **mobile-first + desktop-explorable private family genealogy website** with:

- **Client-side AES-256-GCM encryption** for living relatives' exact dates, notes, addresses, and full PDF report
- **Historical document scan viewer** (PDF + optimized JPEG preview generation)
- **EXIF-stripped portrait thumbnails**
- **Places & Cemetery Visit Guide**
- **Password-protected PHP submission & admin review queue**
- **Built-in pre-commit & post-build anti-leak guards**

This repository follows a **secure split architecture**: the engine, templates, PHP endpoints, and placeholder sample data live in Git, while your real family records, secrets, media, and generated website stay strictly local and gitignored.

---

## Public vs. Private Split

| Category | Path | Tracked in Git? |
|---|---|---|
| Build, deploy & guard scripts | `scripts/` | Yes (public) |
| Example config & placeholder data | `family_config.example.json`, `data/sample_family.json` | Yes (public) |
| Blank intake worksheet | `Family_Tree_Starter_Worksheet.docx` | Yes (public) |
| Real family configuration | `family_config.local.json` | **No** (gitignored & blocked) |
| Real family records | `data/family.json`, `data/private/` | **No** (gitignored & blocked) |
| Passphrase, admin password, FTP creds, blocklist | `secrets/*` *(except `secrets/README.md`)* | **No** (gitignored & blocked) |
| Scanned records, obituaries, photos, private docs | `sources/*/*` *(except `.gitkeep` / `README.md`)* | **No** (gitignored & blocked) |
| Built website, exports & submissions | `website/`, `incoming_submissions/`, `*.ged`, `*.pdf` | **No** (gitignored & blocked) |

---

## Live Demo

An interactive **100% fictional** 5-generation example (*Holloway–Castellano Family Heritage*) is configured to deploy automatically to **GitHub Pages** via [`.github/workflows/deploy-demo.yml`](.github/workflows/deploy-demo.yml):

- **Demo URL (once GitHub Pages is enabled in repo Settings → Pages → Source: GitHub Actions):** `https://stevenvona.github.io/genealogy-site-builder/`
- **Demo Vault Passphrase:** `sample-demo-passphrase` *(unlocks exact living dates, date-bearing notes, living residences, and the encrypted full PDF right in your browser)*
- **Note on static hosting:** GitHub Pages serves the static demo (tree visualization, search, synthetic document previews, and AES-256-GCM unlock all work over HTTPS). The PHP submission & admin review queue (`api/submit.php`, `review.html`) requires a PHP-capable web host.

---

## Requirements

- **Python 3** with **Pillow** (`pip install pillow`)
- **Node.js** (uses built-in `crypto.webcrypto` for AES-256-GCM vault encryption)
- **Poppler** (`pdftoppm`, only needed when converting PDF scans in `sources/documents/` to preview images)
- Optional for hosting: any web host supporting **HTTPS + PHP** and **Explicit FTPS**

---

## Quick Start (Try the Sample Build)

Out of the box, the repo builds cleanly using `family_config.example.json` and `data/sample_family.json` — no secrets or personal data required:

```bash
python3 scripts/build_family_tree.py
python3 scripts/build_website.py --demo
python3 -m http.server 8080 --directory website
```

Passing `--demo` also invokes `scripts/generate_demo_assets.py` to generate synthetic fictional archival PDF scans and vintage portrait cards in a temporary scratch directory (never touching `sources/` or Git) and enables the interactive demo unlock banner. Run `python3 scripts/build_website.py` without `--demo` for standard builds.

What this generates (all gitignored):
- `Holloway_Castellano_Sample_Genealogy.ged` (GEDCOM 5.5.1)
- `Holloway_Castellano_Sample_Genealogy.pdf` (Multi-page summary PDF)
- `website/` (ready-to-host site with `index.html`, `review.html`, `vault/`, `docs/`, `photos/`, `api/`, `.htaccess`, `robots.txt`, and `submissions/.htaccess`)

Note: for sample builds without a passphrase configured, `build_website.py` uses `sample-demo-passphrase` to encrypt the demo vault.

---

## Using Your Own Private Family Data

1. **Install the pre-commit anti-leak hook** (blocks private files, credentials, local paths, and custom blocklist terms before a commit can succeed):
   ```bash
   bash scripts/install_hooks.sh
   ```
2. **Collect starter family info** with the blank Word intake sheet:
   - `Family_Tree_Starter_Worksheet.docx` (works in Microsoft Word, Google Docs, or LibreOffice Writer).
3. **Create your gitignored local config:**
   ```bash
   cp family_config.example.json family_config.local.json
   ```
   Edit `family_config.local.json` with your site title, monogram, branches, ancestral hometowns, PDF filename, and remote FTP directory.
4. **Create your gitignored family data file:**
   ```bash
   cp data/sample_family.json data/family.json
   ```
   Replace the placeholder `sources`, `people`, and `families` with your real family data. Keep medical details and SSNs out of all records.
5. **Create your gitignored secrets** (see [`secrets/README.md`](secrets/README.md)):
   - `secrets/passphrase.txt` — single-line passphrase for the AES-256-GCM living-data vault (or export `FAMILY_PASSPHRASE`).
   - `secrets/blocklist.txt` — optional list of real surnames, domains, or street names so `privacy_check.py --check-git` blocks accidental commits.
   - `secrets/admin-password.txt` — auto-generated (`chmod 600`) on first build if absent.
   - `secrets/ftp-credentials.txt` — required only when deploying via FTPS.
6. **Add optional media (gitignored):**
   - Historical PDF scans: `sources/documents/` (attach via a person's `documents` array).
   - Per-person portraits: `sources/photos/<PersonID>.jpg` (`.png` / `.webp`).
   - Sensitive personal docs (never published): `sources/private/`.
7. **Build & verify:**
   ```bash
   python3 scripts/build_family_tree.py
   python3 scripts/build_website.py
   ```
   `build_website.py` automatically runs `scripts/privacy_check.py --check-build` and exits non-zero if any leak or missing protection is detected.

---

## Automated Privacy & Anti-Leak Guards

- **Living relatives:** Public site shows birth year only; exact birth/marriage dates, date-bearing notes, and addresses are encrypted client-side with **AES-256-GCM** (`PBKDF2-SHA256`, 250,000 iterations).
- **Private folder isolation:** `sources/private/` is never read or published; the build check fails if any filename from it appears in `website/`.
- **Admin queue protection:** `website/submissions/.htaccess` denies direct HTTP access; `website/api/config.php` stores only a salted SHA-256 hash of the admin password; `review.html` talks to `api/review.php`.
- **Search engine blocking:** `robots.txt` + `X-Robots-Tag: noindex, nofollow, noarchive`.
- **Manual checks anytime:**
  ```bash
  python3 scripts/privacy_check.py --check-git
  python3 scripts/privacy_check.py --check-build
  ```

---

## Deploy via Explicit FTPS

Works with any shared hosting provider that supports HTTPS, PHP, and Explicit FTPS:

```bash
python3 scripts/ftp_deploy.py --list
python3 scripts/ftp_deploy.py --upload
python3 scripts/ftp_deploy.py --pull-submissions
```

`--upload` preserves remote `submissions/{pending,approved,rejected}/` and `photos/live_manifest.json`.

---

## Credits

Built with **Antigravity** using ideas and direction from **stevenvona**.
