"""Genesis Memory Vault: encrypted, local-first personal knowledge storage."""
import argparse
import base64
import getpass
import json
import os
from pathlib import Path
import sqlite3
from datetime import datetime, timezone
import hashlib
import uuid
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

DEFAULT = Path.home() / ".local/share/genesis-memory-vault/vault.sqlite3"
SCHEMA = "genesis-memory-vault/v1"
def now():
    return datetime.now(timezone.utc).isoformat()

def cipher(password, salt):
    if not password:
        raise ValueError("Password cannot be empty.")
    key = Scrypt(salt=salt, length=32, n=2**17, r=8, p=1).derive(password.encode())
    return Fernet(base64.urlsafe_b64encode(key))

class Vault:
    def __init__(self, filename, password, create=False):
        self.path = Path(filename).expanduser()
        if create:
            self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
        elif not self.path.is_file():
            raise ValueError("Vault not found; use init first.")
        self.conn = sqlite3.connect(self.path)
        try:
            if create:
                self.conn.executescript("CREATE TABLE meta (key TEXT PRIMARY KEY, value BLOB NOT NULL); CREATE TABLE records (id TEXT PRIMARY KEY, payload BLOB NOT NULL);")
                salt = os.urandom(16)
                self.f = cipher(password, salt)
                self.conn.executemany("INSERT INTO meta VALUES (?,?)", [("salt",salt), ("verify",self.f.encrypt(SCHEMA.encode()))])
                self.conn.commit()
            else:
                meta = dict(self.conn.execute("SELECT key,value FROM meta"))
                self.f = cipher(password, meta["salt"])
                if self.f.decrypt(meta["verify"]) != SCHEMA.encode():
                    raise ValueError("Unsupported vault format.")
        except InvalidToken:
            self.conn.close()
            raise ValueError("Incorrect password or corrupted vault.") from None
        except Exception:
            self.conn.close()
            raise
    def close(self):
        self.conn.close()
    def encode(self, record):
        return self.f.encrypt(json.dumps(record, ensure_ascii=False).encode())
    def rows(self):
        for ident, payload in self.conn.execute("SELECT id,payload FROM records ORDER BY rowid"):
            record = json.loads(self.f.decrypt(payload))
            if record["id"] != ident:
                raise ValueError("Record integrity mismatch.")
            yield record
    def add(self, text, title="", source="manual", role="note", source_id=None, created=None):
        if not isinstance(text,str) or not text.strip():
            return False
        ident = hashlib.sha256((source+":"+source_id).encode()).hexdigest() if source_id else uuid.uuid4().hex
        record = dict(id=ident, text=text, title=title, source=source, role=role, created=created, imported=now())
        with self.conn:
            cur = self.conn.execute("INSERT OR IGNORE INTO records VALUES (?,?)", (ident,self.encode(record)))
        return cur.rowcount == 1
    def search(self, query):
        words = query.casefold().split()
        return [r for r in self.rows() if all(w in (r["title"]+" "+r["text"]).casefold() for w in words)]
    def delete(self, ident):
        with self.conn:
            return self.conn.execute("DELETE FROM records WHERE id=?", (ident,)).rowcount
    def update(self, ident, text):
        if not text.strip():
            raise ValueError("Empty text.")
        for r in self.rows():
            if r["id"] == ident:
                r["text"] = text
                r["edited"] = now()
                with self.conn:
                    self.conn.execute("UPDATE records SET payload=? WHERE id=?", (self.encode(r),ident))
                return True
        return False
    def backup(self, target):
        target = Path(target).expanduser()
        fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        with sqlite3.connect(target) as dest:
            self.conn.backup(dest)
    def import_chatgpt(self, path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data,list):
            raise ValueError("Expected a ChatGPT conversations JSON array.")
        count = 0
        for convo in data:
            if not isinstance(convo,dict):
                continue
            mapping = convo.get("mapping")
            if not isinstance(mapping,dict):
                continue
            # Preserve all textual user/assistant branches, not only the selected branch.
            for node_id, node in mapping.items():
                msg = (node or {}).get("message") or {}
                role = (msg.get("author") or {}).get("role")
                if role not in ("user","assistant"):
                    continue
                parts = (msg.get("content") or {}).get("parts") or []
                text = "\n".join(p for p in parts if isinstance(p,str))
                sid = str(convo.get("id") or convo.get("conversation_id") or "unknown") + ":" + str(msg.get("id") or node_id)
                count += self.add(text, str(convo.get("title") or ""), "chatgpt", role, sid, msg.get("create_time"))
        return count

def private_write(path, data):
    fd = os.open(Path(path).expanduser(), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as f:
        json.dump(data,f,ensure_ascii=False,indent=2)
        f.write("\n")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--vault", type=Path, default=DEFAULT)
    sub = p.add_subparsers(dest="action", required=True)
    sub.add_parser("init")
    add = sub.add_parser("add"); add.add_argument("--title",default=""); add.add_argument("text",nargs="?")
    imp = sub.add_parser("import-chatgpt"); imp.add_argument("file")
    search = sub.add_parser("search"); search.add_argument("query")
    sub.add_parser("list")
    delete = sub.add_parser("delete"); delete.add_argument("id")
    update = sub.add_parser("update"); update.add_argument("id")
    export = sub.add_parser("export"); export.add_argument("file"); export.add_argument("--query"); export.add_argument("--plaintext",action="store_true",required=True,help="Acknowledge unencrypted export")
    backup = sub.add_parser("backup"); backup.add_argument("file")
    args = p.parse_args()
    os.umask(0o077)
    password = getpass.getpass("Vault password: ")
    if args.action=="init" and password != getpass.getpass("Repeat password: "):
        p.error("Passwords differ.")
    if args.action=="init" and len(password)<12:
        p.error("Use at least 12 characters; a long unique passphrase is recommended.")
    vault = None
    try:
        vault = Vault(args.vault,password,create=args.action=="init")
        if args.action=="init":
            print("Encrypted vault initialized.")
        elif args.action=="add":
            print("Added." if vault.add(args.text if args.text is not None else input("Memory: "), args.title) else "No text added.")
        elif args.action=="import-chatgpt":
            print(f"Imported {vault.import_chatgpt(args.file)} new records.")
        elif args.action in ("search","list"):
            print(json.dumps(vault.search(args.query) if args.action=="search" else list(vault.rows()),ensure_ascii=False,indent=2))
        elif args.action=="delete":
            if input("Delete record? Type DELETE: ")=="DELETE":
                print(f"Deleted {vault.delete(args.id)} record(s).")
        elif args.action=="update":
            print("Updated." if vault.update(args.id,input("Replacement text: ")) else "Record not found.")
        elif args.action=="backup":
            vault.backup(args.file); print("Encrypted database backup created.")
        elif args.action=="export":
            records = vault.search(args.query) if args.query is not None else list(vault.rows())
            private_write(args.file, {"schema":SCHEMA,"exported":now(),"records":records})
            print("Plaintext export created. Keep it private.")
    except (ValueError,OSError,sqlite3.Error,InvalidToken,KeyError) as e:
        p.exit(1,f"Error: {e}\n")
    finally:
        if vault: vault.close()

if __name__=="__main__":
    main()
