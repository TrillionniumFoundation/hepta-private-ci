"""Observed token offsets and lossless bounded storage, without model dependencies."""
import gzip
import hashlib
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

from artifact_store import ArtifactStore, ARCHIVE_NAMES, METADATA_NAMES, TOKENIZER_NAMES
from mask_fsa import ConstraintError, MaskFSA, TokenBytes
from token_evidence import termination_record


class TokenEvidenceTests(unittest.TestCase):
    def test_actual_token_lengths_and_terminal_only_zero_advance(self):
        machine = MaskFSA("'_ _'", TokenBytes({1: b"'", 2: b"a ", 3: b"b'"}), [99])
        record = termination_record(machine, [1, 2, 3, 99], "'a b'", "a"*64)
        self.assertEqual(record, {
            "schema": "hepta.ndu.ascii-mask-termination.v1",
            "mask_sha256": hashlib.sha256(b"'_ _'").hexdigest(),
            "raw_text_sha256": hashlib.sha256(b"'a b'").hexdigest(),
            "token_table_sha256": "a"*64, "maximum_new_tokens": 6,
            "terminal_eos_id": 99, "steps": [[1, 0, 1], [2, 1, 3], [3, 3, 5], [99, 5, 5]],
        })
        for ids, text in (([1, 2, 3], "'a b'"), ([99], "'a b'"), ([1, 2, 3, 99], "a b")):
            with self.assertRaises(ConstraintError):
                termination_record(machine, ids, text, "a"*64)

    def test_table_identity_must_be_explicit(self):
        machine = MaskFSA("a", TokenBytes({1: b"a"}), [99])
        for identity in (None, "", "A"*64, "g"*64):
            with self.assertRaises(ConstraintError):
                termination_record(machine, [1, 99], "a", identity)


class ArtifactStoreTests(unittest.TestCase):
    def make_store(self, root, **kwargs):
        for name in (*METADATA_NAMES, *TOKENIZER_NAMES):
            (root/name).write_bytes((name+"\n").encode())
        (root/"model_cache").mkdir()
        (root/"model_cache"/"weights.bin").write_bytes(b"must never be archived")
        return ArtifactStore(root, **kwargs)

    def test_multipart_gzip_roundtrip_preserves_all_ties_and_original_members(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            store = self.make_store(root, part_bytes=64, maximum_parts=64)
            row = {"packet_index": 0, "experimental_split": "train", "action": "initial",
                   "raw_text": "'a b'", "token_observations": [
                       {"support_token_ids": list(range(300)), "post_warper_scores": [1.25]*300}]}
            store.ensure_next_record_capacity()
            index = store.write_record(0, row)
            artifact = index["record_artifact"]
            self.assertGreater(len(artifact["parts"]), 1)
            packed = b"".join((root/part["name"]).read_bytes() for part in artifact["parts"])
            raw = gzip.decompress(packed)
            self.assertEqual(json.loads(raw), row)
            self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()),
                             (artifact["decoded_bytes"], artifact["decoded_sha256"]))
            self.assertEqual((len(packed), hashlib.sha256(packed).hexdigest()),
                             (artifact["compressed_bytes"], artifact["compressed_sha256"]))
            result = store.refresh_archives()
            self.assertEqual([record["name"] for record in result["archives"]], list(ARCHIVE_NAMES))
            originals, seen = json.loads((root/"ORIGINAL_ARTIFACT_MANIFEST.json").read_text()), {}
            for archive in result["archives"]:
                with tarfile.open(root/archive["name"], "r:gz") as handle:
                    self.assertEqual(handle.getnames(), archive["members"])
                    for member in handle.getmembers():
                        self.assertNotIn(member.name, seen)
                        seen[member.name] = handle.extractfile(member).read()
            self.assertEqual(set(seen), {item["name"] for item in originals["files"]}
                             | {"ORIGINAL_ARTIFACT_MANIFEST.json"})
            for item in originals["files"]:
                self.assertEqual(seen[item["name"]], (root/item["name"]).read_bytes())
            self.assertTrue(all("model_cache" not in name for name in seen))

    def test_failed_record_keeps_partial_bytes_without_an_index(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            store = self.make_store(root, part_bytes=16, maximum_parts=1)
            row = {"packet_index": 0, "experimental_split": "train", "action": "initial",
                   "payload": list(range(1000))}
            with self.assertRaisesRegex(ValueError, "part capacity"):
                store.write_record(0, row)
            self.assertEqual([(name, (root/name).stat().st_size) for name in store.record_names],
                             [("RECORD_000.json.gz.part000", 16)])
            result = store.refresh_archives()
            self.assertIn("RECORD_000.json.gz.part000", [name for row in result["archives"] for name in row["members"]])

    def test_decoded_bound_and_capacity_fail_before_a_complete_record(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            store = self.make_store(root, decoded_limit=10)
            with self.assertRaisesRegex(ValueError, "decoded-byte"):
                store.write_record(0, {"packet_index": 0, "action": "initial", "experimental_split": "train"})
            self.assertTrue(store.record_names)
            small = ArtifactStore(root, part_bytes=64, maximum_parts=100, archive_bytes=12000)
            with self.assertRaisesRegex(ValueError, "exhausted"):
                small.ensure_next_record_capacity()


if __name__ == "__main__":
    unittest.main()
