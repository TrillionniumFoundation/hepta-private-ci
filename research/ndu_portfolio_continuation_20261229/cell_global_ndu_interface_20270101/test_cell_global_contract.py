"""Finite contract checks using synthetic metadata, not native owner evidence."""
from dataclasses import replace
import hashlib
import unittest

from cell_global_contract import (
    ActionEvidence, BindingRejected, Candidate, CellWitnessProjection,
    GlobalEvidence, GlobalTarget, bind_advisory, decode_f64, f64_word,
    menu_digest,
)

def d(text):
    return hashlib.sha256(text.encode()).hexdigest()

def fixture():
    def candidate(identifier, allowed, kind, index):
        return Candidate(identifier, allowed, kind, index,
                         d("action-" + identifier), d("quote-" + identifier))
    menu = (candidate("abstain", True, "Abstain", 0),
            candidate("emit", True, "Action", 1),
            candidate("masked", False, "Action", 2))
    witness = CellWitnessProjection(
        scope_digest=d("scope"), definition_digest=d("definition"),
        bundle_digest=d("bundle"), source_frontier=d("frontier"),
        writer_epoch=1, revision=2, checkpoint_digest=d("checkpoint"),
        checkpoint_sequence=2, journal_header_digest=d("header"),
        shared_frame_sequence=4, shared_frame_digest=d("frame"),
        operation_id="original-committed-operation",
        operation_digest=d("operation"), semantic_request_digest=d("request"),
        objective_digest=d("objective"), ndu_snapshot_digest=d("ndu"),
        model_output_digest=d("model-output"), clock_epoch_digest=d("clock"),
        candidates=menu,
    )
    target = GlobalTarget(
        family="unscaled_phi_step_v1", source_cell_witness_digest=witness.identity(),
        cell_semantic_request_digest=witness.semantic_request_digest,
        objective_digest=witness.objective_digest, ndu_snapshot_digest=witness.ndu_snapshot_digest,
        model_generation_digest=d("generation"), conditional_prefix_digest=d("prefix"),
        terminal_definition_digest=d("terminal"), law_digest=d("law"),
        law_evidence_digest=d("law-evidence"), cost_contract_digest=d("cost"),
        physical_clock_digest=d("physical-clock"), physical_step_word=f64_word(0.125),
        profile_words=(f64_word(0.5), f64_word(0.1)), steps=4,
        legal_menu_digest=menu_digest(menu),
    )
    values = (-0.6, -0.2, -0.1)
    evidence = GlobalEvidence(
        witness_digest=witness.identity(), target_digest=target.identity(),
        family=target.family, solver_source_digest=d("solver"),
        solver_execution_receipt_digest=d("execution"),
        priced_work_receipt_digest=d("priced-work"),
        rows=tuple(ActionEvidence(c.candidate_id, d("action-" + c.candidate_id),
                    f64_word(v), d("quote-" + c.candidate_id))
                   for c, v in zip(menu, values)),
    )
    return witness, target, evidence

def invoke(w, t, e, states=None, times=(100, 101)):
    state_it = iter(states if states is not None else (w, w))
    time_it = iter(times)
    return bind_advisory(w, t, e, read_current=lambda: next(state_it),
                         clock_micros=lambda: next(time_it), deadline_micros=200)

class ContractTests(unittest.TestCase):
    def setUp(self):
        self.w, self.t, self.e = fixture()

    def reject(self, w=None, t=None, e=None, **kwargs):
        with self.assertRaises(BindingRejected) as caught:
            invoke(w or self.w, t or self.t, e or self.e, **kwargs)
        receipt = caught.exception.receipt
        self.assertEqual(receipt["authority"], "DENY_ALL")
        self.assertFalse(receipt["automatic_retry"])
        self.assertFalse(receipt["upstream_work_assumed_zero"])
        return receipt

    def test_all_negative_scores_do_not_insert_zero(self):
        result = invoke(self.w, self.t, self.e)
        self.assertEqual(result["candidate_id"], "emit")
        self.assertEqual(result["value_word"], f64_word(-0.2))
        self.assertFalse(result["policy_activation_authorized"])
        self.assertFalse(result["local_cell_policy_overridden"])
        self.assertIsNone(result["numerical_interval"])

    def test_masked_best_cannot_win(self):
        rows = list(self.e.rows)
        rows[2] = replace(rows[2], value_word=f64_word(100.0))
        self.assertEqual(invoke(self.w, self.t, replace(self.e, rows=tuple(rows)))
                         ["candidate_id"], "emit")

    def test_abstain_uses_explicit_value(self):
        rows = list(self.e.rows)
        rows[0] = replace(rows[0], value_word=f64_word(-0.05))
        self.assertEqual(invoke(self.w, self.t, replace(self.e, rows=tuple(rows)))
                         ["candidate_id"], "abstain")

    def test_ties_follow_full_menu_order(self):
        rows = tuple(replace(r, value_word=f64_word(-0.5)) for r in self.e.rows)
        self.assertEqual(invoke(self.w, self.t, replace(self.e, rows=rows))
                         ["candidate_index"], 0)

    def test_distinct_objectives_never_implicitly_convert(self):
        self.reject(e=replace(self.e, family="scaled_moment_v1"))

    def test_every_target_dependency_changes_binding(self):
        for field in ("model_generation_digest", "conditional_prefix_digest",
                      "terminal_definition_digest", "law_digest", "law_evidence_digest",
                      "cost_contract_digest", "physical_clock_digest"):
            with self.subTest(field=field):
                self.reject(t=replace(self.t, **{field: d("changed-" + field)}))
        self.reject(t=replace(self.t, physical_step_word=f64_word(0.25)))
        self.reject(t=replace(self.t, steps=5))
        self.reject(t=replace(self.t, profile_words=(f64_word(0.75),)))

    def test_source_request_and_menu_binding(self):
        for field in ("objective_digest", "ndu_snapshot_digest",
                      "cell_semantic_request_digest", "source_cell_witness_digest",
                      "legal_menu_digest"):
            with self.subTest(field=field):
                changed = replace(self.t, **{field: d("changed-" + field)})
                self.reject(t=changed, e=replace(self.e, target_digest=changed.identity()))

    def test_rows_are_complete_ordered_and_unique(self):
        self.reject(e=replace(self.e, rows=self.e.rows[:2]))
        self.reject(e=replace(self.e, rows=tuple(reversed(self.e.rows))))
        self.reject(e=replace(self.e, rows=(self.e.rows[0],) * 3))

    def test_currentness_checks_both_observation_points(self):
        old = replace(self.w, revision=3)
        self.reject(states=(old, self.w))
        self.reject(states=(self.w, old))
        self.reject(states=(None, self.w))
        self.reject(states=(self.w, None))
        self.reject(states=())

    def test_deadline_and_clock_are_strict(self):
        for times in ((200, 201), (100, 200), (100, 99), (True, 101), (100, False)):
            with self.subTest(times=times):
                self.reject(times=times)

    def test_finite_words_and_exact_types(self):
        for bad in ("7ff0000000000000", "fff0000000000000", "7ff8000000000001"):
            with self.subTest(word=bad):
                rows = (replace(self.e.rows[0], value_word=bad),) + self.e.rows[1:]
                self.reject(e=replace(self.e, rows=rows))
                with self.assertRaises(ValueError):
                    decode_f64(bad)
        with self.assertRaises(ValueError):
            f64_word(True)
        self.reject(w=replace(self.w, writer_epoch=True))
        self.reject(w=replace(self.w, checkpoint_digest="0" * 64))

    def test_missing_or_disallowed_abstain_is_rejected(self):
        self.reject(w=replace(self.w, candidates=self.w.candidates[1:]))
        menu = (replace(self.w.candidates[0], allowed=False),) + self.w.candidates[1:]
        self.reject(w=replace(self.w, candidates=menu))

    def test_changed_frozen_input_is_detected_even_with_alias(self):
        reads = 0
        def current():
            nonlocal reads
            reads += 1
            if reads == 2:
                object.__setattr__(self.w, "revision", 999)
            return self.w
        with self.assertRaises(BindingRejected):
            bind_advisory(self.w, self.t, self.e, read_current=current,
                          clock_micros=lambda: 100, deadline_micros=200)

    def test_callback_failure_does_not_dispatch_or_retry(self):
        count = 0
        def unavailable():
            nonlocal count
            count += 1
            raise OSError("unavailable")
        with self.assertRaises(BindingRejected) as caught:
            bind_advisory(self.w, self.t, self.e, read_current=unavailable,
                          clock_micros=lambda: 100, deadline_micros=200)
        self.assertEqual(count, 1)
        self.assertFalse(caught.exception.receipt["adapter_dispatches_external_work"])

    def test_string_subclasses_are_not_protocol_tokens(self):
        class Token(str):
            pass
        self.reject(t=replace(self.t, family=Token(self.t.family)))
        self.reject(e=replace(self.e, family=Token(self.e.family)))
        menu = (replace(self.w.candidates[0], kind=Token("Abstain")),) + self.w.candidates[1:]
        self.reject(w=replace(self.w, candidates=menu))

    def test_same_id_wrong_action_or_quote_is_rejected(self):
        for index in range(len(self.e.rows)):
            for field in ("action_digest", "declared_resource_quote_digest"):
                with self.subTest(index=index, field=field):
                    rows = list(self.e.rows)
                    rows[index] = replace(rows[index], **{field: d("substituted")})
                    self.reject(e=replace(self.e, rows=tuple(rows)))

    def test_score_ABA_in_owner_callbacks_uses_original_snapshot(self):
        original = self.e.rows
        original_digest = self.e.identity()
        changed = list(original)
        changed[0] = replace(changed[0], value_word=f64_word(500.0))
        reads = 0
        def current():
            nonlocal reads
            reads += 1
            object.__setattr__(self.e, "rows", tuple(changed) if reads == 1 else original)
            return self.w
        result = bind_advisory(self.w, self.t, self.e, read_current=current,
                              clock_micros=lambda: 100, deadline_micros=200)
        self.assertEqual(result["candidate_id"], "emit")
        self.assertEqual(result["value_word"], f64_word(-0.2))
        self.assertEqual(result["global_evidence_digest"], original_digest)
        self.assertTrue(result["comparison_uses_pre_callback_primitive_snapshots"])

    def test_score_ABA_from_clock_is_also_harmless(self):
        original = self.e.rows
        changed = (replace(original[0], value_word=f64_word(500.0)),) + original[1:]
        ticks = 0
        def clock():
            nonlocal ticks
            ticks += 1
            if ticks == 1:
                object.__setattr__(self.e, "rows", changed)
            return 100
        def current():
            object.__setattr__(self.e, "rows", original)
            return self.w
        result = bind_advisory(self.w, self.t, self.e, read_current=current,
                              clock_micros=clock, deadline_micros=200)
        self.assertEqual(result["candidate_id"], "emit")
        self.assertEqual(result["value_word"], f64_word(-0.2))

    def test_first_committed_domain_uses_one(self):
        witness = replace(self.w, writer_epoch=1, revision=1,
                          checkpoint_sequence=1, shared_frame_sequence=1)
        target = replace(self.t, source_cell_witness_digest=witness.identity())
        evidence = replace(self.e, witness_digest=witness.identity(),
                           target_digest=target.identity())
        self.assertEqual(invoke(witness, target, evidence)["candidate_id"], "emit")

    def test_zero_counters_are_not_committed_export_domain(self):
        for field in ("writer_epoch", "revision", "checkpoint_sequence", "shared_frame_sequence"):
            with self.subTest(field=field):
                self.reject(w=replace(self.w, **{field: 0}))

if __name__ == "__main__":
    unittest.main()

