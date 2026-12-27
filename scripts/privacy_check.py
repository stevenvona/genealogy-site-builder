#!/usr/bin/env python3
"""Automated privacy & anti-leak checks for Git commits and website builds.

Usage:
  python3 scripts/privacy_check.py --check-git
  python3 scripts/privacy_check.py --check-build
"""

import argparse
import fnmatch
import os
import re
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
YEAR_RE = re.compile(r"\b(1[89]\d{2}|20\d{2})\b")
FULL_DATE_RE = re.compile(
    r"\b\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(?:1[89]\d{2}|20\d{2})\b",
    re.IGNORECASE,
)

# Constructed patterns avoid triggering self-scans in this file.
PRIVATE_KEY_RE = re.compile("-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----")
USER_PATH_RE = re.compile(r"/(?:home|Users)/[A-Za-z0-9._-]+/")
CRED_LINE_RE = re.compile(
    r"^\s*(?:FTP|Admin)\s+Password\s*:\s*(\S.*?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
PLACEHOLDER_VALUES = {
    "your-ftp-password",
    "your-strong-admin-password",
    "change-me",
    "changeme",
    "example",
    "placeholder",
    "<password>",
    "xxx",
}

FORBIDDEN_EXACT_PATHS = {
    "data/family.json",
    "family_config.json",
    "family_config.local.json",
}
ALLOWED_SPECIAL_FILES = {
    "secrets/README.md",
    "sources/documents/.gitkeep",
    "sources/obituaries/.gitkeep",
    "sources/photos/README.md",
    "sources/private/.gitkeep",
    "Family_Tree_Starter_Worksheet.docx",
}
FORBIDDEN_PREFIXES = (
    "data/private/",
    "secrets/",
    "sources/documents/",
    "sources/obituaries/",
    "sources/photos/",
    "sources/private/",
    "sources/raw_html/",
    "website/",
    "incoming_submissions/",
)
FORBIDDEN_EXTENSIONS = {
    ".ged",
    ".gedcom",
    ".pdf",
    ".doc",
    ".docx",
    ".key",
    ".pem",
}
SKIP_CRED_SCAN_PATHS = {
    "README.md",
    "secrets/README.md",
    "scripts/privacy_check.py",
}


def is_deceased(person):
    if person.get("death"):
        return True
    years = [int(y) for y in YEAR_RE.findall(person.get("birth", ""))]
    return bool(years and min(years) < 1926)


def is_forbidden_git_path(rel_path):
    """Return a reason string if rel_path must never be committed, else None."""
    norm = rel_path.replace("\\", "/").lstrip("./")
    if norm in ALLOWED_SPECIAL_FILES:
        return None
    if norm in FORBIDDEN_EXACT_PATHS:
        return f"private file ({norm})"
    for prefix in FORBIDDEN_PREFIXES:
        if norm.startswith(prefix):
            return f"private/generated directory ({prefix})"

    name = Path(norm).name
    lower_name = name.lower()
    if lower_name.endswith(".local.json"):
        return "local config override (*.local.json)"
    if lower_name == ".env" or lower_name.startswith(".env."):
        return "environment secret file (.env*)"
    if fnmatch.fnmatch(lower_name, "*password*.txt"):
        return "password file (*password*.txt)"
    if fnmatch.fnmatch(lower_name, "*credentials*.txt"):
        return "credentials file (*credentials*.txt)"

    ext = Path(norm).suffix.lower()
    if ext in FORBIDDEN_EXTENSIONS:
        return f"disallowed binary/export extension ({ext})"
    return None


def load_blocklist(base_dir):
    bl_path = Path(base_dir) / "secrets" / "blocklist.txt"
    if not bl_path.is_file():
        return []
    terms = []
    for line in bl_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        terms.append(s)
    return terms


def _staged_files(base_dir):
    proc = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"],
        cwd=base_dir,
        capture_output=True,
        check=True,
    )
    raw = proc.stdout.decode("utf-8", errors="surrogateescape")
    return [p for p in raw.split("\0") if p]


def _read_staged_blob(base_dir, rel_path):
    proc = subprocess.run(
        ["git", "show", f":{rel_path}"],
        cwd=base_dir,
        capture_output=True,
        check=True,
    )
    data = proc.stdout
    # Skip binary blobs
    if b"\x00" in data[:8192]:
        return None
    return data.decode("utf-8", errors="ignore")


def check_git(base_dir=BASE_DIR):
    base_dir = Path(base_dir)
    issues = []
    try:
        staged = _staged_files(base_dir)
    except subprocess.CalledProcessError as exc:
        print(f"PRIVACY CHECK FAILED: could not inspect staged files ({exc}).", file=sys.stderr)
        return False

    if not staged:
        print("Privacy check (git): no staged files to scan — OK.")
        return True

    blocklist = load_blocklist(base_dir)
    for rel_path in staged:
        reason = is_forbidden_git_path(rel_path)
        if reason:
            issues.append(f"[PATH] {rel_path}: {reason}")
            continue

        text = _read_staged_blob(base_dir, rel_path)
        if text is None:
            continue

        if PRIVATE_KEY_RE.search(text):
            issues.append(f"[SECRET] {rel_path}: contains private key block header")

        norm = rel_path.replace("\\", "/").lstrip("./")
        if norm not in SKIP_CRED_SCAN_PATHS:
            for m in CRED_LINE_RE.finditer(text):
                val = m.group(1).strip().strip("\"'").lower()
                if val and val not in PLACEHOLDER_VALUES:
                    issues.append(f"[SECRET] {rel_path}: contains non-placeholder password line")
                    break

        if norm != "scripts/privacy_check.py":
            m_path = USER_PATH_RE.search(text)
            if m_path:
                issues.append(f"[PATH-LEAK] {rel_path}: contains local absolute user path '{m_path.group(0)}'")

        lower_text = text.lower()
        for term in blocklist:
            if term.lower() in lower_text:
                issues.append(f"[BLOCKLIST] {rel_path}: matches blocked term from secrets/blocklist.txt")
                break

    if issues:
        print("PRIVACY CHECK (GIT) FAILED:", file=sys.stderr)
        for item in issues:
            print(f"  - {item}", file=sys.stderr)
        return False

    print(f"Privacy check (git): scanned {len(staged)} staged file(s) — PASS.")
    return True


def check_build(
    base_dir=BASE_DIR,
    web_dir=None,
    people=None,
    passphrase=None,
    admin_password=None,
    is_demo_sample=False,
):
    base_dir = Path(base_dir)
    web_dir = Path(web_dir) if web_dir is not None else base_dir / "website"
    issues = []

    if not web_dir.is_dir():
        print(f"PRIVACY CHECK (BUILD) FAILED: {web_dir} does not exist.", file=sys.stderr)
        return False

    # 1. Required privacy & access-control files
    for rel in ("robots.txt", ".htaccess", "api/.htaccess", "submissions/.htaccess"):
        if not (web_dir / rel).is_file():
            issues.append(f"[MISSING] website/{rel} is missing")

    # 2. Ensure no file from sources/private/ was copied into website/
    priv_dir = base_dir / "sources" / "private"
    if priv_dir.is_dir():
        priv_names = {
            f.name.lower()
            for f in priv_dir.rglob("*")
            if f.is_file() and f.name != ".gitkeep"
        }
        if priv_names:
            for wf in web_dir.rglob("*"):
                if wf.is_file() and wf.name.lower() in priv_names:
                    rel_w = wf.relative_to(web_dir).as_posix()
                    issues.append(f"[PRIVATE-FILE] website/{rel_w} matches a file in sources/private/")

    # 3. Read public rendered text outputs
    scan_targets = {}
    for rel in ("index.html", "review.html", "api/config.php"):
        fp = web_dir / rel
        if fp.is_file():
            scan_targets[rel] = fp.read_text(encoding="utf-8", errors="ignore")

    # 4. Ensure secrets never appear in plaintext
    # (The public demo passphrase may appear only in index.html when --demo runs on sample data.)
    secret_checks = [
        ("passphrase", passphrase),
        ("admin_password", admin_password),
    ]
    for label, secret_val in secret_checks:
        if secret_val and len(secret_val) >= 6:
            low_sec = secret_val.lower()
            for rel, content in scan_targets.items():
                if (
                    label == "passphrase"
                    and is_demo_sample
                    and secret_val == "sample-demo-passphrase"
                    and rel == "index.html"
                ):
                    continue
                if low_sec in content.lower():
                    issues.append(f"[SECRET-LEAK] plaintext {label} detected in website/{rel}")

    # 5. Ensure living relatives' full exact birth dates and residences never leak
    if people:
        public_html_targets = {k: v for k, v in scan_targets.items() if k in ("index.html", "review.html")}
        for pid, p in people.items():
            if is_deceased(p):
                continue
            birth = (p.get("birth") or "").strip()
            for m in FULL_DATE_RE.finditer(birth):
                exact_date = m.group(0)
                for rel, content in public_html_targets.items():
                    if exact_date.lower() in content.lower():
                        issues.append(
                            f"[LIVING-DATE] exact birth date '{exact_date}' for {pid} leaked in website/{rel}"
                        )
            for res in p.get("residences") or []:
                addr = (res.get("address") or "").strip()
                if len(addr) >= 6:
                    for rel, content in public_html_targets.items():
                        if addr.lower() in content.lower():
                            issues.append(
                                f"[LIVING-ADDRESS] residence address for {pid} leaked in website/{rel}"
                            )

    if issues:
        print("PRIVACY CHECK (BUILD) FAILED:", file=sys.stderr)
        for item in issues:
            print(f"  - {item}", file=sys.stderr)
        return False

    print("Privacy check (build): privacy files, private isolation, secrets & living data — PASS.")
    return True


def _load_secret_line(path):
    p = Path(path)
    if not p.is_file():
        return None
    for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if ":" in s and s.lower().startswith("admin password:"):
            return s.split(":", 1)[1].strip()
        return s
    return None


def main():
    ap = argparse.ArgumentParser(description="Run privacy & anti-leak checks.")
    ap.add_argument("--check-git", action="store_true", help="Scan staged Git files for leaks.")
    ap.add_argument("--check-build", action="store_true", help="Scan generated website/ for leaks.")
    args = ap.parse_args()

    if not args.check_git and not args.check_build:
        ap.error("Specify --check-git and/or --check-build")

    ok = True
    if args.check_git:
        ok = check_git(BASE_DIR) and ok
    if args.check_build:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import build_family_tree as bft

        cfg = bft.CONFIG
        pass_path = Path(cfg.get("passphrase_file", "secrets/passphrase.txt"))
        if not pass_path.is_absolute():
            pass_path = BASE_DIR / pass_path
        admin_path = Path(cfg.get("admin_pass_file", "secrets/admin-password.txt"))
        if not admin_path.is_absolute():
            admin_path = BASE_DIR / admin_path

        passphrase = os.environ.get("FAMILY_PASSPHRASE", "").strip() or _load_secret_line(pass_path)
        if not passphrase and bft.IS_SAMPLE_DATA:
            passphrase = "sample-demo-passphrase"
        admin_password = _load_secret_line(admin_path)

        ok = (
            check_build(
                BASE_DIR,
                BASE_DIR / "website",
                people=bft.PEOPLE,
                passphrase=passphrase,
                admin_password=admin_password,
            )
            and ok
        )
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
