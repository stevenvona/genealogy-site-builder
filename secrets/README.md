# Local Secrets (Gitignored)

Everything in this directory **except this `README.md`** is ignored by `.gitignore` and blocked by `scripts/privacy_check.py --check-git`.

Never commit real passwords, passphrases, credentials, or personal blocklists.

## Files Used Locally

### 1. `secrets/passphrase.txt` *(optional for sample builds, required for real data)*
Single-line passphrase used to AES-256-GCM encrypt exact birth/marriage dates of living relatives and the full PDF report (`vault/full_report.pdf.enc`).

```text
your private family passphrase here
```

You can also pass this via the `FAMILY_PASSPHRASE` environment variable instead of creating a file.

### 2. `secrets/admin-password.txt` *(auto-generated on first build)*
Password for the admin submission review UI (`website/review.html`). If this file does not exist, `scripts/build_website.py` generates a strong random password with `chmod 600`. Only a salted SHA-256 hash is written to `website/api/config.php`.

```text
Admin Password: your-strong-admin-password
```

### 3. `secrets/ftp-credentials.txt` *(required only for `scripts/ftp_deploy.py`)*
Credentials for Explicit FTPS deployment (or pass a different path via `FTP_CRED_FILE`):

```text
FTP Server: ftp.example.com
FTP & Explicit FTPS Port: 21
FTP Username: your-ftp-username
FTP Password: your-ftp-password
```

### 4. `secrets/blocklist.txt` *(optional, strongly recommended)*
Add sensitive terms (one per line, case-insensitive) such as your real surnames, hometowns, domains, or email addresses. Blank lines and `#` comments are ignored.

```text
# Example local blocklist
MyRealSurname
example-private-domain.com
123 Secret Street
```

When present, `scripts/privacy_check.py --check-git` blocks any commit if a staged file contains any listed term.
