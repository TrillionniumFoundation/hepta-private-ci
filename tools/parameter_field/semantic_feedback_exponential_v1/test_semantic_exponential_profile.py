"""Seven frozen functionality groups. No fixture or numerical API runs at import."""
from dataclasses import replace
from fractions import Fraction as F
import unittest
import json

import gaussian_dyadic_reference as reference
import semantic_exponential_profile as profile
import semantic_exponential_storage as storage
from semantic_exponential_fixtures import frozen_inputs


class SemanticExponentialTests(unittest.TestCase):
    def exact(self, interval, value):
        self.assertEqual((interval.lo, interval.hi), (value, value))

    def accept(self, data, candidate, *, weights=None, target=None, budget=None):
        return profile.verify_candidate(
            data["parent"], candidate, data["xs"], data["labels"],
            data["weights"] if weights is None else weights,
            data["box"], data["c"],
            data["minimum_retention"] if target is None else target,
            data["minimum_gain"], budget=budget)

    def test_01_exact_semantic_feedback(self):
        data = frozen_inputs()
        row = profile.field_row(data["parent"], F(1, 2), (F(0),), label=0)
        for item in row["gates"]+row["R"]:
            self.exact(item, F(1, 2))
        self.exact(row["Z"][0][0], F(1, 8))
        self.exact(row["Z"][1][0], F(-1, 8))
        self.exact(row["drift"][0], F(0))
        self.exact(row["posterior"][0], F(3, 4))
        self.exact(row["posterior"][1], F(1, 4))
        rational_beta = replace(data["parent"], beta=(F(1, 3), F(1, 3)))
        shifted = profile.field_row(rational_beta, F(0), (F(0),))
        self.exact(shifted["R"][0], F(1, 2))
        stats = profile.parent_statistics(data["parent"], data["xs"],
                                          data["labels"], data["weights"])
        self.assertEqual(stats["W"], data["expected_W"])
        self.assertEqual(stats["L_star"], data["expected_L_star"])
        for actual, expected in zip(stats["g_beta"], data["expected_g_beta"]):
            self.exact(actual, expected)
        for actual_row, expected_row in zip(stats["g_B"], data["expected_g_B"]):
            for actual, expected in zip(actual_row, expected_row):
                self.exact(actual, expected)
        for actual_row, expected_row in zip(stats["raw_counts"], data["expected_raw_counts"]):
            for actual, expected in zip(actual_row, expected_row):
                self.exact(actual, expected)

    def test_02_time_and_shared_gradient(self):
        data = frozen_inputs()
        row = profile.field_row(data["unequal"], F(1), (F(0),))
        self.assertEqual(row["logits"], (F(-1, 8), F(0)))
        self.assertGreater(row["gates"][0].lo, F(7, 15))
        self.assertLess(row["gates"][0].hi, F(1, 2))
        stats = profile.parent_statistics(data["parent"], ((F(1),),), (0,), (F(1),))
        self.assertEqual(stats["L_star"], F(131, 2))
        self.assertLess(stats["g_beta"][0].hi, F(0))
        self.assertGreater(stats["g_beta"][1].lo, F(0))
        self.assertGreater(stats["g_B"][0][1].lo, F(1, 10))
        self.assertLess(stats["g_B"][0][1].hi, F(1, 4))
        self.assertLess(stats["g_B"][1][1].hi, F(0))

    def test_03_accepted_saved_candidate(self):
        data = frozen_inputs()
        packed = storage.write_field_bytes(data["candidate"])
        loaded = storage.read_field_bytes(packed["data"])
        saved = loaded["field"]
        self.assertEqual(saved, data["candidate"])
        self.assertIsNot(saved, data["candidate"])
        self.assertEqual(loaded["canonical_bytes"], packed["data"])
        self.assertTrue(loaded["representation_roundtrip_verified"])
        self.assertFalse(loaded["disk_readback_performed"])
        report = self.accept(data, saved)
        self.assertEqual(report["status"], "accepted", report)
        self.assertTrue(report["accepted"])
        self.assertFalse(report["kept_parent"])
        self.assertIs(report["selected"], saved)
        self.assertEqual(report["nll_decrease_lower"], data["expected_gain_lower"])
        self.assertEqual(report["gradient_error_charge"], F(0))
        self.assertEqual(report["squared_change"], data["expected_change_squared"])
        self.assertEqual(report["omega"], data["expected_omega"])
        self.assertGreaterEqual(report["output_retention_lower"], data["minimum_retention"])
        bound = profile.retention_bound(data["parent"], saved,
                                        data["box"], data["c"])
        self.assertEqual(bound["omega"], F(1, 64))
        self.assertGreaterEqual(bound["output_retention"].lo, F(49, 100))
        self.assertEqual(data["parent"].beta, (F(0), F(0)))
        self.assertFalse(report["stored_bytes_authenticated"])

    def test_04_merit_and_retention_rejections(self):
        data = frozen_inputs()
        merit = self.accept(data, data["adverse"])
        self.assertEqual(merit["status"], "gain_requirement_not_proven")
        self.assertLess(merit["nll_decrease_lower"], F(0))
        self.assertFalse(merit["accepted"])
        self.assertIs(merit["selected"], data["parent"])
        retention = self.accept(data, data["candidate"], target=F(1))
        self.assertEqual(retention["status"], "retention_not_proven")
        self.assertTrue(retention["descent_gate"])
        self.assertFalse(retention["retention_gate"])
        self.assertIs(retention["selected"], data["parent"])
        lost_row = replace(data["parent"], B=((F(1, 8), F(7, 8)), data["parent"].B[1]))
        row_policy = self.accept(data, lost_row)
        self.assertEqual(row_policy["status"], "refused")
        self.assertEqual(row_policy["refusal"]["code"], "coefficient_retention_rejected")
        self.assertIs(row_policy["selected"], data["parent"])


    def test_05_zero_weight_noop(self):
        data = frozen_inputs()
        zero = (F(0), F(0))
        stats = profile.parent_statistics(data["parent"], data["xs"], data["labels"], zero)
        self.assertEqual(stats["status"], "zero_weight")
        self.assertIsNone(stats["g_beta"])
        self.assertIsNone(stats["g_B"])
        self.assertIsNone(stats["L_star"])
        report = self.accept(data, data["candidate"], weights=zero)
        self.assertEqual(report["status"], "zero_weight_noop")
        self.assertFalse(report["accepted"])
        self.assertIsNone(report["nll_decrease_lower"])
        self.assertIs(report["selected"], data["parent"])
        with self.assertRaises(profile.ProfileRefusal):
            profile.parent_statistics(data["parent"], data["xs"], (True, 1), zero)

    def test_06_profile_and_budget_refusals(self):
        data = frozen_inputs()
        parent = data["parent"]
        invalid = (
            (replace(parent, B=((F(3, 4), F(1, 8)), parent.B[1])), "B_simplex"),
            (replace(parent, B=((F(1, 3), F(2, 3)), parent.B[1])), "B_grid"),
            (replace(parent, beta=(0.0, F(0))), "explicit_fraction_required"),
            (replace(parent, sigma=F(0)), "positive_parameter"),
            (replace(parent, p=True), "storage_precision"),
            (replace(parent, beta=(F(1 << 129), F(0))), "input_bits"),
        )
        for field, code in invalid:
            with self.subTest(code=code):
                budget = reference.Budget()
                with self.assertRaises(profile.ProfileRefusal) as caught:
                    profile.field_row(field, F(0), (F(0),), budget=budget)
                self.assertEqual(caught.exception.code, code)
                self.assertGreater(budget.used, 0)
        with self.assertRaises(profile.ProfileRefusal):
            profile.field_row(parent, F(0), (0.0,))
        with self.assertRaises(profile.ProfileRefusal):
            profile.field_row(parent, F(0), (F(0),), label=True)
        with self.assertRaises(profile.ProfileRefusal):
            profile.parent_statistics(parent, data["xs"], data["labels"], (F(-1), F(1)))
        changed_H = replace(data["candidate"], H=((F(-1), F(2)),))
        identity = self.accept(data, changed_H)
        self.assertEqual(identity["status"], "refused")
        self.assertEqual(identity["refusal"]["code"], "fixed_profile_mismatch")
        self.assertIs(identity["selected"], parent)
        huge = replace(parent, beta=(F(70000), F(0)))
        budget = reference.Budget()
        with self.assertRaises(reference.ReferenceRefusal):
            profile.field_row(huge, F(0), (F(0),), budget=budget)
        self.assertGreater(budget.used, 0)
        domain = profile.verify_candidate(
            huge, huge, data["xs"], data["labels"], data["weights"],
            data["box"], data["c"], data["minimum_retention"], data["minimum_gain"])
        self.assertEqual(domain["status"], "inconclusive_numeric")
        self.assertIs(domain["selected"], huge)
        tiny = reference.Budget(limit=1)
        limited = self.accept(data, data["candidate"], budget=tiny)
        self.assertEqual(limited["status"], "inconclusive_numeric")
        self.assertFalse(limited["accepted"])
        self.assertIs(limited["selected"], parent)
        self.assertGreater(limited["budget"]["used"], 0)


    def test_07_strict_storage_roundtrip_and_refusals(self):
        data = frozen_inputs()
        general = replace(data["parent"], beta=(F(1, 3), F(-2, 7)))
        packed = storage.write_field_bytes(general)
        loaded = storage.read_field_bytes(packed["data"])
        self.assertEqual(loaded["field"], general)
        self.assertEqual(loaded["field"].beta, (F(1, 3), F(-2, 7)))
        self.assertEqual(loaded["beta_representation"], "exact_n_over_d")
        self.assertFalse(loaded["stored_bytes_authenticated"])
        self.assertFalse(packed["disk_readback_performed"])
        document = json.loads(packed["data"])
        self.assertEqual(document["beta"][0], ["1", "3"])
        for row, hexes in zip(general.B, loaded["B_binary64_hex"]):
            for value, encoded in zip(row, hexes):
                self.assertEqual(F(*float.fromhex(encoded).as_integer_ratio()), value)
        changes = []
        bad_hex = json.loads(packed["data"])
        bad_hex["B"][0][0]["binary64_hex"] = "0x1.0000000000000p-1"
        changes.append((bad_hex, "B_binary64_mismatch"))
        unreduced = json.loads(packed["data"])
        unreduced["beta"][0] = ["2", "6"]
        changes.append((unreduced, "reduced_fraction_required"))
        extra_key = json.loads(packed["data"])
        extra_key["unknown"] = 1
        changes.append((extra_key, "top_level_schema"))
        for bad, code in changes:
            raw = json.dumps(bad, sort_keys=True, separators=(",", ":")).encode("ascii")
            with self.subTest(code=code):
                work = storage.StorageBudget()
                with self.assertRaises(storage.StorageRefusal) as caught:
                    storage.read_field_bytes(raw, budget=work)
                self.assertEqual(caught.exception.code, code)
                self.assertGreater(caught.exception.receipt["used"], 0)
        noncanonical = b" "+packed["data"]
        duplicate = packed["data"].replace(b'{"B":', b'{"format":"duplicate","B":', 1)
        rejected_bytes = (
            (noncanonical, "canonical_bytes_required"),
            (duplicate, "duplicate_key"),
            (b" "*(storage.MAX_BYTES+1), "byte_budget"),
            (b"["*13+b"]"*13, "depth_budget"),
            (packed["data"].decode("ascii"), "bytes_required"),
        )
        for raw, code in rejected_bytes:
            with self.subTest(code=code):
                with self.assertRaises(storage.StorageRefusal) as caught:
                    storage.read_field_bytes(raw)
                self.assertEqual(caught.exception.code, code)
        with self.assertRaises(storage.StorageRefusal) as caught:
            storage.write_field_bytes(replace(general, p=1))
        self.assertEqual(caught.exception.code, "B_grid")
        for operation, argument in ((storage.write_field_bytes, general),
                                    (storage.read_field_bytes, packed["data"])):
            work = storage.StorageBudget(limit=1)
            with self.assertRaises(storage.StorageRefusal) as caught:
                operation(argument, budget=work)
            self.assertEqual(caught.exception.code, "storage_work_budget")
            self.assertGreater(work.used, 0)


if __name__ == "__main__":
    unittest.main()
