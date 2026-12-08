"""Candidate complete-root rejection gradient for the native output actor.

Only the last actor layer is trainable. Every proposal owns one complete data
draw and two physical output paths. A declared finite root cap returns an
explicit whole zero vector; actual failures preserve their prefix and raise.
No optimizer, provider dispatch or qualification claim is implemented here.
"""

import math
from pathlib import Path
import time
import traceback

import torch

import paired_global_objective_v1 as q
import dynamic_pair_actor_root_v1 as actor
import root_success_paired_gradient_v1 as fixed


PROFILE = "hepta.proper-pair.dynamic-last-layer-root-success.v1"
ACTOR_SHA = "62575c1ec89a4206675c486f8b273edbcb0305450967520ec09b6b546418d33b"
FIXED_INTERFACE_SHA = "f1734a9aaae0de65b175a6b786e9f28f76a97ed607cc18a40655af9f432087d6"
ROOT_STRIDE = 8


def root_plan(study_seed, estimate_index, max_roots):
    q.require(type(study_seed) is int and 0 <= study_seed < 2**63
              and type(estimate_index) is int and estimate_index >= 0
              and ROOT_STRIDE * estimate_index + ROOT_STRIDE - 1 < 2**63
              and type(max_roots) is int and 1 <= max_roots <= ROOT_STRIDE,
              "Predeclare the bounded root population and owned estimate identity")
    plan = []
    for attempt in range(max_roots):
        root_index = ROOT_STRIDE * estimate_index + attempt
        streams = actor.root_streams(study_seed, root_index)
        coin_seed = int(q.digest([PROFILE, "acceptance", study_seed, estimate_index, attempt])[:16], 16)
        plan.append({"attempt": attempt, "root_index": root_index,
                     "generation_streams": streams, "acceptance_seed": coin_seed})
    seeds = []
    for row in plan:
        streams = row["generation_streams"]
        seeds.extend((row["acceptance_seed"], streams["data_seed"]))
        seeds.extend(stream[key] for stream in streams["paths"]
                     for key in ("action_seed", "core_seed", "emission_seed"))
    q.require(len(set(seeds)) == len(seeds), "Owned seed collision; no reseeding or replacement")
    return plan


def estimate_actor_log_h(model, law, *, source_manifest, study_seed, estimate_index,
                         max_roots, horizon, output):
    started, cpu = time.perf_counter(), time.process_time()
    q.require(q.sha(actor.__file__) == ACTOR_SHA and q.sha(fixed.__file__) == FIXED_INTERFACE_SHA
              and q.sha(q.__file__) == actor.QUALIFIED_OBJECTIVE_SHA,
              "The reviewed actor, coin or canonical objective source changed")
    q.verify_source(source_manifest, q.BASE_SOURCE_SHA256)
    q.require(law == q.data_law("QUALIFICATION", law["cases"])
              and type(horizon) is int and 1 <= horizon <= 8,
              "This candidate only opens the declared finite qualification law")
    before = actor.model_identity(model)
    environment = q.runtime_identity()
    q.require(q.digest(environment) == actor.ENVIRONMENT_SHA, "The qualified numerical profile changed")
    plan = root_plan(study_seed, estimate_index, max_roots)
    root = Path(output).resolve()
    q.require(all(not root.is_relative_to(Path(path).resolve().parent)
                  for path in (source_manifest, q.__file__, actor.__file__, fixed.__file__, __file__)),
              "Output must not modify any immutable source")
    root.mkdir(parents=True, exist_ok=False)
    q.write_json(root / "CLAIM.json", {"profile": PROFILE, "model": before, "law": law,
        "environment": environment, "horizon": horizon, "study_seed": study_seed,
        "estimate_index": estimate_index, "max_roots": max_roots, "plan": plan,
        "one_root": "one_fresh_complete_data_case_and_two_independent_physical_actor_paths",
        "unbounded_estimand": "gradient_log_H_equals_negative_gradient_q_over_q",
        "capped_estimand": "gradient_sum_n_1_to_N_of_(1-q)^n/n",
        "cap_relative_gradient_tail_upper": f"1/{3**max_roots}",
        "success_gradient": "negative_complete_two_path_actor_score",
        "all_rejected_root_costs_and_raw_bytes_charged": True,
        "generator_encoder_and_first_actor_layer_frozen": True,
        "fixed_terminal_boundary_not_learned_STOP": True,
        "optimizer_updates": 0, "provider_dispatches": 0})
    global_rng = torch.get_rng_state().clone()
    named = [(name, parameter) for name, parameter in model.named_parameters() if parameter.requires_grad]
    records, gradient, accepted_index = [], None, None
    try:
        for row in plan:
            directory = root / f"ROOT-{row['attempt']:02d}"
            directory.mkdir()
            q.write_json(directory / "STARTED.json", row)
            packet = actor.draw_actor_pair_root(model, law, source_manifest=source_manifest,
                study_seed=study_seed, root_index=row["root_index"], horizon=horizon, output=directory / "PAIR")
            receipt = packet["receipt"]
            q.require(receipt["status"] == "complete_original_pair_root" and receipt["plan"] == row["generation_streams"]
                      and receipt["model"] == before and receipt["law"] == law and receipt["horizon"] == horizon
                      and receipt["canonical_X"] == packet["X"]
                      and list(packet["score"]) == [name for name, _ in named]
                      and packet["result_sha256"] == q.sha(directory / "PAIR/RESULT.json"),
                      "The complete native root differs from its registered original identity")
            accepted, coin = fixed.exact_float_coin(packet["X"], row["acceptance_seed"])
            coin_packet = q.save_packet(directory / "ACCEPTANCE_COIN.pt", coin)
            record = {"attempt": row["attempt"], "root_index": row["root_index"], "canonical_X": packet["X"],
                "accepted": accepted, "pair_result_sha256": packet["result_sha256"], "coin_packet": coin_packet,
                "counts": receipt["counts"], "all_rejected_root_outputs_retained": True}
            q.write_json(directory / "ROOT.json", record); records.append(record)
            if accepted:
                with torch.no_grad():
                    gradient = {name: -score for name, score in packet["score"].items()}
                accepted_index = row["attempt"]
                break
        if gradient is None:
            gradient = {name: torch.zeros_like(parameter) for name, parameter in named}
        q.require(all(g.dtype == torch.float64 and g.device.type == "cpu" and not g.requires_grad
                      and bool(torch.isfinite(g).all()) for g in gradient.values()),
                  "The retained actor gradient has a nonfinite value or unintended graph")
        vector = q.save_packet(root / "LOG_H_ASCENT_GRADIENT.pt", gradient)
        q.require(actor.model_identity(model) == before and torch.equal(global_rng, torch.get_rng_state()),
                  "Root rejection changed parameters, flags, buffers, accumulated gradients or global RNG")
        counts = {key: sum(row["counts"][key] for row in records) for key in records[0]["counts"]}
        result = {"profile": PROFILE, "status": "complete_declared_capped_actor_estimator", "model": before,
            "law": law, "environment": environment, "horizon": horizon, "max_roots": max_roots,
            "completed_root_queries": len(records), "accepted_attempt": accepted_index,
            "declared_cap_zero_gradient": accepted_index is None, "gradient_packet": vector,
            "gradient_L2": math.sqrt(math.fsum(float(g.square().sum()) for g in gradient.values())),
            "actual_counts": counts, "roots": records,
            "global_torch_rng_before_sha256": q.tensor_digest(global_rng),
            "global_torch_rng_after_sha256": q.tensor_digest(torch.get_rng_state()),
            "unattempted_suffix_is_registered_stopping_law_not_filtered_failure": True,
            "all_rejected_roots_counted_and_retained": True, "score_bound_B_squared": before["actor_uniform_score_square_bound"],
            "ideal_law_uncapped_gradient_second_moment_upper": 3*horizon*before["actor_uniform_score_square_bound"],
            "ideal_law_uncapped_expected_core_transitions_upper": 3*horizon,
            "deterministic_capped_core_transitions_upper": 2*horizon*max_roots,
            "ideal_conditional_independence_and_score_regularity_required": True,
            "finite_PRNG_independence_or_binary64_exact_unbiasedness_claimed": False,
            "positive_flow_recursive_NDU_H_gradient_or_global_neural_optimum_claimed": False,
            "optimizer_updates": 0, "training_benefit_claimed": False,
            "cpu_seconds": time.process_time()-cpu, "wall_seconds_before_receipt": time.perf_counter()-started}
        q.write_json(root / "RESULT.json", result)
        return {"gradient": gradient, "receipt": result, "result_sha256": q.sha(root / "RESULT.json")}
    except BaseException as error:
        q.write_json(root / "FAILED.json", {"profile": PROFILE, "exception": type(error).__name__,
            "message": str(error), "traceback": traceback.format_exc(), "completed_root_queries": len(records),
            "accepted_attempt_before_failure": accepted_index, "all_existing_failed_prefix_bytes_retained": True,
            "failure_reclassified_as_declared_cap": False, "partial_gradient_admissible": False,
            "automatic_retry_or_resample": False, "optimizer_updates": 0})
        raise
