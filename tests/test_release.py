"""Polirence identity, packaging and file guards. No access to a real owner vault."""

from __future__ import annotations

import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from provenance import (
    BRAND,
    MANIFEST,
    SIG,
    Problem,
    canonical,
    save,
    inventory,
    seal,
    verify,
    verify_asset,
    digest,
    read_json,
)
from polirence_bridge import PIN, CARD, KIT, KIT_SHA, PUBLIC, bundle, identity, verify_proof, operate
from distribute import package


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.folder = self.work / "release"
        self.asset = self.folder / "模型.blend"
        save(self.asset, b"sample")
        save(self.folder / "CAMPUS.json", "{}\n")

    def test_public_card_and_pack_receipt(self):
        card, key = identity(PIN)
        record = json.loads((PUBLIC / (KIT + ".proof.json")).read_bytes())
        body = base64.b64decode(record["payload"])
        key.verify(base64.b64decode(record["signature"]), body)
        self.assertEqual(json.loads(body)["files"][0]["sha256"], KIT_SHA)
        self.assertEqual(card["author"], BRAND)
        with self.assertRaises(Problem):
            identity("f" * 64)

    def test_unsigned_is_explicit(self):
        seal(self.folder)
        with self.assertRaises(Problem):
            verify(self.folder)
        self.assertEqual(verify(self.folder, True)["signature"], "none")
        with self.assertRaises(Problem):
            verify_asset(self.folder, self.asset)
        with self.assertRaises(Problem):
            verify(self.folder, True, PIN)
        with self.assertRaises(Problem):
            seal(self.folder)
        save(self.folder / SIG, "{}")
        with self.assertRaises(Problem):
            verify(self.folder, True)
        with self.assertRaises(Problem):
            seal(self.folder, replace=True)

    def test_no_private_sources(self):
        save(self.folder / "SKILL.md", "example")
        save(self.folder / ".git" / "config", "history")
        self.assertNotIn(".git/config", {r["path"] for r in inventory(self.folder, True)})
        for name, data in [
            ("a.csk", b"x"),
            ("a.dpapi", b"x"),
            ("recovery.txt", b"x"),
            ("a.key", b"x"),
            ("a.txt", b"-----BEGIN PRIVATE KEY-----"),
            ("a.blend", b"CampusStudio-DPAPI-v1"),
            (".env.local", b"x"),
            ("demo.zip.age", b"x"),
        ]:
            with self.subTest(name=name):
                p = self.folder / name
                save(p, data)
                with self.assertRaises(Problem):
                    inventory(self.folder, True)
                p.unlink()
        (self.folder / "Polirence-Owner").mkdir()
        with self.assertRaises(Problem):
            inventory(self.folder, True)

    def test_bundle_must_be_pinned(self):
        with patch("polirence_bridge.subprocess.run") as run:
            with self.assertRaises(Problem):
                bundle(self.asset)
            with self.assertRaises(Problem):
                operate("encrypt", self.asset, self.work / "bad.age", kit=self.asset)
            with self.assertRaises(Problem):
                operate("decrypt", self.asset, self.work / "bad")
            with self.assertRaises(Problem):
                operate("encrypt", self.folder, self.folder / "bad.zip.age")
            with self.assertRaises(Problem):
                operate("sign", self.asset, self.work / "proof.json")
            with self.assertRaises(Problem):
                operate("encrypt", self.asset, self.asset)
            with self.assertRaises(Problem):
                operate("export-recovery", self.asset, self.work / "x")
            run.assert_not_called()

    def test_pack_checks_full_inventory(self):
        seal(self.folder)
        out = package(self.folder, self.work / "release.zip", allow_unsigned=True)
        with zipfile.ZipFile(out) as archive:
            self.assertEqual(len(archive.infolist()), 3)
            self.assertIn(BRAND.encode(), archive.comment)
            self.assertEqual(archive.read("release/模型.blend"), self.asset.read_bytes())
        with self.assertRaises(Problem):
            package(self.folder, out, allow_unsigned=True)
        with self.assertRaises(Problem):
            package(self.folder, self.folder / "in.zip", allow_unsigned=True)
        save(self.asset, b"change")
        with self.assertRaises(Problem):
            package(self.folder, self.work / "changed.zip", allow_unsigned=True)

    def test_offline_proof_and_renamed_file(self):
        # Exercise the public verifier against a temporary isolated Ed25519 fixture, never a production key.
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        private = Ed25519PrivateKey.generate()
        card, _ = identity()

        def fixture(action, source, target, **kwargs):
            self.assertEqual(action, "sign")
            payload = canonical(
                {
                    "format": "Polirence-Proof/v1",
                    "key": PIN,
                    "author": BRAND,
                    "identity_sha256": CARD,
                    "watermark_zip_sha256": card["watermark_zip_sha256"],
                    "kind": "file",
                    "directories": [],
                    "files": [
                        {"path": source.name, "size": source.stat().st_size, "sha256": digest(source)}
                    ],
                }
            )
            save(
                target,
                canonical(
                    {
                        "payload": base64.b64encode(payload).decode(),
                        "signature": base64.b64encode(private.sign(payload)).decode(),
                    }
                ),
            )

        with patch("polirence_bridge.operate", fixture):
            seal(self.folder, self.work / "test-only")
        with self.assertRaises(Problem):
            verify(self.folder)
        with patch("polirence_bridge.identity", return_value=(card, private.public_key())):
            self.assertEqual(verify(self.folder)["signature"], "Polirence-Proof/v1")
            copied = self.work / "renamed.blend"
            save(copied, self.asset.read_bytes())
            self.assertEqual(verify_asset(self.folder, copied), ["模型.blend"])
            save(copied, b"change")
            with self.assertRaises(Problem):
                verify_asset(self.folder, copied)
            extra = self.folder / "extra.txt"
            save(extra, "extra")
            with self.assertRaises(Problem):
                verify(self.folder)
            extra.unlink()
            state = read_json(self.folder / MANIFEST)
            state["tool_version"] = "edited"
            save(self.folder / MANIFEST, canonical(state))
            with self.assertRaises(Problem):
                verify(self.folder, True)
            with self.assertRaises(Problem):
                verify_proof(self.folder / MANIFEST, self.folder / SIG)


if __name__ == "__main__":
    unittest.main()
