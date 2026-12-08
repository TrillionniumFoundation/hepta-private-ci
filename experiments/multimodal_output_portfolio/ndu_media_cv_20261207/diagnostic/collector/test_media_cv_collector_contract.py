"""Small collector arithmetic/inventory checks; no scientific execution."""

import json
import math
from pathlib import Path
import tempfile
import unittest

from collect_media_cv_replay import (
    checked_norm_report, compare_matrices, inventory, new_reference_submatrix,
    old_reference_submatrix, sha,
)


def gram(vectors):
    return [[math.fsum(a * b for a, b in zip(left, right, strict=True)) for right in vectors]
            for left in vectors]


class CollectorContracts(unittest.TestCase):
    def test_complete_inventory_rejects_missing_extra_or_changed_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "payload").write_bytes(b"original tensor substitute")
            (root / "ALL_FILES.json").write_text(json.dumps({"before_final_result": True,
                "files": {"payload": {"bytes": (root / "payload").stat().st_size, "sha256": sha(root / "payload")}}}))
            (root / "RESULTS.json").write_text("{}")
            pin = sha(root / "ALL_FILES.json")
            self.assertEqual(inventory(root, pin, "RESULTS.json")["declared_files"], 1)
            (root / "unsealed").write_text("extra")
            with self.assertRaises(ValueError):
                inventory(root, pin, "RESULTS.json")
            (root / "unsealed").unlink()
            (root / "payload").write_bytes(b"changed tensor substitute!")
            with self.assertRaises(ValueError):
                inventory(root, pin, "RESULTS.json")
            (root / "payload").unlink()
            with self.assertRaises(ValueError):
                inventory(root, pin, "RESULTS.json")

    def test_cv_roles_anchor_and_norms_against_direct_two_dimensional_vectors(self):
        reference = [(float(i - 8), 1.) for i in range(16)]
        cv = [(float(i - 8) / 10, -1.) for i in range(16)]
        anchor = [(.4, -.2) for _ in range(16)]
        exported = gram(reference + cv + anchor)
        original = gram([(3., 5.)] * 16 + reference + anchor)
        self.assertTrue(compare_matrices(new_reference_submatrix(exported),
                                          old_reference_submatrix(original), "roles differ")["all_exported_numbers_equal"])
        for objective, coefficient in (("risk_only_primary", 0.), ("risk_plus_point05_anchor_supplement", .05)):
            summary, extras, norms, _ = checked_norm_report(exported, objective)
            vectors = {"text_rb": [tuple(x + coefficient * z for x, z in zip(row, a, strict=True))
                                    for row, a in zip(reference, anchor, strict=True)],
                       "media_cv": [tuple(x + coefficient * z for x, z in zip(row, a, strict=True))
                                     for row, a in zip(cv, anchor, strict=True)]}
            dispersion = {}
            for name, values in vectors.items():
                mean = [math.fsum(row[j] for row in values) / 16 for j in range(2)]
                dispersion[name] = math.fsum((row[j] - mean[j]) ** 2 for row in values for j in range(2)) / 15
                self.assertAlmostEqual(summary[name]["sample_dispersion_trace_ddof1"], dispersion[name], places=12)
                direct = [math.hypot(*row) for row in values]
                self.assertEqual(norms[name]["strictly_above_registered_5"], sum(value > 5 for value in direct))
                for observed, expected in zip(norms[name]["norms"], direct, strict=True):
                    self.assertAlmostEqual(observed, expected, places=12)
            self.assertAlmostEqual(extras["media_cv_to_text_rb_dispersion_ratio"],
                                   dispersion["media_cv"] / dispersion["text_rb"], places=14)
            self.assertNotIn("score", summary)


if __name__ == "__main__":
    unittest.main()
