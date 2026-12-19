#!/usr/bin/env python3
"""Engineering-only fixtures. No scientific artifact is claimed to be evaluated."""
import copy
import io
import json
import tempfile
from pathlib import Path
import unittest
import warnings
import zipfile

import numpy as np
import science_metrics as m
import audit_step_projection as a


def fixture(n=12):
    dictionary = m.dictionary_law()
    factors = dictionary["factors"][np.arange(n) % 60]
    ids = 16*factors[:, 0]+4*factors[:, 1]+factors[:, 2]
    targets = [dictionary["template_"+str(k)][ids] for k in range(4)]
    predictions = [targets[0]*8, *[v.copy() for v in targets[1:]]]
    logits = np.zeros((n, 3, 4), dtype="float32")
    for i in range(n):
        for j in range(3):
            logits[i, j, factors[i, j]] = 4
    losses, utility = m.primitive_and_utility(predictions, targets)
    scores = m.scores_from_outputs(predictions, dictionary).astype("float32")
    values = {**{"prediction_"+str(k): v for k, v in enumerate(predictions)},
              "root_z": np.zeros((n, 12), dtype="float32"), "losses": losses.astype("float32"),
              "utility": utility.astype("float32"), "semantic_scores": scores,
              "target_factors": factors.copy(), "target_id": ids,
              "aux_logits": logits,
              "aux_ce": (-np.take_along_axis(m.logsoftmax(logits), factors[..., None], -1)
                         .squeeze(-1).mean(1)).astype("float32")}
    refill_flags(values, factors, dictionary)
    return values, targets, factors, dictionary


def refill_flags(values, factors, dictionary):
    ids = values["semantic_scores"].argmin(-1)
    true = 16*factors[:, 0]+4*factors[:, 1]+factors[:, 2]
    decoded = dictionary["factors"][ids]
    correct = ids == true[:, None]
    decisions = values["aux_logits"].argmax(-1)
    values.update(decoded_ids=ids, decoded_factors=decoded, modality_correct=correct,
                  modality_factor_correct=(decoded == factors[:, None]),
                  all4correct=correct.all(1), all4agree=(ids == ids[:, :1]).all(1),
                  aux_decisions=decisions, aux_factor_correct=(decisions == factors),
                  aux_all3correct=(decisions == factors).all(1))


def trace_fixture(arm="factor_projected"):
    groups = {
        "encoder_fuse": {"native_gradient_norm": .8, "auxiliary_gradient_norm": .3,
                         "gradient_dot": .1, "mixed_extra_linearized_loss": .128},
        "core": {"native_gradient_norm": .6, "auxiliary_gradient_norm": .4,
                 "gradient_dot": .15, "mixed_extra_linearized_loss": .072},
        "heads": {"native_gradient_norm": 0., "auxiliary_gradient_norm": 0.,
                  "gradient_dot": 0., "mixed_extra_linearized_loss": 0.},
        "auxiliary": {"native_gradient_norm": 0., "auxiliary_gradient_norm": 0.,
                      "gradient_dot": 0., "mixed_extra_linearized_loss": 0.},
    }
    return [{"step": i, "epoch": (i-1)//16+1, "batch": (i-1)%16, "applied": a.APPLY[arm],
             "native_gradient_norm": 1., "auxiliary_gradient_norm": .5,
             "native_auxiliary_gradient_dot": .25, "native_auxiliary_gradient_cosine": .5,
             "mixed_extra_linearized_loss": .2, "projected_extra_linearized_loss": 0.,
             "primary_linearized_loss": -.1, "mixed_linearized_loss": .1, "projected_linearized_loss": -.1,
             "primary_step_norm": .1, "mixed_step_norm": .1, "mixed_extra_step_norm": .2,
             "projection_coefficient": .2, "primary_loss": .25, "mean_utility": .75,
             "projected": True, "zero_native_gradient": False, "cosine_defined": True,
             "roundoff_corrections": 0, "roundoff_fallback": False,
             "primary_preclip_norm": 1., "mixed_preclip_norm": 1.1,
             "primary_clip_coefficient": 1/(1+1e-6), "mixed_clip_coefficient": 1/(1.1+1e-6),
             "groups": copy.deepcopy(groups)} for i in range(1, 321)]


class EngineeringTests(unittest.TestCase):
    def test_native_and_semantics_recomputed(self):
        values, targets, factors, dictionary = fixture()
        report, _ = m.audit_outputs(values, targets, factors, dictionary)
        self.assertEqual(report["saved_output_metrics_recomputed"]["all4correct"], 1.)
        self.assertEqual(report["decoder_float64_argmin_disagreements"], 0)
        self.assertAlmostEqual(report["native_objective_one_minus_U"],
                               1-report["independent_float64_metrics"]["utility"], places=15)

    def test_false_joint_flag_rejected(self):
        values, targets, factors, dictionary = fixture()
        values["all4correct"][0] = False
        with self.assertRaisesRegex(m.AuditError, "correctness"):
            m.audit_outputs(values, targets, factors, dictionary)

    def test_false_native_utility_rejected(self):
        values, targets, factors, dictionary = fixture()
        values["utility"][0] += .05
        with self.assertRaisesRegex(m.AuditError, "utility"):
            m.audit_outputs(values, targets, factors, dictionary)

    def test_false_semantic_score_rejected(self):
        values, targets, factors, dictionary = fixture()
        values["semantic_scores"][0, 1, 0] += .1
        with self.assertRaisesRegex(m.AuditError, "semantic scores"):
            m.audit_outputs(values, targets, factors, dictionary)

    def test_tie_boundary_retained_without_false_exact_agreement(self):
        values, targets, factors, dictionary = fixture(1)
        values["prediction_0"][:] = 0
        losses, utility = m.primitive_and_utility([values["prediction_"+str(k)] for k in range(4)], targets)
        values["losses"], values["utility"] = losses.astype("float32"), utility.astype("float32")
        values["semantic_scores"] = m.scores_from_outputs(
            [values["prediction_"+str(k)] for k in range(4)], dictionary).astype("float32")
        values["semantic_scores"][0, 0, 1] -= np.float32(4e-7)
        refill_flags(values, factors, dictionary)
        report, _ = m.audit_outputs(values, targets, factors, dictionary)
        self.assertEqual(report["decoder_float64_argmin_disagreements"], 1)
        self.assertFalse(report["exact_decoder_agreement"])
        self.assertGreaterEqual(report["decoder_near_tie_modality_requests"], 1)

    def test_auxiliary_c_and_media_c_remain_separate(self):
        values, targets, factors, dictionary = fixture()
        values["aux_logits"][:] = 0
        values["aux_ce"] = (-np.take_along_axis(m.logsoftmax(values["aux_logits"]), factors[..., None], -1)
                            .squeeze(-1).mean(1)).astype("float32")
        refill_flags(values, factors, dictionary)
        report, _ = m.audit_outputs(values, targets, factors, dictionary)
        summary = report["saved_output_metrics_recomputed"]
        self.assertEqual(summary["all4correct"], 1.)
        self.assertLess(summary["auxiliary_factor_accuracy"][2], 1.)

    def test_npz_object_rejected(self):
        out = io.BytesIO()
        np.savez(out, hostile=np.array([{"arbitrary": "object"}], dtype=object))
        with self.assertRaises(ValueError):
            m.safe_npz(out.getvalue())

    def test_npz_duplicate_rejected(self):
        npy = io.BytesIO()
        np.save(npy, np.zeros(2))
        out = io.BytesIO()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            with zipfile.ZipFile(out, "w") as z:
                z.writestr("x.npy", npy.getvalue())
                z.writestr("x.npy", npy.getvalue())
        with self.assertRaisesRegex(m.AuditError, "duplicate"):
            m.safe_npz(out.getvalue())

    def test_npz_large_declared_shape_rejected_before_allocation(self):
        npy = io.BytesIO()
        np.lib.format.write_array_header_1_0(npy, {
            "descr": "<f8", "fortran_order": False, "shape": (10**12,)})
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as z:
            z.writestr("x.npy", npy.getvalue())
        with self.assertRaisesRegex(m.AuditError, "shape byte bound"):
            m.safe_npz(out.getvalue())

    def test_npz_nonfinite_rejected(self):
        out = io.BytesIO()
        np.savez(out, x=np.array([float("inf")]))
        with self.assertRaisesRegex(m.AuditError, "nonfinite"):
            m.safe_npz(out.getvalue())

    def test_ood_support_checked(self):
        dictionary = m.dictionary_law()
        factors = dictionary["factors"][60:64]
        data = {"factors": factors}
        for k, dim in enumerate(m.DIMS):
            data["input_"+str(k)] = np.zeros((4, dim), dtype="float32")
            data["target_"+str(k)] = dictionary["template_"+str(k)][60:64]
        m.check_data(data, dictionary, "ood", 4)
        with self.assertRaisesRegex(m.AuditError, "support"):
            m.check_data(data, dictionary, "test", 4)

    def test_exact_cohort_and_duplicate_rejection(self):
        rows = [{"key": f"{s}_{mode}_{arm}", "seed": s, "mode": mode, "arm": arm,
                 "complete": True, "selection_complete": True}
                for s in a.SEEDS for mode in a.MODES for arm in a.ARMS]
        self.assertEqual(len(a.check_cohort(rows)), 18)
        rows[-1] = rows[0]
        with self.assertRaisesRegex(m.AuditError, "18 cells"):
            a.check_cohort(rows)

    def test_validation_selection_earliest_tie_not_final_epoch_override(self):
        rows = [{"epoch": e, "summary": {"utility": u}} for e, u in
                zip(a.CANDIDATES, (.1, .7, .8, .8, .6))]
        self.assertEqual(a.select_candidate(rows)["epoch"], 10)

    def test_selection_freeze_precedes_heldouts(self):
        events = [{"name": "training_finished", "seed": s, "mode": mode, "arm": arm}
                  for s in a.SEEDS for mode in a.MODES for arm in a.ARMS]
        events += [{"name": n} for n in ("all_training_complete",
                                       "measurement_dictionary_created_after_all_training", "selection_frozen")]
        events += [{"name": "heldout_data_constructed", "split": s} for s in ("test", "ood")]
        for i, v in enumerate(events):
            v["seconds"] = i
        events[20]["sha256"] = "a"*64
        self.assertTrue(a.event_order(events, "a"*64)["selection_precedes_both_heldouts"])
        events[20], events[21] = events[21], events[20]
        for i, v in enumerate(events):
            v["seconds"] = i
        with self.assertRaisesRegex(m.AuditError, "heldout"):
            a.event_order(events, "a"*64)

    def test_selection_event_hash_mismatch_rejected(self):
        events = [{"name": "training_finished", "seed": s, "mode": mode, "arm": arm}
                  for s in a.SEEDS for mode in a.MODES for arm in a.ARMS]
        events += [{"name": n} for n in ("all_training_complete",
                                       "measurement_dictionary_created_after_all_training", "selection_frozen")]
        events += [{"name": "heldout_data_constructed", "split": s} for s in ("test", "ood")]
        for i, value in enumerate(events):
            value["seconds"] = i
        events[20]["sha256"] = "a"*64
        with self.assertRaisesRegex(m.AuditError, "event hash"):
            a.event_order(events, "b"*64)

    def test_all_320_projected_steps_checked(self):
        report = a.audit_trace(trace_fixture(), "factor_projected")
        self.assertEqual(report["rows_checked"], 320)
        self.assertEqual(report["reported_halfspace_violations"], 0)
        self.assertFalse(report["independent_parameter_vector_replay"])

    def test_positive_residual_rejected(self):
        rows = trace_fixture()
        rows[211]["projected_extra_linearized_loss"] = 1e-14
        with self.assertRaisesRegex(m.AuditError, "half-space"):
            a.audit_trace(rows, "factor_projected")

    def test_actual_arm_assignment_checked(self):
        rows = trace_fixture()
        rows[1]["applied"] = "mixed"
        with self.assertRaisesRegex(m.AuditError, "application"):
            a.audit_trace(rows, "factor_projected")

    def test_roundoff_fallback_is_not_loss_backtracking(self):
        rows = trace_fixture()
        rows[1]["roundoff_fallback"] = True
        rows[1]["roundoff_corrections"] = 2
        report = a.audit_trace(rows, "factor_projected")
        self.assertEqual(report["roundoff_fallback_batches"], 1)
        self.assertEqual(report["roundoff_corrections_total"], 2)

    def test_work_ledger_matches_frozen_protocol(self):
        cost = a.expected_cost()
        self.assertEqual(cost["all_forward_backward_dense_macs"], 52534075392)
        self.assertEqual(cost["all_linear_calls"], 125010)
        self.assertEqual(cost["actual_model_updates"], 5760)
        self.assertEqual(cost["shadow_adamw_steps"], 11520)

    def test_duplicate_json_rejected(self):
        with self.assertRaisesRegex(m.AuditError, "duplicate"):
            a.parse(b'{"x":1,"x":2}')

    def test_incomplete_transport_never_becomes_science_success(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            value = {"schema": "hepta-step-projection-provider-cache-integrity-v1",
                     "scientific_request_id": a.SCIENCE, "scientific_source_reexecuted": False,
                     "integrity_complete": False, "verified_files": []}
            raw = json.dumps(value).encode()
            report_path = root/"provider_cache_integrity.json"
            report_path.write_bytes(raw)
            report = a.audit(str(root), str(report_path), a.sha(raw))
            self.assertFalse(report["audit_complete"])
            self.assertEqual(report["cells"], [])
            self.assertIn("incomplete", report["failure"]["message"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
