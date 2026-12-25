"""Online ordinal/index storage checks; all records are artificial."""
import gzip
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from online_artifact_store import ArtifactStore


class OnlineArtifactTests(unittest.TestCase):
    def row(self, refine=False):
        return {"record_ordinal": 10+int(refine), "slot": 5, "policy": "always_initial/raw",
                "packet_index": 65, "experimental_split": "sealed_test",
                "action": "refine" if refine else "initial", "synthetic_payload": list(range(120))}

    def test_sparse_slot_record_roundtrip_retains_all_identity_fields(self):
        with tempfile.TemporaryDirectory() as temporary:
            root, row = Path(temporary), self.row()
            store = ArtifactStore(root, part_bytes=128)
            index = store.write_record(row["record_ordinal"], row)
            artifact = index["record_artifact"]
            raw = b"".join((root/part["name"]).read_bytes()
                           for part in artifact["parts"])
            self.assertGreater(len(artifact["parts"]), 1)
            self.assertEqual(hashlib.sha256(raw).hexdigest(), artifact["compressed_sha256"])
            decoded = gzip.decompress(raw)
            self.assertEqual(hashlib.sha256(decoded).hexdigest(), artifact["decoded_sha256"])
            self.assertEqual(json.loads(decoded), row)
            self.assertEqual({key: index[key] for key in row if key != "synthetic_payload"},
                             {key: row[key] for key in row if key != "synthetic_payload"})
            self.assertFalse(any(root.glob("RECORD_011.*")))

    def test_wrong_slot_action_split_or_ordinal_fails_before_writing(self):
        for change in ({"record_ordinal": 11}, {"slot": True}, {"slot": 96}, {"action": "copy"},
                       {"packet_index": 66}, {"experimental_split": "train"}):
            with self.subTest(change=change), tempfile.TemporaryDirectory() as temporary:
                row = self.row()
                row.update(change)
                with self.assertRaises(ValueError):
                    ArtifactStore(temporary).write_record(10, row)
                self.assertEqual(list(Path(temporary).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
