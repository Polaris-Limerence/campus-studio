"""Tamper and key-handling regression tests with fresh, disposable keys · Polaris_Limerence."""

import base64
from pathlib import Path
import os
import secrets
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from provenance import (
    BRAND,
    HOME,
    MAGIC,
    MANIFEST,
    SIG,
    TRUST,
    Problem,
    backup_key,
    canonical,
    fingerprint,
    inventory,
    new_key,
    read_json,
    save,
    seal,
    trusted,
    verify,
    verify_asset,
)


class Release(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.folder = self.root / "release"
        self.folder.mkdir()
        self.asset = self.folder / "图书馆 v1.0.blend"
        self.asset.write_bytes(b"BLENDER fake fixture")
        save(self.folder / "CAMPUS.json", canonical({"mark": BRAND}))
        pw = patch("provenance.password", return_value=secrets.token_urlsafe(24).encode())
        pw.start()
        self.addCleanup(pw.stop)
        self.sk = self.root / "test.pem"
        self.pub = self.root / "test.pub"
        self.identity = new_key(self.sk, self.pub)
        self.assertNotEqual(self.identity, fingerprint(trusted(TRUST)))
        self.assertIn(b"BEGIN ENCRYPTED PRIVATE KEY", self.sk.read_bytes()[:60])

    def test_seal_and_portability(self):
        record = seal(self.folder, self.sk)
        self.assertEqual(record["public_key_sha256"], self.identity)
        self.assertEqual(record, verify(self.folder, self.pub, expected=self.identity))
        self.assertEqual({v["path"] for v in record["files"]}, {"CAMPUS.json", self.asset.name})
        self.assertRaises(Problem, seal, self.folder)
        self.assertRaises(Problem, verify, self.folder)
        self.assertRaises(Problem, verify, self.folder, self.pub, False, "0" * 64)
        self.assertRaises(Problem, new_key, self.sk, self.pub)

    def test_change_remove_add(self):
        seal(self.folder, self.sk)
        old = self.asset.read_bytes()
        self.asset.write_bytes(old[:-1] + b"!")
        self.assertRaises(Problem, verify, self.folder, self.pub)
        self.asset.unlink()
        self.assertRaises(Problem, verify, self.folder, self.pub)
        self.asset.write_bytes(old)
        self.assertEqual(verify(self.folder, self.pub)["signature"], "ed25519")
        save(self.folder / "附加文件", "\n")
        self.assertRaises(Problem, verify, self.folder, self.pub)

    def test_detached_asset_and_renaming(self):
        seal(self.folder, self.sk)
        portable = self.root / "receipt"
        portable.mkdir()
        for name in (MANIFEST, SIG):
            save(portable / name, (self.folder / name).read_bytes())
        asset = self.root / "copy-renamed.blend"
        asset.write_bytes(self.asset.read_bytes())
        self.assertEqual(verify_asset(portable, asset, self.pub, self.identity), [self.asset.name])
        asset.write_bytes(b"altered")
        self.assertRaises(Problem, verify_asset, portable, asset, self.pub)
        self.assertRaises(Problem, verify, portable, self.pub)

    def test_signature_and_manifest(self):
        seal(self.folder, self.sk)
        sig = (self.folder / SIG).read_bytes()
        save(self.folder / SIG, base64.b64encode(b"\0" * 64))
        self.assertRaises(Problem, verify, self.folder, self.pub)
        save(self.folder / SIG, sig)
        header = read_json(self.folder / MANIFEST)
        header["tool_version"] = "tampered"
        save(self.folder / MANIFEST, canonical(header))
        self.assertRaises(Problem, verify, self.folder, self.pub)
        (self.folder / SIG).unlink()
        self.assertRaises(Problem, verify, self.folder, self.pub, True)

    def test_unsigned_is_explicit(self):
        seal(self.folder)
        self.assertRaises(Problem, verify, self.folder)
        self.assertEqual(verify(self.folder, allow_unsigned=True)["signature"], "none")
        self.assertRaises(Problem, verify_asset, self.folder, self.asset, self.pub)
        self.assertRaises(Problem, verify, self.folder, self.pub, True, self.identity)
        seal(self.folder, self.sk, replace=True)
        self.assertEqual(verify(self.folder, self.pub)["signature"], "ed25519")
        self.assertRaises(Problem, seal, self.folder, None, False, True)

    def test_sources_and_private_files(self):
        save(self.folder / "SKILL.md", "# Test")
        save(self.folder / ".git" / "config", "not release content")
        self.assertNotIn(".git/config", {r["path"] for r in inventory(self.folder, True)})
        for name, data in [
            ("secret.csk", b"x"),
            ("unknown.txt", MAGIC + b"test"),
            ("id.txt", self.sk.read_bytes()),
            ("private.key", b"x"),
            (".env.local", b"x"),
        ]:
            p = self.folder / name
            save(p, data)
            with self.subTest(name=name), self.assertRaises(Problem):
                seal(self.folder, self.sk, source=True)
            p.unlink()
        save(self.folder / "cache" / "__pycache__" / "temp", "x")
        self.assertRaises(Problem, seal, self.folder, self.sk, True)
        self.assertRaises(Problem, new_key, HOME / "never-create.pem", self.root / "b.pub")
        self.assertFalse((HOME / "never-create.pem").exists())

    def test_verified_zip_includes_only_release(self):
        from zipfile import ZipFile
        from distribute import package

        seal(self.folder, self.sk)
        path = package(self.folder, self.root / "sealed.zip", self.pub, self.identity)
        with ZipFile(path) as archive:
            self.assertEqual(len(archive.infolist()), 4)
            self.assertIn(BRAND.encode(), archive.comment)
            self.assertTrue(all(n.startswith("release/") for n in archive.namelist()))
            self.assertEqual(archive.read("release/" + self.asset.name), self.asset.read_bytes())
        self.assertRaises(Problem, package, self.folder, path, self.pub)
        self.assertRaises(Problem, package, self.folder, self.folder / "nested.zip", self.pub)
        self.asset.write_bytes(b"Changed")
        self.assertRaises(Problem, package, self.folder, self.root / "changed.zip", self.pub)

    def test_backup_and_wrong_passphrase(self):
        other = self.root / "protected-backup.pem"
        self.assertEqual(backup_key(self.sk, other), self.identity)
        seal(self.folder, other)
        self.assertEqual(verify(self.folder, self.pub)["public_key_sha256"], self.identity)
        with patch("provenance.password", return_value=secrets.token_bytes(32)):
            self.assertRaises(Problem, seal, self.folder, other, False, True)

    @unittest.skipUnless(os.name == "nt", "Windows user-protected signing")
    def test_windows_protection(self):
        key = self.root / "win.csk"
        pub = self.root / "windows.pub"
        key_id = new_key(key, pub, windows=True)
        self.assertTrue(key.read_bytes().startswith(MAGIC))
        self.assertEqual(seal(self.folder, key)["public_key_sha256"], key_id)
        self.assertEqual(verify(self.folder, pub)["public_key_sha256"], key_id)


if __name__ == "__main__":
    unittest.main()
