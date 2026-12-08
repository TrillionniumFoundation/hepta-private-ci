"""Candidate root-success log-H gradient using the immutable qualified D4.

This is a new fixed-schedule qualification interface, not an authorized run or
an extra arm of the registered three-arm training diagnostic. Each root owns
four complete iid data cases and two active trajectories per case. A declared
finite root cap returns a whole zero vector when no root is accepted.
"""

import math
from pathlib import Path
import random
import time
import traceback

import torch

import paired_global_objective_v1 as q
import paired_global_multiplier_v1 as qualified


PROFILE = "hepta.proper-pair.root-success-log-H-gradient.v1"
OBJECTIVE_SHA = "4886dbf2ca08d8cc6df071ed04e0206cc891882a1c335dd1e222e6092937d4b9"
MULTIPLIER_SHA = "e4daef2ccf1aaa1d7cc7dc967dbbcc395aaa6d2def0a00fbe0f45f4d55e18700"
ENVIRONMENT_SHA = "7ac453e7d60281a7e9f9a085cff1c0be9e8ffcb0cc936ed4ed870830a0213e2d"


def root_plan(study_seed, estimate_index, max_roots):
    q.require(type(study_seed) is int and 0 <= study_seed < 2**63
              and type(estimate_index) is int and 0 <= estimate_index and 12 * estimate_index + 11 < 2**63
              and type(max_roots) is int and 1 <= max_roots <= 12,
              "Predeclare a finite root population and owned stream identity")
    plans = []
    for attempt in range(max_roots):
        counter = estimate_index * 12 + attempt
        coin_seed = int(q.digest([PROFILE, "acceptance", study_seed, estimate_index, attempt])[:16], 16)
        seeds = [q.seed_identity(study_seed, counter, "D", "data")]
        seeds.extend(q.seed_identity(study_seed, counter, "D", case, path, kind)
                     for case in range(4) for path in range(2) for kind in ("core", "emission"))
        plans.append({"attempt": attempt, "counter": counter, "coin_seed": coin_seed,
                      "declared_D_owned_seeds": seeds})
    all_seeds = [seed for row in plans for seed in [row["coin_seed"], *row["declared_D_owned_seeds"]]]
    q.require(len(all_seeds) == len(set(all_seeds)), "Owned-stream seed collision; no replacement seed is allowed")
    return plans


def exact_float_coin(probability, seed):
    """Exact rational threshold for the stored binary64 value, given uniform bits.

    This avoids an additional uniform-float threshold rounding. It does not
    prove independence of finite PRNG streams or real-arithmetic unbiasedness
    of the upstream native estimator.
    """
    q.require(type(probability) is float and math.isfinite(probability) and .5 <= probability <= 1.,
              "The accept probability must be the retained canonical root X")
    numerator, denominator = probability.as_integer_ratio()
    bits = denominator.bit_length() - 1
    q.require(denominator == 2**bits, "The stored probability is not a binary rational")
    rng = random.Random(seed)
    before = rng.getstate()
    draw = rng.getrandbits(bits)
    return draw < numerator, {"seed": seed, "probability": probability,
        "numerator": numerator, "denominator": denominator, "uniform_bits": bits, "integer_draw": draw,
        "state_before": before, "state_after": rng.getstate(),
        "coin_seed_excludes_model_target_and_probability": True}


def estimate_log_h_gradient(model, law, schedule, *, source_manifest, study_seed,
                            estimate_index, max_roots, output):
    started, cpu = time.perf_counter(), time.process_time()
    q.require(q.sha(q.__file__) == OBJECTIVE_SHA and q.sha(qualified.__file__) == MULTIPLIER_SHA,
              "The actually qualified D4 source must remain byte-identical")
    q.require(law == q.data_law("QUALIFICATION", law["cases"]),
              "This candidate only opens the declared qualification data role")
    condition = q.condition_identity(model, law, schedule, source_manifest)
    q.require(q.digest(condition["environment"]) == ENVIRONMENT_SHA,
              "The qualified Kaggle numerical environment changed")
    plans = root_plan(study_seed, estimate_index, max_roots)
    root = Path(output).resolve()
    q.require(not root.is_relative_to(Path(source_manifest).resolve().parent)
              and not root.is_relative_to(Path(q.__file__).resolve().parent)
              and not root.is_relative_to(Path(__file__).resolve().parent), "Output would change immutable source")
    root.mkdir(parents=True, exist_ok=False)
    q.write_json(root / "CLAIM.json", {"profile": PROFILE, "condition": condition,
        "study_seed": study_seed, "estimate_index": estimate_index, "max_roots": max_roots, "plans": plans,
        "one_query": "qualified_D4_with_four_complete_iid_data_cases",
        "acceptance_probability": "canonical_mean_X_not_gradient_surrogate",
        "successful_gradient": "negative_raw_D_divided_by_detached_canonical_mean_X",
        "unbounded_estimand": "gradient_log_H_equals_negative_gradient_q_over_q",
        "capped_estimand": "gradient_sum_n_1_to_R_of_(1-q)^n/n",
        "cap_relative_gradient_tail_upper": f"1/{3**max_roots}",
        "capped_objective_has_same_population_q_optima": True,
        "objective_is_log_H_not_H": True,
        "all_failed_root_work_retained_and_charged": True,
        "failed_or_UNKNOWN_root_replayed": False, "optimizer_updates": 0})
    global_rng = torch.get_rng_state().clone()
    named = [(name, parameter) for name, parameter in model.named_parameters() if parameter.requires_grad]
    records, accepted_index, gradient = [], None, None
    try:
        for plan in plans:
            directory = root / f"ROOT-{plan['attempt']:02d}"
            directory.mkdir()
            q.write_json(directory / "STARTED.json", plan)
            packet = q.estimate_global_q(model, law, schedule, source_manifest=source_manifest,
                role="D", study_seed=study_seed, counter=plan["counter"], output=directory / "D")
            qualified.verify_packet(packet)
            value = packet["receipt"]["sample_q"]
            q.require(packet["receipt"]["role"] == "D" and packet["receipt"]["condition"] == condition
                      and len(packet["X"]) == 4 and packet["receipt"]["X"] == packet["X"]
                      and value == math.fsum(packet["X"]) / 4,
                      "The verified whole D4 packet and its actual canonical mean must match this root")
            actual_plan = packet["receipt"]["sampling"]
            actual_seeds = [actual_plan["data_seed"], *[stream[k] for group in actual_plan["groups"]
                for stream in group["streams"] for k in ("core_seed", "emission_seed")]]
            q.require(actual_seeds == plan["declared_D_owned_seeds"], "Actual whole-root draw identity changed")
            accepted, coin = exact_float_coin(value, plan["coin_seed"])
            coin_packet = q.save_packet(directory / "ACCEPTANCE_COIN.pt", coin)
            record = {"attempt": plan["attempt"], "counter": plan["counter"], "canonical_root_X": value,
                "accepted": accepted, "D_result_sha256": packet["result_sha256"], "coin_packet": coin_packet,
                "counts": packet["receipt"]["counts"], "complete_data_cases": actual_plan["groups"],
                "all_native_D_bytes_retained_even_when_rejected": True}
            q.write_json(directory / "ROOT.json", record); records.append(record)
            if accepted:
                q.require(list(packet["D"]) == [name for name, _ in named], "D parameter membership changed")
                with torch.no_grad():
                    gradient = {name: None if d is None else -d / value for name, d in packet["D"].items()}
                accepted_index = plan["attempt"]
                break
        if gradient is None:
            # A mathematical zero vector is explicit. This new cap convention
            # is not silently substituted for None-gradient Adam semantics.
            gradient = {name: torch.zeros_like(parameter) for name, parameter in named}
        q.require(all(d is None or (d.dtype == torch.float64 and d.device.type == "cpu"
                      and not d.requires_grad and bool(torch.isfinite(d).all())) for d in gradient.values()),
                  "Root-success gradient is nonfinite or has an unintended graph")
        vector = q.save_packet(root / "LOG_H_ASCENT_GRADIENT.pt", gradient)
        q.require(q.condition_identity(model, law, schedule, source_manifest) == condition
                  and torch.equal(global_rng, torch.get_rng_state()) and all(p.grad is None for p in model.parameters()),
                  "Estimator changed the model, runtime or process-global RNG")
        counts = {key: sum(row["counts"][key] for row in records) for key in records[0]["counts"]}
        result = {"profile": PROFILE, "status": "complete_declared_capped_estimator",
            "condition": condition, "max_roots": max_roots, "completed_root_queries": len(records),
            "accepted_attempt": accepted_index, "cap_zero_gradient": accepted_index is None,
            "gradient_packet": vector, "roots": records, "actual_counts": counts,
            "gradient_L2": math.sqrt(math.fsum(float(d.square().sum()) for d in gradient.values() if d is not None)),
            "successful_query_None_components_preserved": accepted_index is not None,
            "cap_returns_explicit_zero_vector": accepted_index is None,
            "global_torch_rng_before_sha256": q.tensor_digest(global_rng),
            "global_torch_rng_after_sha256": q.tensor_digest(torch.get_rng_state()),
            "all_rejected_queries_included_in_counts_and_outputs": True,
            "unattempted_suffix_is_predeclared_stopping_law_not_filtered_failure": True,
            "first_order_ideal_law_conditions_required": True,
            "finite_PRNG_independence_or_binary64_exact_unbiasedness_claimed": False,
            "H_gradient_or_positive_flow_recursive_NDU_claimed": False,
            "optimizer_updates": 0, "training_benefit_claimed": False,
            "cpu_seconds": time.process_time()-cpu, "wall_seconds_before_receipt": time.perf_counter()-started}
        q.write_json(root / "RESULT.json", result)
        return {"gradient": gradient, "receipt": result, "result_sha256": q.sha(root / "RESULT.json")}
    except BaseException as error:
        q.write_json(root / "FAILED.json", {"profile": PROFILE, "exception": type(error).__name__,
            "message": str(error), "traceback": traceback.format_exc(),
            "completed_root_queries": len(records), "accepted_attempt_before_failure": accepted_index,
            "all_existing_failed_prefix_bytes_retained": True,
            "failure_reclassified_as_declared_cap": False, "partial_gradient_admissible": False,
            "automatic_retry_or_resample": False, "optimizer_updates": 0})
        raise
