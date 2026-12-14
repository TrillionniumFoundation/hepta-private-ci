"""Synthetic arithmetic/protocol counterexamples, never empirical RSI evidence."""

from dataclasses import replace
from fractions import Fraction
import hashlib
import math
import unittest

from evaluate import Observation, Protocol, SCALE, confidence_gate, evaluate, panel_identity


def identity(text):
    return hashlib.sha256(text.encode()).hexdigest()


def fixture(clusters=100, effect_q=0):
    protocol = Protocol(
        baseline_editor=identity("editor-zero"), evolved_editor=identity("editor-one"),
        evaluator=identity("frozen-evaluator"), information_profile=identity("information"),
        budget_profile=identity("work-budget"), panel_digest=identity("fixed-panel"),
        cluster_ids=tuple(f"cluster-{i}" for i in range(clusters)),
        target_stages=("initial", "mature"), max_work_units=1000,
        independent_clusters_declared=True, confirmation_unused_for_selection_declared=True,
    )
    rows = []
    for cluster in protocol.cluster_ids:
        for stage in protocol.target_stages:
            baseline = 200000 if stage == "initial" else 600000
            for editor in (protocol.baseline_editor, protocol.evolved_editor):
                rows.append(Observation(
                    cluster_id=cluster, target_stage=stage,
                    target_digest=identity("fixed-target-" + stage),
                    input_digest=identity("input-" + cluster + stage),
                    source_digest=identity("sampling-manifest-" + cluster),
                    editor_digest=editor, evaluator=protocol.evaluator,
                    information_profile=protocol.information_profile,
                    budget_profile=protocol.budget_profile, panel_digest=protocol.panel_digest,
                    unedited_score_q=baseline - 50000,
                    score_q=baseline + (effect_q if editor == protocol.evolved_editor else 0),
                    work_units=800, complete_cost_declared=True,
                ))
    protocol = replace(protocol, panel_digest=panel_identity(rows))
    return protocol, [replace(row, panel_digest=protocol.panel_digest) for row in rows]


class EditorComparisonTests(unittest.TestCase):
    def test_target_progress_and_stage_interaction_are_not_overall_editor_gain(self):
        protocol, rows = fixture(2)
        result = evaluate(protocol, rows)
        self.assertEqual(result["mean_delta_exact"], [0, 1])
        self.assertEqual(result["verdict"], "INCONCLUSIVE")
        self.assertGreater(rows[3].score_q - rows[0].score_q, 0)
        varied = [replace(r, score_q=r.score_q + (300000 if r.target_stage == "initial" else -100000))
                  if r.editor_digest == protocol.evolved_editor else r for r in rows]
        result = evaluate(protocol, varied)
        self.assertEqual(result["mean_delta_exact"], [1, 10])
        self.assertEqual(result["stage_effects"]["initial"]["mean_delta_exact"], [3, 10])
        self.assertEqual(result["stage_effects"]["mature"]["mean_delta_exact"], [-1, 10])
        self.assertEqual(result["editor_by_stage_interaction"], {
            "second_stage": "mature", "first_stage": "initial",
            "second_minus_first_exact": [-2, 5],
            "descriptive_only": True, "statistical_test_performed": False})

    def test_correct_hoeffding_range_and_conditional_positive(self):
        for count, passed in ((100, False), (1000, True)):
            with self.subTest(count=count):
                result = evaluate(*fixture(count, effect_q=100000))
                radius = math.sqrt(2 * math.log(20) / count)
                self.assertAlmostEqual(result["hoeffding_radius"], radius, places=14)
                self.assertGreaterEqual(result["radius_upper_q"] / SCALE, radius)
                self.assertEqual(result["conditional_editor_advantage"], passed)
                exact = Fraction(1, 10) - Fraction(result["radius_upper_q"] + 1, SCALE)
                self.assertEqual(result["conservative_lower_bound_exact"],
                                 [exact.numerator, exact.denominator])
                self.assertTrue(result["fixed_horizon_only"])
                for flag in ("evidence_authenticated", "sampling_independence_verified",
                             "confirmation_reuse_verified", "cost_completeness_verified",
                             "general_rsi_demonstrated", "production_adoption"):
                    self.assertFalse(result[flag])

    def test_target_input_source_and_unedited_baseline_must_pair(self):
        protocol, rows = fixture(2)
        for field, value in (("target_digest", identity("other")),
                             ("input_digest", identity("other")),
                             ("source_digest", identity("other")),
                             ("unedited_score_q", 1)):
            mismatched = [rows[0], replace(rows[1], **{field: value}), *rows[2:]]
            committed = replace(protocol, panel_digest=panel_identity(mismatched))
            mismatched = [replace(r, panel_digest=committed.panel_digest) for r in mismatched]
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "same target, input and source"):
                evaluate(committed, mismatched)

    def test_full_panel_and_sources_allow_reused_target_versions(self):
        protocol, rows = fixture(2)
        result = evaluate(protocol, rows)
        self.assertEqual(result["independent_clusters_declared"], 2)
        self.assertEqual(rows[0].target_digest, rows[4].target_digest)
        self.assertEqual(rows[0].source_digest, rows[2].source_digest)
        for bad in (rows[:-1], rows + [rows[0]], [rows[0], rows[0], *rows[2:]]):
            with self.assertRaises(ValueError):
                evaluate(protocol, bad)
        duplicated_source = [replace(r, source_digest=rows[0].source_digest) for r in rows]
        forged = replace(protocol, panel_digest=panel_identity(duplicated_source))
        duplicated_source = [replace(r, panel_digest=forged.panel_digest) for r in duplicated_source]
        with self.assertRaisesRegex(ValueError, "source cannot be split"):
            evaluate(forged, duplicated_source)
        with self.assertRaises(ValueError):
            replace(protocol, cluster_ids=("same", "same"))

    def test_failure_costs_are_kept_and_missing_costs_rejected(self):
        protocol, rows = fixture(2)
        rows[1] = replace(rows[1], status="failed", score_q=0, work_units=1000)
        result = evaluate(protocol, rows)
        self.assertEqual(result["failed_edits"][protocol.evolved_editor], 1)
        self.assertEqual(result["declared_total_work"][protocol.evolved_editor], 3400)
        self.assertEqual(result["mean_delta_exact"], [-1, 20])
        for change in ({"complete_cost_declared": False}, {"work_units": None},
                       {"work_units": 1001}, {"status": "pending"}, {"score_q": 1}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                evaluate(protocol, [rows[0], replace(rows[1], **change), *rows[2:]])

    def test_comparison_contract_and_strict_scalar_types(self):
        protocol, rows = fixture(2)
        changes = [{field: identity("substitution")} for field in (
            "evaluator", "information_profile", "budget_profile", "panel_digest")]
        changes += [{"score_q": x} for x in (-1, SCALE + 1, True, float("nan"), float("inf"))]
        for change in changes:
            with self.subTest(change=change), self.assertRaises(ValueError):
                evaluate(protocol, [replace(rows[0], **change), *rows[1:]])

    def test_pair_order_invariance_and_minimum_effect(self):
        protocol, rows = fixture(1000, effect_q=100000)
        self.assertEqual(evaluate(protocol, rows), evaluate(protocol, list(reversed(rows))))
        result = evaluate(replace(protocol, minimum_effect_q=50000), rows)
        self.assertFalse(result["conditional_editor_advantage"])
        self.assertGreater(Fraction(*result["conservative_lower_bound_exact"]), 0)

    def test_declarations_are_required_but_never_authenticated(self):
        protocol, _ = fixture(2)
        for field in ("independent_clusters_declared", "confirmation_unused_for_selection_declared"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                replace(protocol, **{field: False})
        for alpha in (0, 1.0, float("nan"), True):
            with self.assertRaises(ValueError):
                replace(protocol, alpha=alpha)

    def test_confidence_boundary_is_strict(self):
        self.assertFalse(confidence_gate(100, 2, 50))
        self.assertTrue(confidence_gate(101, 2, 50))
        self.assertFalse(confidence_gate(-100, 2, 50))

    def test_bad_numeric_callbacks_fail_closed(self):
        protocol, rows = fixture(2)
        for callback in (lambda b, e: 100000, lambda b, e: True):
            with self.assertRaises(ValueError):
                evaluate(protocol, rows, delta=callback)
        for callback in (lambda *args: "false", lambda *args: 1, lambda *args: True):
            with self.assertRaises(ValueError):
                evaluate(protocol, rows, gate=callback)

    def test_panel_commitment_excludes_outcomes_but_includes_assignments(self):
        protocol, rows = fixture(2)
        changed = [replace(r, score_q=0, work_units=0, status="failed") for r in rows]
        self.assertEqual(panel_identity(rows), panel_identity(changed))
        for field in ("target_digest", "input_digest", "source_digest"):
            changed = [replace(r, **{field: identity("new-assignment")})
                       if r.cluster_id == "cluster-0" and r.target_stage == "initial" else r
                       for r in rows]
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "frozen commitment"):
                evaluate(protocol, changed)


if __name__ == "__main__":
    unittest.main()
