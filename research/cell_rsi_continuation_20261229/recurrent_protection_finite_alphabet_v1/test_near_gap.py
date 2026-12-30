from decimal import Decimal as D
import hashlib
import json
from pathlib import Path
import unittest

from .near_gap_analysis import parameter_comparison


class NearGapTests(unittest.TestCase):
    def test_source_and_original_v1_dependencies_retain_exact_identity(self):
        root = Path(__file__).parent
        identity = json.loads((root / "UPSTREAM_SOURCE_IDENTITY.json").read_text())
        self.assertEqual(identity["source_commit"], "7fe83f1b372419ed3cf69f3e33bc6d4a9599c06c")
        for item in identity["files"]:
            data = (root / item["local_snapshot"]).read_bytes()
            self.assertEqual(len(data), item["bytes"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), item["sha256"])
            self.assertEqual(hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest(),
                             item["git_blob"])

    def test_threshold_sides_and_source_literal_remainder_bound(self):
        comparisons = parameter_comparison()
        self.assertEqual([item["near_branch_high_precision"] for item in comparisons],
                         [False, True, True, False])
        for item in comparisons:
            with self.subTest(label=item["label"]):
                self.assertEqual(item["near_branch_high_precision"], item["near_branch_binary64_reference"])
                self.assertGreater(D(item["one_sixth_literal_error"]), 0)
                self.assertGreater(D(item["ideal_rational_p3_remainder"]), 0)
                self.assertGreater(D(item["source_p3_factor_error"]),
                                   D(item["ideal_rational_p3_remainder"]))
                self.assertLessEqual(D(item["source_p3_factor_error"]),
                                     D(item["factor_total_upper_bound"]))
                difference = D(item["intrinsic_g_truncation_difference"])
                if item["near_branch_high_precision"]:
                    self.assertGreater(difference, 0)
                    self.assertLessEqual(difference, D(item["intrinsic_g_upper_bound"]))
                    self.assertGreater(D(item["source_minus_ode_boundary_at_ready_zero"]), 0)
                else:
                    self.assertEqual(difference, 0)
                    self.assertLess(abs(D(item["ode_g_minus_source_g_evaluation"])), D("1e-100"))
                self.assertLess(float.fromhex(item["binary64_formula_vs_expm_max_abs"]), 2e-14)
                self.assertFalse(item["actual_torch_model_executed"])


if __name__ == "__main__":
    unittest.main()
