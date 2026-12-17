#!/usr/bin/env python3
"""Offline engineering fixtures only: no network, Torch, GPU or science."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile
sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_transport as v

def digest(data):
    return hashlib.sha256(data).hexdigest()

class Fixture:
    def __init__(self, root, scientific=True, body=None):
        self.root = root
        self.artifacts = root / "artifacts"
        self.artifacts.mkdir()
        self.body = b"fixture evidence only; no scientific result\n" if body is None else body
        members = {p: [] for p in v.PARTS}
        member = "chunks/00000/0000000000.bin"
        members[v.PARTS[0]] = [(member, self.body)]
        self.parts = []
        for name in v.PARTS:
            with zipfile.ZipFile(self.artifacts / name, "x", compression=zipfile.ZIP_STORED) as z:
                for label, body in members[name]:
                    z.writestr(label, body)
            raw = (self.artifacts / name).read_bytes()
            self.parts.append({"path": name, "bytes": len(raw), "sha256": digest(raw),
                               "chunk_count": len(members[name])})
        self.index = {"schema": "hepta-multipart-artifacts-v1", "request_id": v.SCIENCE_ID,
            "artifacts": self.parts, "part_bytes_strictly_below": 30*1024*1024,
            "existing_provider_per_file_cap": 32*1024*1024, "collection_bound": v.CAP,
            "file_count": 1, "unpacked_bytes": len(self.body), "files": [{
                "path": "outputs/step_projection/fixture.txt", "bytes": len(self.body),
                "sha256": digest(self.body), "chunks": [{"artifact": v.PARTS[0],
                    "member": member, "offset": 0, "bytes": len(self.body), "sha256": digest(self.body)}]}]}
        self.delivery = {"schema": "hepta-step-projection-delivery-v1",
            "request_id": v.SCIENCE_ID, "commit": v.COMMIT, "wrapper_sha256": v.SOURCE_SHA,
            "scientific_complete": scientific, "complete": scientific, "scientific_source_reexecuted": False,
            "transport_complete": True, "expected_parts": v.PARTS, "expected_index": v.INDEX,
            "artifact": {"artifacts": self.parts}}
        self.write()
    def write(self):
        (self.artifacts / v.INDEX).write_text(json.dumps(self.index))
        raw = (self.artifacts / v.INDEX).read_bytes()
        self.delivery["artifact"]["index"] = {"path": v.INDEX, "bytes": len(raw), "sha256": digest(raw)}
        (self.artifacts / v.DELIVERY).write_text(json.dumps(self.delivery))
        rows = []
        for name in v.NAMES:
            raw = (self.artifacts / name).read_bytes()
            rows.append({"name": name, "path": str(self.artifacts / name),
                         "bytes": len(raw), "sha256": digest(raw)})
        self.receipt = {"request_id": "offline-fixture", "provider": "colab", "state": "COLLECTED",
            "intent": {"source_sha256": v.SOURCE_SHA, "accelerator": "T4", "timeout": 600,
                       "artifacts": v.NAMES}, "outputs": {"files": rows}}
        self.receipt_path = self.root / "receipt.json"
        self.receipt_path.write_text(json.dumps(self.receipt))
        self.receipt_sha = digest(self.receipt_path.read_bytes())
    def run(self):
        return v.verify(self.artifacts, self.root / "decoded", self.receipt_path,
                        self.receipt_sha, "offline-fixture")

class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.fx = Fixture(self.root)
    def rejects(self):
        with self.assertRaises(v.IntegrityError):
            self.fx.run()
        report = json.loads((self.root / "decoded/transport_integrity.json").read_text())
        self.assertIs(report["integrity_complete"], False)
    def test_valid_round_trip(self):
        report = self.fx.run()
        self.assertTrue(report["integrity_complete"])
        self.assertEqual((self.root / "decoded/outputs/step_projection/fixture.txt").read_bytes(), self.fx.body)
        self.assertEqual(report["artifact_count"], 19)
    def test_empty_file_single_empty_chunk(self):
        zero = self.root / "zero"
        zero.mkdir()
        fixture = Fixture(zero, body=b"")
        result = fixture.run()
        self.assertTrue(result["integrity_complete"])
        self.assertEqual(result["chunk_count"], 1)
        self.assertEqual((zero / "decoded/outputs/step_projection/fixture.txt").read_bytes(), b"")
    def test_string_false_is_not_boolean(self):
        self.fx.delivery["scientific_complete"] = "false"
        self.fx.write()
        self.rejects()
    def test_scientific_failure_is_preserved(self):
        self.fx.delivery["scientific_complete"] = False
        self.fx.delivery["complete"] = False
        self.fx.write()
        report = self.fx.run()
        self.assertTrue(report["integrity_complete"])
        self.assertFalse(report["scientific_complete_reported"])
    def test_external_receipt_anchor(self):
        self.fx.receipt_sha = "0" * 64
        self.rejects()
    def test_part_corruption(self):
        with (self.fx.artifacts / v.PARTS[0]).open("ab") as stream:
            stream.write(b"tampered")
        self.rejects()
    def test_path_traversal(self):
        self.fx.index["files"][0]["path"] = "outputs/../../escape"
        self.fx.write()
        self.rejects()
        self.assertFalse((self.root / "escape").exists())
    def test_offset_gap(self):
        self.fx.index["files"][0]["chunks"][0]["offset"] = 1
        self.fx.write()
        self.rejects()
    def test_false_file_hash_keeps_partial(self):
        self.fx.index["files"][0]["sha256"] = "0"*64
        self.fx.write()
        self.rejects()
        self.assertTrue((self.root / "decoded/.partials/00000.part").is_file())
        self.assertFalse((self.root / "decoded/outputs").exists())
    def test_false_chunk_hash(self):
        self.fx.index["files"][0]["chunks"][0]["sha256"] = "0"*64
        self.fx.write()
        self.rejects()
    def test_zip_unindexed_member(self):
        name = v.PARTS[0]
        with zipfile.ZipFile(self.fx.artifacts / name, "a") as z:
            z.writestr("chunks/unused.bin", b"x")
        raw = (self.fx.artifacts / name).read_bytes()
        self.fx.parts[0].update(bytes=len(raw), sha256=digest(raw))
        self.fx.write()
        self.rejects()
    def test_boolean_count_rejected(self):
        self.fx.index["file_count"] = True
        self.fx.write()
        self.rejects()
    def test_existing_output_not_touched(self):
        output = self.root / "decoded"
        output.mkdir()
        sentinel = output / "keep"
        sentinel.write_text("keep")
        with self.assertRaises(v.IntegrityError):
            self.fx.run()
        self.assertEqual(sentinel.read_text(), "keep")
    def test_metadata_change_after_hash_fails_closed(self):
        original = v.file_hash
        changed = False
        def racing(path, cap, *, keep=False):
            nonlocal changed
            value = original(path, cap, keep=keep)
            if Path(path) == self.fx.artifacts / v.INDEX and keep and not changed:
                changed = True
                with Path(path).open("ab") as stream:
                    stream.write(b" ")
            return value
        v.file_hash = racing
        try:
            self.rejects()
        finally:
            v.file_hash = original
    def test_duplicate_json_keys_rejected(self):
        with self.assertRaises(v.IntegrityError):
            v.json_bytes(b'{"a":1,"a":2}')

if __name__ == "__main__":
    unittest.main(verbosity=2)
