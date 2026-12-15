"""Synthetic final-input controls. No public image or native model is opened."""
import copy
import importlib.util
import json
from pathlib import Path
import unittest

from router_support import sha
spec = importlib.util.spec_from_file_location("final_runner", Path(__file__).with_name("evaluate_final.py"))
final_runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(final_runner)

class FinalInputControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.protocol = json.loads(Path(__file__).with_name("PROTOCOL.json").read_bytes())
        source = cls.protocol["final"]["source_raw_sha256"]
        rows = []
        index = 0
        for label, count in enumerate(cls.protocol["final"]["per_class"]):
            for _ in range(count):
                # Dense two-digit pixels exercise the unchanged native byte cap.
                # Three base-17 digits provide unique synthetic images.
                pixels = [16]*64
                number = index
                for column in range(3):
                    pixels[column], number = number % 17, number // 17
                rows.append(dict(index=index, label=label, pixels=pixels,
                    content_sha256=sha(bytes(pixels)),
                    source_row_sha256=sha(("hepta.digits.uci-final-row.v1|"+source+"|"+str(index)).encode())))
                index += 1
        cls.pool = dict(schema=cls.protocol["final"]["pool_schema"], source_sha256=source, rows=rows)

    def test_complete_synthetic_shape_fits_original_native_byte_cap(self):
        prepared = final_runner.validate_pool(self.pool, self.protocol)
        self.assertEqual(prepared["schema"], "hepta.digits-router.evaluation.v1")
        self.assertEqual(len(prepared["rows"]), 3823)
        raw = (json.dumps(prepared, sort_keys=True, separators=(",", ":"))+"\n").encode()
        self.assertLessEqual(len(raw), 1024*1024)
        self.assertNotEqual(sha(raw), self.protocol["final"]["canonical_pool_sha256"])
        self.assertEqual(set(prepared["rows"][0]), {"index", "label", "pixels"})

    def test_bad_domain_provenance_duplicates_and_order_refused(self):
        for fault in ("bool-index", "bool-label", "bool-pixel", "pixel-range",
                      "content", "provenance", "order", "duplicate", "missing"):
            with self.subTest(fault=fault):
                pool = copy.deepcopy(self.pool)
                row = pool["rows"][0]
                if fault == "bool-index":
                    row["index"] = False
                elif fault == "bool-label":
                    row["label"] = False
                elif fault == "bool-pixel":
                    row["pixels"][0] = False
                elif fault == "pixel-range":
                    row["pixels"][0] = 17
                elif fault == "content":
                    row["content_sha256"] = "0"*64
                elif fault == "provenance":
                    row["source_row_sha256"] = "0"*64
                elif fault == "order":
                    row["index"] = 1
                elif fault == "duplicate":
                    pool["rows"][1]["pixels"] = list(row["pixels"])
                    pool["rows"][1]["content_sha256"] = row["content_sha256"]
                else:
                    pool["rows"].pop()
                with self.assertRaises(ValueError):
                    final_runner.validate_pool(pool, self.protocol)

if __name__ == "__main__":
    unittest.main()
