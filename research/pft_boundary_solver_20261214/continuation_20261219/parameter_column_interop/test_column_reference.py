"""Independent synthetic oracles only; no actual protected arrays or providers."""
import unittest

import numpy as np

from column_reference import allowed_inputs, assemble, compare_words_after_durable_seal, global_dual, owner_gram, owner_pullback


def synthetic(a, c=None, parent=None):
    c = np.array([[1.5, 0.0], [0.0, 2.5]], dtype="<f8") if c is None else c
    parent = np.zeros((2, 128), dtype="<f4") if parent is None else parent
    return allowed_inputs({"H": a[:2], "P": a[2:], "C": c}, {"parent_two_rows": parent})


def run_two_phases(a, b, parent):
    grams = [owner_gram(a[:, start:start + 64])[0] for start in [0, 64]]
    dual, k, record = global_dual(*grams, b)
    if dual is None:
        return None, record
    partials = [owner_pullback(a[:, start:start + 64], dual, parent[:, start:start + 64]) for start in [0, 64]]
    output, check = assemble(a, b, parent, partials)
    return output, {**record, **check}


class ColumnReferenceTests(unittest.TestCase):
    def test_only_allowed_input_fields_are_materialized(self):
        class AuditMap(dict):
            def __getitem__(self, key):
                reads.append(key)
                if key not in {"H", "P", "C", "parent_two_rows"}:
                    raise AssertionError("Forbidden source field materialized")
                return super().__getitem__(key)
        reads = []
        a = np.zeros((18, 128), dtype="<f8")
        construction = AuditMap(H=a[:2], P=a[2:], C=np.eye(2, dtype="<f8"), dual=object(), proposal_delta=object())
        installation = AuditMap(parent_two_rows=np.zeros((2, 128), dtype="<f4"), installed_two_rows=object())
        allowed_inputs(construction, installation)
        self.assertEqual(reads, ["H", "P", "C", "parent_two_rows"])

    def test_dense_result_matches_independent_SVD_minimum_norm_oracle(self):
        rng = np.random.default_rng(20261219)
        a, b, parent = synthetic(rng.normal(size=(18, 128)).astype("<f8"))
        output, record = run_two_phases(a, b, parent)
        oracle = np.linalg.lstsq(a, b, rcond=None)[0]
        self.assertTrue(record["proposal_gate_passed"])
        self.assertEqual(record["linear_solves_completed"], 1)
        np.testing.assert_allclose(output["U"], oracle, rtol=1e-11, atol=1e-12)
        self.assertLess(np.linalg.norm(a @ output["U"] - b), 1e-11)

    def test_singular_local_grams_can_form_full_rank_global_system(self):
        a = np.zeros((18, 128), dtype="<f8")
        a[np.arange(9), np.arange(9)] = 1
        a[np.arange(9, 18), 64 + np.arange(9)] = 1
        a, b, parent = synthetic(a)
        self.assertEqual(np.linalg.matrix_rank(owner_gram(a[:, :64])[0]), 9)
        self.assertEqual(np.linalg.matrix_rank(owner_gram(a[:, 64:])[0]), 9)
        output, record = run_two_phases(a, b, parent)
        self.assertTrue(record["accepted"])
        np.testing.assert_array_equal(a @ output["U"], b)
        expected = (parent.astype("<f8") + (a.T @ b).T).astype("<f4")
        compared = compare_words_after_durable_seal(output["installed_rows"], expected)
        self.assertTrue(compared["word_identical"])

    def test_global_rank_rejection_performs_no_fallback_solve(self):
        a, b, parent = synthetic(np.zeros((18, 128), dtype="<f8"))
        output, record = run_two_phases(a, b, parent)
        self.assertIsNone(output)
        self.assertFalse(record["accepted"])
        self.assertEqual(record["linear_solves_started"], 0)

    def test_word_comparison_rejects_even_signed_zero_difference(self):
        candidate = np.zeros((2, 128), dtype="<f4")
        reference = candidate.copy()
        reference[0, 0] = np.float32(-0.0)
        self.assertTrue(np.array_equal(candidate, reference))
        record = compare_words_after_durable_seal(candidate, reference)
        self.assertFalse(record["word_identical"])
        self.assertEqual(record["unequal_words"], 1)
        self.assertEqual(record["numerical_max_abs_difference"], 0.0)

    def test_RN64_then_RN32_and_altered_owner_words(self):
        a = np.zeros((18, 64), dtype="<f8"); a[0, 0] = 1
        dual = np.zeros((18, 2), dtype="<f8"); dual[0, 0] = 2.0 ** -24
        parent = np.zeros((2, 64), dtype="<f4"); parent[0, 0] = 1
        u, words, info = owner_pullback(a, dual, parent)
        self.assertEqual(words[0, 0].view("<u4"), np.float32(1).view("<u4"))
        a_all = np.concatenate([a, a], axis=1)
        parent_all = np.concatenate([parent, parent], axis=1)
        broken = words.copy(); broken[0, 0] = np.nextafter(broken[0, 0], np.float32(2))
        with self.assertRaisesRegex(ValueError, "Owner words"):
            assemble(a_all, np.zeros((18, 2), dtype="<f8"), parent_all, [(u, words), (u, broken)])

    def test_real_equivalence_does_not_imply_float_reduction_identity(self):
        large, one = np.float64(2 ** 54), np.float64(1)
        sequential = ((large + one) + one) + one
        grouped = large + ((one + one) + one)
        self.assertNotEqual(sequential, grouped)
        self.assertEqual(grouped - sequential, 4.0)


if __name__ == "__main__":
    unittest.main()
