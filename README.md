# Genesis Memory Vault

**Own your AI memory, regardless of your AI provider.**

A local-first, open-source prototype by Cary Ortiz focused on user-controlled AI data portability and digital sovereignty.

## v0.1 prototype
- Encrypted SQLite record payloads using Fernet authenticated encryption and a password-derived scrypt key.
- Import textual user and assistant messages from ChatGPT conversation JSON exports, with duplicate prevention.
- Add, search, review, correct and delete records locally.
- Export selected records as portable JSON, with explicit plaintext acknowledgement.
- Create an encrypted SQLite backup and reopen it for recovery.
- No background telemetry, hosted service, API keys or paid service required.

## Quick start
Python 3.10+ and cryptography are required. Create a virtual environment if needed.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python vault.py init
.venv/bin/python vault.py import-chatgpt examples/chatgpt-fictional.json
.venv/bin/python vault.py search greenhouse
.venv/bin/python -m unittest discover -s tests -v
```

Use the locally installed Python and cryptography if available. The default database is outside the repository at ~/.local/share/genesis-memory-vault/vault.sqlite3. Keep your password safe; no recovery key exists. Run python vault.py --help for other commands. For an encrypted backup use python vault.py backup /path/to/new-backup.sqlite3; to verify it use python vault.py --vault /path/to/new-backup.sqlite3 list.

For your real ChatGPT export, extract the ZIP locally and point import-chatgpt at each conversations JSON file. This supports the mapping-based conversation array format only. It does not import attachments, non-text content or platform-specific saved memory settings. All textual branches may be retained. Imported content is an unverified historical record, not necessarily true.

## Privacy model and limitations
The database encrypts individual record payloads, not the entire SQLite file. Record identifiers, record counts and database structure remain visible; Fernet exposes token creation timestamps. Search decrypts records in memory; results and explicit exports are plaintext. Never share passwords, exports, or personal vaults. Avoid putting sensitive text in shell arguments; omit the text argument to use interactive input. Backups retain deleted records; deletion does not guarantee secure erasure on all storage. This is an early prototype, not independently security-audited. Do not rely on it as your sole backup. Export and source import files are plaintext and require separate protection.

Git contains only source, documentation and fictional fixtures. Data is never committed. This project does not automatically send memory to AI providers; manually selected JSON can be loaded into compatible tools after reviewing it.

## Roadmap
- Additional provider adapters and portable JSON re-import
- Browser-based local review dashboard and provenance controls
- Local Ollama retrieval with explicit consent and untrusted-content isolation
- Encrypted scheduled NAS backup with tested restore and retention
- Security review and usability testing
