import json
from pathlib import Path
import tempfile
import unittest
from vault import Vault, private_write

class VaultTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/"vault.sqlite3"
        self.v = Vault(self.path,"a long synthetic test passphrase",create=True)
    def tearDown(self):
        self.v.close()
        self.tmp.cleanup()
    def test_lifecycle(self):
        self.assertTrue(self.v.add("Fictional lunar greenhouse","Gardening"))
        r = self.v.search("LUNAR")[0]
        self.assertNotIn(b"lunar greenhouse",self.path.read_bytes())
        self.assertTrue(self.v.update(r["id"],"Updated synthetic fact"))
        self.assertEqual(len(self.v.search("synthetic fact")),1)
        self.assertEqual(self.v.delete(r["id"]),1)
        self.assertEqual(list(self.v.rows()),[])
    def test_wrong_password(self):
        with self.assertRaisesRegex(ValueError,"Incorrect password"):
            Vault(self.path,"wrong password")
    def test_import_and_dedupe(self):
        fixture = Path(__file__).resolve().parents[1]/"examples/chatgpt-fictional.json"
        self.assertEqual(self.v.import_chatgpt(fixture),2)
        self.assertEqual(self.v.import_chatgpt(fixture),0)
        self.assertEqual(len(self.v.search("greenhouse")),2)
    def test_backup_restore(self):
        self.v.add("fictional record")
        backup = self.path.with_name("backup.sqlite3")
        self.v.backup(backup)
        other = Vault(backup,"a long synthetic test passphrase")
        try:
            self.assertEqual(other.search("fictional")[0]["text"],"fictional record")
        finally: other.close()
    def test_export_no_overwrite(self):
        f = self.path.with_name("export.json")
        private_write(f,{"records":[]})
        with self.assertRaises(FileExistsError):
            private_write(f,{"records":[]})

if __name__=="__main__": unittest.main()
