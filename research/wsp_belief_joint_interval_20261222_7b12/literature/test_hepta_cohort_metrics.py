import copy
import importlib.util
import random
import unittest
from pathlib import Path

from hepta_cohort_metrics import compare_paired, exact_mcnemar, join_runs


ROOT = Path(__file__).resolve().parent


def outcome(valid=True, ndu=0.0, content=None):
    result = {"valid": valid, "ndu": ndu}
    if content is not None:
        result.update(strict_success=valid and content, lenient_success=content)
    return result


def pair(i, base=None, candidate=None, block=None):
    return {"sample_id": str(i), "block_id": str(i if block is None else block),
            "base": base or outcome(), "candidate": candidate or outcome()}


def upstream_module():
    path = ROOT / "third_party/wsp_vs_grpo/analysis/fcs.py"
    spec = importlib.util.spec_from_file_location("upstream_fcs", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CohortMetricsTests(unittest.TestCase):
    def test_fixed_base_valid_exposes_regression_hidden_by_repaired_failures(self):
        rows = [pair(0, outcome(True, 1.0), outcome(True, 0.8)),
                pair(1, outcome(True, 1.0), outcome(True, 0.8)),
                pair(2, outcome(False, -1.0), outcome(True, 0.0)),
                pair(3, outcome(False, -1.0), outcome(True, 0.0))]
        r = compare_paired(rows, bootstrap_draws=0)
        self.assertAlmostEqual(r["global_ndu"]["mean"], 0.4)
        self.assertAlmostEqual(r["base_valid_ndu"]["mean"], -0.2)
        self.assertAlmostEqual(r["base_invalid_ndu"]["mean"], 1.0)
        self.assertAlmostEqual(r["ndu_decomposition"]["identity_residual"], 0.0)

    def test_invalid_candidate_keeps_its_failure_penalty(self):
        r = compare_paired([pair(0, outcome(True, 3.0), outcome(False, -7.0))], bootstrap_draws=0)
        self.assertEqual(r["global_ndu"]["mean"], -10)
        self.assertEqual(r["base_valid_ndu"]["n"], 1)
        self.assertEqual(r["validity_transitions"]["base_1_candidate_0"], 1)

    def test_single_block_or_empty_cohort_does_not_claim_confidence(self):
        r = compare_paired([pair(0)], bootstrap_draws=128)
        self.assertIsNone(r["global_ndu"]["ci95"])
        self.assertIsNone(r["base_invalid_ndu"]["mean"])
        self.assertEqual(r["base_invalid_ndu"]["uncertainty_status"], "empty_cohort")

    def test_empty_input_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "no paired"):
            compare_paired([])

    def test_duplicate_id_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            compare_paired([pair(0), pair(0)])

    def test_nan_and_boolean_utilities_are_rejected(self):
        for value in (float("nan"), float("inf"), True, "1.0"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                compare_paired([pair(0, outcome(ndu=value))])

    def test_string_validity_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Boolean"):
            compare_paired([pair(0, outcome(valid="false"))])

    def test_partial_fcs_and_inconsistent_success_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "every model"):
            compare_paired([pair(0, outcome(content=True), outcome())])
        bad = outcome(False, content=True)
        bad["strict_success"] = True
        with self.assertRaisesRegex(ValueError, "FCS requires"):
            compare_paired([pair(0, bad, outcome(content=True))])

    def test_join_uses_ids_and_rejects_missing_ids_or_changed_blocks(self):
        base = [{"sample_id": "a", "block_id": "day1", "outcome": outcome(ndu=1)},
                {"sample_id": "b", "block_id": "day2", "outcome": outcome(ndu=2)}]
        candidate = [{"sample_id": "b", "block_id": "day2", "outcome": outcome(ndu=4)},
                     {"sample_id": "a", "block_id": "day1", "outcome": outcome(ndu=2)}]
        result = compare_paired(join_runs(base, candidate), bootstrap_draws=0)
        self.assertEqual(result["global_ndu"]["mean"], 1.5)
        with self.assertRaisesRegex(ValueError, "different samples"):
            join_runs(base, candidate[:1])
        bad = copy.deepcopy(candidate)
        bad[0]["block_id"] = "day3"
        with self.assertRaisesRegex(ValueError, "block identity"):
            join_runs(base, bad)

    def test_cluster_bootstrap_preserves_shared_block_shocks(self):
        rows = [pair(f"{block}-{i}", outcome(ndu=0), outcome(ndu=(-1 if block < 2 else 1)), block)
                for block in range(4) for i in range(100)]
        result = compare_paired(rows, bootstrap_draws=500, seed=3)
        self.assertEqual(result["global_ndu"]["n_blocks"], 4)
        self.assertEqual(result["global_ndu"], result["base_valid_ndu"])
        lo, hi = result["global_ndu"]["ci95"]
        self.assertLessEqual(lo, -0.5)
        self.assertGreaterEqual(hi, 0.5)
        self.assertEqual(result, compare_paired(rows[::-1], bootstrap_draws=500, seed=3))

    def test_unequal_block_sizes_do_not_silently_change_the_estimand(self):
        rows = [pair("short", outcome(ndu=0), outcome(ndu=10), "short")]
        rows += [pair(f"long-{i}", outcome(ndu=0), outcome(ndu=0), "long") for i in range(9)]
        result = compare_paired(rows, bootstrap_draws=0)
        self.assertEqual(result["global_ndu"]["mean"], 1.0)
        self.assertFalse(result["estimand"]["equal_block_weighting"])
        self.assertEqual(result["estimand"]["block_sizes"], {"long": 9, "short": 1})
        world_rows = [pair("short", outcome(ndu=0), outcome(ndu=10)),
                      pair("long", outcome(ndu=0), outcome(ndu=0))]
        self.assertEqual(compare_paired(world_rows, bootstrap_draws=0)["global_ndu"]["mean"], 5.0)

    def test_sparse_cohort_preserves_zero_mass_blocks_and_withholds_ci(self):
        rows = [pair(i, outcome(valid=i < 2, ndu=0), outcome(ndu=i / 10), i) for i in range(20)]
        result = compare_paired(rows, bootstrap_draws=500, seed=19)
        cohort = result["base_valid_ndu"]
        self.assertEqual(cohort["n_blocks"], 2)
        self.assertEqual(cohort["n_resampling_blocks"], 20)
        self.assertGreater(cohort["zero_cohort_bootstrap_draws"], 0)
        self.assertIsNone(cohort["ci95"])
        self.assertEqual(cohort["uncertainty_status"], "undefined_sparse_cohort_bootstrap_no_interval")
        self.assertAlmostEqual(cohort["mean"], 0.05)
        self.assertAlmostEqual(result["ndu_decomposition"]["identity_residual"], 0.0)

    def test_fcs_accounting_does_not_mislabel_a_lost_correct_answer(self):
        rows = [pair(0, outcome(False, content=True), outcome(True, content=False)),
                pair(1, outcome(True, content=False), outcome(True, content=False))]
        r = compare_paired(rows, bootstrap_draws=0)["fcs"]
        self.assertEqual(r["strict_gain_pp"], 0)
        self.assertEqual(r["lenient_gain_pp"], -50)
        self.assertEqual(r["recoverable_accounting_term_pp"], 50)
        self.assertEqual(r["accounting_flows"]["correct_but_invalid_became_strict"], 0)
        self.assertEqual(r["accounting_flows"]["correct_but_invalid_became_incorrect"], 1)

    def test_no_independent_pair_test_for_repeated_steps(self):
        rows = [pair(i, outcome(True, content=False), outcome(True, content=True), "one_episode")
                for i in range(20)]
        r = compare_paired(rows, bootstrap_draws=0)["fcs"]["fixed_base_valid_strict_change_pp"]
        self.assertIsNone(r["exact_mcnemar_p"])
        self.assertEqual(r["exact_test_status"], "dependent_pairs_use_blocks")

    def test_fcs_parity_with_unmodified_official_code(self):
        upstream = upstream_module()
        rng = random.Random(241)
        rows, official = [], []
        for i in range(317):
            a, b, c, d = (rng.random() < p for p in (0.63, 0.43, 0.89, 0.65))
            rows.append(pair(i, outcome(a, content=b), outcome(c, content=d)))
            source = {"base_parsed": int(a), "base_strict": int(a and b), "base_lenient": int(b)}
            for method in ("grpo", "wsp"):
                source.update({method + "_parsed": int(c), method + "_strict": int(c and d),
                               method + "_lenient": int(d)})
            official.append(source)
        expected = upstream.split(official)[1]
        actual = compare_paired(rows, bootstrap_draws=0)["fcs"]
        for left, right in (("strict_gain", "strict_gain_pp"), ("lenient_gain", "lenient_gain_pp"),
                            ("recovered", "recoverable_accounting_term_pp")):
            self.assertAlmostEqual(expected[left], actual[right], places=10)
        subset = actual["fixed_base_valid_strict_change_pp"]
        self.assertEqual(expected["parsed_subset_n"], subset["n"])
        self.assertAlmostEqual(expected["parsed_subset_change"], subset["mean"], places=10)
        self.assertEqual(expected["parsed_subset_gained"], subset["gained"])
        self.assertEqual(expected["parsed_subset_lost"], subset["lost"])
        self.assertAlmostEqual(expected["parsed_subset_p"], subset["exact_mcnemar_p"], places=15)

    def test_exact_mcnemar_boundary(self):
        self.assertEqual(exact_mcnemar(0, 0), 1)
        self.assertEqual(exact_mcnemar(4, 0), 0.125)
        self.assertEqual(exact_mcnemar(100, 100), 1)
        with self.assertRaises(ValueError):
            exact_mcnemar(-1, 2)


if __name__ == "__main__":
    unittest.main()
