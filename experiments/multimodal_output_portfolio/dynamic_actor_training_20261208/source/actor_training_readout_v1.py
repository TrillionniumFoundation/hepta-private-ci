"""Eight iid complete pairs per fixed readout; never accept/reject or select models."""
import json
import math
from pathlib import Path
import resource
import time
import traceback

import torch

import actor_training_contract_v1 as c
import actor_training_estimator_v1 as estimator
import dynamic_pair_actor_root_v1 as actor
import paired_global_objective_v1 as q
from actor_training_checkpoint_v1 import numerical_identity, validate_state


def run_readout(model, optimizer, history, *, checkpoint_receipt, binding, state,
                cohort_gate_path, cohort_gate_sha256, source_manifest, execution_key, output):
    started, cpu = time.perf_counter(), time.process_time()
    root = estimator._safe_output(output, source_manifest)
    pairs = []
    try:
        c.require(state in ("initial", *c.ARMS) and c.sha(cohort_gate_path) == cohort_gate_sha256,
                  "Missing immutable complete-cohort receipt")
        gate = c.validate_cohort_gate(json.loads(Path(cohort_gate_path).read_bytes()),
                                     binding["protocol_sha256"], binding["source_manifest_sha256"])
        expected = next(row for row in c.task_rows(binding["protocol_sha256"])
                        if row["mode"] == "readout" and row["ancestor"] == binding["ancestor"] and row["state"] == state)
        c.require(execution_key == expected["execution_key"], "Wrong original readout key")
        original = next(row for row in gate["readout_inputs"]
                        if row["ancestor"] == binding["ancestor"] and row["state"] == state)
        completed = 0 if state == "initial" else c.STEPS
        c.require(binding["arm"] == (c.ARMS[0] if state == "initial" else state)
                  and checkpoint_receipt["binding"] == binding and checkpoint_receipt["completed_updates"] == completed
                  and all(original[key] == checkpoint_receipt[key]
                          for key in ("file_sha256", "payload_sha256", "numerical_state_sha256", "initial_numerical_sha256")),
                  "Readout did not use the registered original initial/endpoint checkpoint")
        before = validate_state(model, optimizer, history, completed, binding)
        numerical_before = numerical_identity(model, optimizer)
        c.require(numerical_before == checkpoint_receipt["numerical_state_sha256"], "Live readout state differs from checkpoint")
        global_rng = torch.get_rng_state().clone()
        c.write_json(root / "CLAIM.json", {"schema": c.PROFILE + ".readout-claim", "execution_key": execution_key,
            "ancestor": binding["ancestor"], "state": state, "checkpoint_receipt": checkpoint_receipt,
            "cohort_gate_sha256": cohort_gate_sha256, "complete_cohort_checked_before_validation_constructor": True,
            "law": c.data_law("DIAGNOSTIC_VALIDATION"), "pair_count": c.READOUT_PAIRS,
            "acceptance_filtering_or_best_endpoint_selection": False, "optimizer_updates": 0})
        for index in range(c.READOUT_PAIRS):
            with torch.no_grad():
                pairs.append(estimator.draw_pair(model, role="DIAGNOSTIC_VALIDATION", ancestor=binding["ancestor"],
                    counter=0, attempt=index, source_manifest=source_manifest,
                    output=root / f"PAIR-{index:02d}", with_score=False))
        values = [row["X"] for row in pairs]
        scores = [row["receipt"]["proper_score"] for row in pairs]
        q_mean = math.fsum(values)/c.READOUT_PAIRS
        score_mean = math.fsum(scores)/c.READOUT_PAIRS
        c.require(math.isfinite(q_mean) and .5 <= q_mean <= 1.
                  and abs(q_mean-(5-score_mean)/6) <= 64*torch.finfo(torch.float64).eps,
                  "The eight raw reciprocal scores do not reconstruct their linear mean")
        c.require(actor.model_identity(model) == before and numerical_identity(model, optimizer) == numerical_before
                  and torch.equal(global_rng, torch.get_rng_state()), "Readout changed model/SGD/RNG state")
        result = {"schema": c.PROFILE + ".readout", "status": "complete_original_readout", "execution_key": execution_key,
            "ancestor": binding["ancestor"], "state": state, "checkpoint_receipt": checkpoint_receipt,
            "cohort_gate_sha256": cohort_gate_sha256, "law": c.data_law("DIAGNOSTIC_VALIDATION"),
            "complete_pair_result_sha256": [row["result_sha256"] for row in pairs],
            "raw_X": values, "raw_proper_scores": scores, "q_sample_mean": q_mean, "proper_score_sample_mean": score_mean,
            "counts": {**c.pair_counts(c.READOUT_PAIRS, with_score=False), "acceptance_coin_calls": 0, "optimizer_updates": 0},
            "all_eight_iid_pairs_used_without_stopping_or_acceptance_selection": True,
            "within_model_eight_draws_iid_under_ideal_registered_law": True,
            "readouts_independent_of_TRAIN_but_common_innovations_across_models_are_intentional": True,
            "q_mean_is_unbiased_conditional_on_frozen_model_only_under_ideal_law": True,
            "reciprocal_of_sample_q_reported_as_unbiased_H": False,
            "confidence_or_training_superiority_or_real_world_generalization_claimed": False,
            "model_before": before, "model_after": actor.model_identity(model), "TEST_opened": False,
            "global_torch_rng_before_sha256": q.tensor_digest(global_rng),
            "global_torch_rng_after_sha256": q.tensor_digest(torch.get_rng_state()),
            "cpu_seconds": time.process_time()-cpu, "wall_seconds_before_receipt": time.perf_counter()-started,
            "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        c.write_json(root / "READOUT.json", result)
        return result
    except BaseException as error:
        c.write_json(root / "FAILED.json", {"schema": c.PROFILE + ".failed-readout", "execution_key": execution_key,
            "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "completed_pairs": len(pairs), "all_existing_prefix_bytes_retained": True,
            "partial_readout_admissible": False, "automatic_retry_or_resample": False, "optimizer_updates": 0})
        raise
