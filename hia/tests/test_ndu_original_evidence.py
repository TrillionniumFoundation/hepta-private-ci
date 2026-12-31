"""Pure data checks; these tests never build or execute an original/native binary."""

import hashlib
import json
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ndu_original_evidence as evidence
import ndu_original_inputs as inputs
import ndu_aggregation_sequence_reader as sequences


class NduOriginalEvidenceTests(unittest.TestCase):
    def test_complete_fixed_input_streams_and_ordered_indexes(self):
        streams, indexes = inputs.build_input_streams()
        for mode, count in (("aggregation", 758), ("preference", 396)):
            name = mode + "-valid.bin"
            raw, index = streams[name], indexes[name]
            rows = evidence.parse_inputs(mode, raw, index)
            self.assertEqual(len(rows), count)
            self.assertEqual([row.ordinal for row in rows], list(range(count)))
            self.assertEqual(len({row.label for row in rows}), count)
            mutations = [raw[:-1], raw + b"\0", bytes([raw[0] ^ 1]) + raw[1:]]
            for changed in mutations:
                with self.subTest(mode=mode, length=len(changed)):
                    with self.assertRaises(evidence.OriginalEvidenceError):
                        evidence.parse_inputs(mode, changed, index)
            for changed in (index[:-1], list(reversed(index)), [index[0]] * count):
                with self.assertRaises(evidence.OriginalEvidenceError):
                    evidence.parse_inputs(mode, raw, changed)

    def test_complete_original_sequence_data_and_rejections(self):
        path = Path(__file__).parent / "fixtures/ndu_original_reader/aggregation-sequence.stdout.bin"
        raw = path.read_bytes()
        self.assertEqual(len(raw), 3512)
        self.assertEqual(hashlib.sha256(raw).hexdigest(),
                         "fb7b455d879201adb19cf3ab68134c7f90c5f91072e977f65ba1a798d45391cc")
        descriptor = b"".join(struct.pack("<5Q", 32, 1, index, 0, 0) for index in range(3))
        bound = evidence.parse_inputs("aggregation-sequence", descriptor, None)
        parsed = evidence.compare_profile_records("aggregation-sequence", bound, raw, raw)
        proofs = sequences.compare_original_profiles(raw, raw)
        self.assertEqual(len(parsed), 3)
        self.assertEqual([proof.updates for proof in proofs], [70000, 32769, 65537])
        self.assertEqual([len(proof.chunks) for proof in proofs], [3, 2, 3])
        for changed in (raw[:-1], raw + b"\0", raw + raw, bytes([raw[0] ^ 1]) + raw[1:]):
            with self.assertRaises(ValueError):
                evidence.compare_profile_records("aggregation-sequence", bound, raw, changed)
            with self.assertRaises(ValueError):
                sequences.compare_original_profiles(raw, changed)

    def test_original_sources_and_framing_keep_distinct_authority(self):
        root = Path(__file__).parent / "fixtures/ndu_original_reference"
        source = json.loads((root / "source-manifest.json").read_bytes())
        self.assertEqual(source["original_product_file_count"], 60)
        self.assertEqual(source["reviewed_framing_file_count"], 5)
        self.assertEqual(len(source["files"]), 65)
        for row in source["files"]:
            raw = (root / row["stored"]).read_bytes()
            self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), (row["bytes"], row["sha256"]))


if __name__ == "__main__":
    unittest.main()
