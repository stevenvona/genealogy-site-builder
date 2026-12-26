#!/usr/bin/env python3
"""Config-driven Explicit FTPS deployer for Family-Tree-Template.

Reads credentials from FTP_CRED_FILE env var or config's ftp_cred_file
(default: secrets/ftp-credentials.txt, gitignored) so secrets never appear
in shell arguments, logs, or version control.
"""

import argparse
import ftplib
import json
import os
import ssl
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
LOCAL_WEB = BASE_DIR / "website"
LOCAL_INCOMING = BASE_DIR / "incoming_submissions"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_family_tree as bft

CFG = bft.load_config()


def resolve_cred_file():
    env_path = os.environ.get("FTP_CRED_FILE", "").strip()
    raw = env_path if env_path else CFG.get("ftp_cred_file", "secrets/ftp-credentials.txt")
    p = Path(raw)
    return p if p.is_absolute() else BASE_DIR / p


def load_creds():
    cred_file = resolve_cred_file()
    if not cred_file.is_file():
        print(
            f"ERROR: FTP credentials file not found: {cred_file}\n"
            "Create it using the format in secrets/README.md or set FTP_CRED_FILE.",
            file=sys.stderr,
        )
        sys.exit(1)
    creds = {}
    for line in cred_file.read_text(encoding="utf-8").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            creds[k.strip().lower()] = v.strip()
    return (
        creds["ftp server"],
        int(creds.get("ftp & explicit ftps port", "21")),
        creds["ftp username"],
        creds["ftp password"],
    )


def connect_ftps():
    host, port, user, passwd = load_creds()
    ctx = ssl.create_default_context()
    try:
        ftps = ftplib.FTP_TLS(context=ctx)
        ftps.connect(host, port, timeout=20)
        ftps.auth()
        ftps.login(user, passwd)
        ftps.prot_p()
        print(f"Connected via Explicit FTPS (verified TLS) to {host}:{port}")
        return ftps
    except ssl.SSLError as e:
        print(f"Note: TLS cert hostname notice ({e}); retrying Explicit FTPS with relaxed cert check...")
        ctx2 = ssl.create_default_context()
        ctx2.check_hostname = False
        ctx2.verify_mode = ssl.CERT_NONE
        ftps = ftplib.FTP_TLS(context=ctx2)
        ftps.connect(host, port, timeout=20)
        ftps.auth()
        ftps.login(user, passwd)
        ftps.prot_p()
        print(f"Connected via Explicit FTPS (encrypted) to {host}:{port}")
        return ftps


def ensure_dir(ftps, remote_path):
    parts = [p for p in remote_path.strip("/").split("/") if p]
    orig = ftps.pwd()
    if remote_path.startswith("/"):
        ftps.cwd("/")
    for p in parts:
        try:
            ftps.cwd(p)
        except ftplib.error_perm:
            ftps.mkd(p)
            ftps.cwd(p)
    ftps.cwd(orig)


def cmd_list(remote_dir):
    ftps = connect_ftps()
    try:
        if remote_dir:
            ftps.cwd(remote_dir)
        print("Remote PWD:", ftps.pwd())
        lines = []
        ftps.retrlines("LIST -a", lines.append)
        for line in lines:
            print(" ", line)
    finally:
        ftps.quit()


def cmd_upload(remote_dir):
    if not LOCAL_WEB.is_dir():
        print(f"ERROR: {LOCAL_WEB} does not exist. Run scripts/build_website.py first.", file=sys.stderr)
        sys.exit(1)
    ftps = connect_ftps()
    try:
        if remote_dir and remote_dir != ".":
            ensure_dir(ftps, remote_dir)
            ftps.cwd(remote_dir)
        base_remote = ftps.pwd()
        print(f"Uploading {LOCAL_WEB} -> {base_remote}")

        for item in sorted(LOCAL_WEB.rglob("*")):
            rel = item.relative_to(LOCAL_WEB)
            if (
                ".ratelimit" in rel.parts
                or rel.parts[:2] in (("submissions", "pending"), ("submissions", "approved"), ("submissions", "rejected"))
                or rel.as_posix() == "photos/live_manifest.json"
            ):
                continue
            if item.is_dir():
                ensure_dir(ftps, rel.as_posix())
            else:
                parent_rel = rel.parent.as_posix()
                ftps.cwd(base_remote)
                if parent_rel != ".":
                    ensure_dir(ftps, parent_rel)
                    ftps.cwd(parent_rel)
                with item.open("rb") as fh:
                    ftps.storbinary(f"STOR {item.name}", fh)
                print(f"  Uploaded {rel.as_posix()} ({item.stat().st_size} bytes)")
        print("Upload complete!")
    finally:
        ftps.quit()


def cmd_pull_submissions(remote_dir):
    """Download pending and approved submissions + live portraits without deleting remotely."""
    ftps = connect_ftps()
    try:
        if remote_dir and remote_dir != ".":
            ftps.cwd(remote_dir)
        base_remote = ftps.pwd().rstrip("/")
        total = 0
        for bucket in ("pending", "approved"):
            rdir = f"{base_remote}/submissions/{bucket}"
            ldir = LOCAL_INCOMING / bucket
            ldir.mkdir(parents=True, exist_ok=True)
            try:
                ftps.cwd(rdir)
            except ftplib.error_perm:
                print(f"Remote {rdir} does not exist yet (no {bucket} submissions).")
                continue
            try:
                names = ftps.nlst()
            except ftplib.error_perm:
                names = []
            for name in sorted(names):
                base = name.split("/")[-1]
                if not base or base in (".", "..") or base.startswith("."):
                    continue
                out_path = ldir / base
                with out_path.open("wb") as fh:
                    ftps.retrbinary(f"RETR {base}", fh.write)
                print(f"  Pulled {bucket}/{base} ({out_path.stat().st_size} bytes)")
                total += 1

        live_dir = LOCAL_INCOMING / "live_photos"
        live_dir.mkdir(parents=True, exist_ok=True)
        try:
            ftps.cwd(f"{base_remote}/photos")
            manifest_path = live_dir / "live_manifest.json"
            with manifest_path.open("wb") as fh:
                ftps.retrbinary("RETR live_manifest.json", fh.write)
            print(f"  Pulled photos/live_manifest.json ({manifest_path.stat().st_size} bytes)")
            total += 1
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for entry in (manifest.values() if isinstance(manifest, dict) else []):
                for key in ("photo", "photo_thumb"):
                    rel_p = (entry or {}).get(key, "")
                    base_p = rel_p.split("/")[-1]
                    if not base_p:
                        continue
                    out_p = live_dir / base_p
                    try:
                        with out_p.open("wb") as fh:
                            ftps.retrbinary(f"RETR {base_p}", fh.write)
                        print(f"  Pulled photos/{base_p} ({out_p.stat().st_size} bytes)")
                        total += 1
                    except ftplib.error_perm:
                        if out_p.exists():
                            out_p.unlink()
        except ftplib.error_perm:
            pass
        print(f"Done! Pulled {total} file(s) into {LOCAL_INCOMING} (remote files kept intact).")
    finally:
        ftps.quit()


def main():
    ap = argparse.ArgumentParser(description="Deploy website/ or pull submissions via Explicit FTPS.")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--upload", action="store_true")
    ap.add_argument("--pull-submissions", action="store_true")
    ap.add_argument("--remote-dir", default=CFG.get("ftp_remote_dir", "/"))
    args = ap.parse_args()
    if args.list:
        cmd_list(args.remote_dir)
    elif args.upload:
        cmd_upload(args.remote_dir)
    elif args.pull_submissions:
        cmd_pull_submissions(args.remote_dir)
    else:
        ap.error("Specify --list, --upload, or --pull-submissions")


if __name__ == "__main__":
    main()
