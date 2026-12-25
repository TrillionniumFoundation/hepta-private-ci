"""Ten fixed saved-value oracles. Source only; no model, I/O or numerical-library import."""
from fractions import Fraction as F
import struct
import unittest
import same_mu_saved_endpoints as core

OBSERVATIONS = []


def ids(values):
    return struct.pack("<" + "q" * len(values), *values)


def table(rows):
    values = [x for row in rows for x in row]
    return struct.pack("<" + "d" * len(values), *values)


def fword(bits):
    return struct.unpack("<d", struct.pack("<Q", bits))[0]


def decoded(pair):
    return F(int(pair[0], 16), int(pair[1], 16))


def payload(before, after, *, train_ids=None, constraint_ids=None, cost0=None, cost1=None):
    n = len(before)
    names = list(range(n)) if train_ids is None else list(train_ids)
    selected = names[:] if constraint_ids is None else list(constraint_ids)
    lookup = {v: i for i, v in enumerate(names)}
    cost0 = [9000.0] * n if cost0 is None else cost0
    cost1 = [9000.0] * n if cost1 is None else cost1
    return dict(train_ids_before=ids(names), train_ids_after=ids(names),
        constraint_ids=ids(selected), baseline_ids=ids(selected),
        metrics_before=table(before), metrics_after=table(after),
        baseline_metrics=table([before[lookup[v]] for v in selected]),
        macs_before=table([[v] for v in cost0]), macs_after=table([[v] for v in cost1]))


def ordinary(moment):
    return [[m, -0.5, 0.5, 0.5] for m in moment]


def audit(data, checkpoint=None):
    work = core.new_work()
    OBSERVATIONS.append(work)
    return core.audit_saved_endpoints(data, work=work, synthetic=True,
        checkpoint=(lambda: None) if checkpoint is None else lambda: checkpoint(work))


class SavedEndpointCases(unittest.TestCase):
    def success_counts(self, work, n, c):
        self.assertTrue(work["completed"])
        self.assertIsNone(work["first_error"])
        expected = dict(input_bytes=96*n+48*c, id_decodes=2*n+2*c,
            word_decodes=10*n, fraction_attempted=12*n+48*c+22,
            comparisons=9*c-7, integer_attempted=2*(9*c-7), encoded_values=11*c+15)
        for key, value in expected.items():
            self.assertEqual(work[key], value, key)
        self.assertEqual(work["fraction_returned"], work["fraction_attempted"])
        self.assertEqual(work["integer_returned"], work["integer_attempted"])

    def test_01_reordered_real_ID_mapping_and_favorable_signs(self):
        before = [[0.5,-0.5,0.5,0.5],[0.75,-0.25,0.75,0.5],[1.0,-0.75,0.25,0.5]]
        after = [[0.25,-0.625,0.25,0.25],[0.375,-0.375,0.375,0.25],
                 [0.5,-0.875,0.125,0.25]]
        result = audit(payload(before, after, train_ids=[30,10,20], constraint_ids=[20,30],
                               cost0=[9000.0]*3, cost1=[4500.0]*3))
        self.assertEqual([row["id"] for row in result["vertices"]], [20,30])
        self.assertEqual(decoded(result["primary"]["initial_moment"]), F(3,4))
        self.assertEqual(decoded(result["primary"]["final_moment"]), F(3,8))
        self.assertEqual([decoded(x) for x in result["primary"]["CE_of_saved_moments_bounds"]],
                         [F(1,10),F(1,5)])
        support = result["support"]
        self.assertEqual(decoded(support["negative_quality"]["maximum"]), F(-1,8))
        self.assertEqual(decoded(support["pixel"]["maximum"]), F(-1535,8192))
        self.assertEqual(support["pixel"]["first_maximizing_id"], 20)
        self.assertEqual(decoded(support["raw_MAC"]["maximum"]), -4500)
        self.assertEqual(decoded(support["MAC_normalization_residual"]["maximum"]), 0)
        self.assertTrue(result["all_four_canonical_constraints"])
        self.assertTrue(result["same_mu_all_strict_CE_gain"])
        self.success_counts(OBSERVATIONS[-1], 3, 2)

    def test_02_same_mu_is_not_difference_of_two_worst_values(self):
        result = audit(payload(ordinary([0.5,1.5]), ordinary([1.5,0.5])))
        self.assertEqual(decoded(result["primary"]["delta_moment"]), 0)
        self.assertEqual(decoded(result["support"]["moment_eta5"]["maximum"]), F(1,512))
        self.assertEqual(decoded(result["worst_same_mu_ratio"]), F(1025,1023))
        bounds = [decoded(x) for x in result["worst_same_mu_CE_of_saved_moments_bounds"]]
        self.assertEqual(bounds, [F(-2,5115), F(-2,5125)])
        separate_worst_before = separate_worst_after = F(1) + F(1,1024)
        self.assertEqual(separate_worst_after-separate_worst_before, 0)
        self.assertFalse(result["all_four_canonical_constraints"])
        self.success_counts(OBSERVATIONS[-1], 2, 2)

    def test_03_primary_population_does_not_replace_constraints(self):
        result = audit(payload(ordinary([1.0,1.0,2.0]), ordinary([1.25,1.25,0.5]),
                               constraint_ids=[0,1]))
        self.assertTrue(result["primary"]["strict_improvement"])
        self.assertEqual(decoded(result["primary"]["moment_ratio"]), F(3,4))
        self.assertEqual(decoded(result["support"]["moment_eta5"]["maximum"]), F(1,4))
        self.assertEqual(decoded(result["worst_same_mu_ratio"]), F(5,4))
        self.assertEqual([decoded(x) for x in result["worst_same_mu_CE_of_saved_moments_bounds"]],
                         [F(-1,20), F(-1,25)])
        self.assertFalse(result["same_mu_all_strict_CE_gain"])
        self.success_counts(OBSERVATIONS[-1], 3, 2)

    def test_04_negative_quality_column_has_cost_sign(self):
        result = audit(payload([[1.0,-0.5,0.5,0.5]], [[0.5,-0.25,0.5,0.5]]))
        self.assertEqual(decoded(result["support"]["negative_quality"]["maximum"]), F(1,4))
        self.assertFalse(result["all_four_canonical_constraints"])
        self.assertTrue(result["same_mu_all_strict_CE_gain"])
        self.success_counts(OBSERVATIONS[-1], 1, 1)

    def test_05_actual_RNE_normalization_collision_keeps_raw_MAC(self):
        raw0 = fword(0x40c1940000000005)
        raw1 = fword(0x40c1940000000006)
        normalized = fword(0x3fe0000000000005)
        # Exact offsets of raw/18000, in ulps at 1/2, are 5120/1125 and 6144/1125.
        # Both lie strictly in the rounding cell (4.5,5.5); no tie is used.
        self.assertTrue(F(9,2) < F(5120,1125) < F(11,2))
        self.assertTrue(F(9,2) < F(6144,1125) < F(11,2))
        result = audit(payload([[1.0,-0.5,0.5,normalized]], [[1.0,-0.5,0.5,normalized]],
                               cost0=[raw0], cost1=[raw1]))
        self.assertTrue(result["all_four_canonical_constraints"])
        self.assertEqual(decoded(result["support"]["mac_over_18000"]["maximum"]), 0)
        self.assertEqual(decoded(result["support"]["raw_MAC"]["maximum"]), F(1,1<<39))
        self.assertEqual(decoded(result["support"]["MAC_normalization_residual"]["maximum"]),
                         -F(1,18000*(1<<39)))
        self.assertFalse(result["support"]["raw_MAC"]["all_nonpositive"])
        self.success_counts(OBSERVATIONS[-1], 1, 1)

    def test_06_smallest_positive_F64_and_exact_ratio(self):
        result = audit(payload(ordinary([fword(1)]), ordinary([1.0])))
        self.assertEqual(decoded(result["primary"]["moment_ratio"]), F(1<<1074))
        self.assertEqual([decoded(x) for x in result["primary"]["CE_of_saved_moments_bounds"]],
                         [F(1-(1<<1074),5), F(1-(1<<1074),5*(1<<1074))])
        self.assertGreater(OBSERVATIONS[-1]["max_fraction_bits"], 1074)
        self.success_counts(OBSERVATIONS[-1], 1, 1)

    def test_07_reordered_final_ID_table_is_rejected_before_values(self):
        data = payload(ordinary([1.0,1.0]), ordinary([1.0,1.0]), constraint_ids=[0])
        data["train_ids_after"] = ids([1,0])
        with self.assertRaisesRegex(ValueError, "endpoint_same_id_order"):
            audit(data)
        work = OBSERVATIONS[-1]
        self.assertFalse(work["completed"])
        self.assertEqual(work["word_decodes"], 0)
        self.assertEqual(work["first_error"]["message"], "endpoint_same_id_order")

    def test_08_changed_baseline_copy_is_rejected_before_values(self):
        data = payload(ordinary([1.0,1.0]), ordinary([1.0,1.0]), constraint_ids=[1])
        data["baseline_metrics"] = table(ordinary([0.5]))
        with self.assertRaisesRegex(ValueError, "endpoint_exact_baseline_copy"):
            audit(data)
        work = OBSERVATIONS[-1]
        self.assertFalse(work["completed"])
        self.assertEqual(work["word_decodes"], 0)
        self.assertEqual(work["first_error"]["message"], "endpoint_exact_baseline_copy")

    def test_09_nonfinite_moment_word_is_a_preserved_failure(self):
        data = payload(ordinary([fword(0x7ff0000000000000)]), ordinary([1.0]))
        with self.assertRaisesRegex(ValueError, "endpoint_finite_word"):
            audit(data)
        work = OBSERVATIONS[-1]
        self.assertFalse(work["completed"])
        self.assertEqual(work["word_decodes"], 1)
        self.assertEqual(work["fraction_attempted"], 0)
        self.assertEqual(work["first_error"]["message"], "endpoint_finite_word")

    def test_10_checkpoint_exception_is_not_an_expected_numeric_return(self):
        def stop(work):
            if work["fraction_attempted"] == 1:
                raise RuntimeError("planned_checkpoint_stop")
        with self.assertRaisesRegex(RuntimeError, "planned_checkpoint_stop"):
            audit(payload(ordinary([1.0]), ordinary([1.0])), checkpoint=stop)
        work = OBSERVATIONS[-1]
        self.assertFalse(work["completed"])
        self.assertEqual((work["fraction_attempted"],work["fraction_returned"]), (1,0))
        self.assertEqual(work["first_error"]["type"], "RuntimeError")
        self.assertEqual(work["first_error"]["message"], "planned_checkpoint_stop")
