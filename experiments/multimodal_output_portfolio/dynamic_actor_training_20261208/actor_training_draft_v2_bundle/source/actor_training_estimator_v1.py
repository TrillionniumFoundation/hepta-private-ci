"""New TRAIN/validation adapters around the frozen native public-path primitive.

The old qualification wrappers and their role guards remain unchanged. This
module owns a separate explicit data law and calls only the target-free path
primitive, the fixed canonical score, and the already reviewed coin/CV helpers.
No optimizer or provider is invoked here.
"""
import math
from pathlib import Path
import time
import traceback

import torch

import actor_training_contract_v1 as c
import dynamic_cycle_gradient_v1 as centered
import dynamic_own_excluded_cycle_v1 as own
import dynamic_pair_actor_root_v1 as actor
import paired_global_multiplier_v1 as multiplier
import paired_global_objective_v1 as q
import root_success_paired_gradient_v1 as coin
from experiments.multimodal_output_portfolio.joint_hepta_20261029 import sampled_model_v3


def verify_dependencies(source_manifest):
    modules = (actor, coin, q, multiplier, centered, own)
    for module in modules:
        c.require(c.sha(module.__file__) == c.DEPENDENCIES[Path(module.__file__).name],
                  "A fixed native path, canonical score, coin or CV source changed")
    q.verify_source(source_manifest, c.BASE_SOURCE_SHA)
    c.require(Path(sampled_model_v3.__file__).resolve().is_relative_to(Path(source_manifest).resolve().parent),
              "The imported generator is outside the immutable base")
    environment = q.runtime_identity()
    c.require(q.digest(environment) == c.ENVIRONMENT_SHA, "Different registered numerical execution environment")
    return environment


def _safe_output(output, source_manifest):
    path = Path(output).resolve()
    c.require(all(not path.is_relative_to(Path(original).resolve().parent)
                  for original in (source_manifest, c.__file__, __file__, q.__file__, actor.__file__)),
              "Output would alter a source snapshot")
    path.mkdir(parents=True, exist_ok=False)
    c.fsync_directory(path.parent)
    return path


def draw_pair(model, *, role, ancestor, counter, attempt, source_manifest, output, with_score):
    """One full data draw and two actual paths; target enters only after both."""
    started, cpu = time.perf_counter(), time.process_time()
    environment = verify_dependencies(source_manifest)
    plan, law = c.pair_plan(role, ancestor, counter, attempt), c.data_law(role)
    c.require(with_score is (role == "TRAIN"), "Only TRAIN computes actor derivatives")
    before = actor.model_identity(model); global_rng = torch.get_rng_state().clone()
    root = _safe_output(output, source_manifest)
    c.write_json(root / "CLAIM.json", {"profile": c.PROFILE + ".pair", "role": role,
        "law": law, "plan": plan, "model": before, "environment": environment,
        "horizon": c.HORIZON, "actor_score_requested": with_score,
        "immutable_path_primitive_sha256": c.DEPENDENCIES["dynamic_pair_actor_root_v1.py"],
        "old_qualification_wrapper_or_role_guard_modified": False, "optimizer_updates": 0})
    paths, observations, laws, log_scores, analytic = [], [], [], [], []
    try:
        data_rng = torch.Generator(device="cpu").manual_seed(plan["data_seed"])
        rng_before = q.tensor_digest(data_rng.get_state())
        case_index = int(torch.randint(len(law["cases"]), (1,), generator=data_rng).item())
        source_id, mask = law["cases"][case_index]
        target, source_receipt = q.source(source_id, law["namespace"])
        public, _ = q.tensor_task(target, mask)
        q.save_packet(root / "PUBLIC.pt", public)
        with (root / "TARGET.npz").open("xb") as stream:
            q.np.savez_compressed(stream, **target)
        for stream in plan["paths"]:
            observed, text, log_score, exact_score, receipt = actor._draw_path(
                model, public, stream, c.HORIZON, root / f"PARTICLE-{stream['particle']:02d}")
            observations.append(observed); laws.append(text); log_scores.append(log_score)
            analytic.append(exact_score); paths.append(receipt)
        with torch.no_grad():
            proper = q.canonical_terms(observations, laws, target)
            value = float((5-proper["objective"])/6)
        c.require(math.isfinite(value) and .5 <= value <= 1., "Canonical reciprocal outside its declared range")
        named = [(name, parameter) for name, parameter in model.named_parameters() if parameter.requires_grad]
        c.require(tuple(name for name, _ in named) == c.PARAMETERS, "Different actor derivative scope")
        particle_scores, joint_score, errors = None, None, []
        if with_score:
            particle_scores = []
            tolerance = 128*c.HORIZON*torch.finfo(torch.float64).eps
            for index, log_score in enumerate(log_scores):
                with torch.enable_grad():
                    values = torch.autograd.grad(log_score, [p for _, p in named])
                derivative = {name: value.detach().clone() for (name, _), value in zip(named, values, strict=True)}
                c.require(all(bool(torch.isfinite(derivative[name]).all())
                              and torch.allclose(derivative[name], analytic[index][name], rtol=0, atol=tolerance)
                              for name in c.PARAMETERS), "Actual per-path actor score differs from the softmax oracle")
                errors.append(max(float((derivative[n]-analytic[index][n]).abs().max()) for n in c.PARAMETERS))
                particle_scores.append(derivative)
            joint_score = {name: particle_scores[0][name]+particle_scores[1][name] for name in c.PARAMETERS}
        score_packet = q.save_packet(root / "ROOT_SCORE.pt", {"canonical_X": value, "proper_score": proper,
            "joint_actor_score": joint_score, "particle_scores": particle_scores,
            "analytic_particle_scores": analytic if with_score else None,
            "actor_derivative_unavailable_is_None_in_readout": not with_score})
        c.require(actor.model_identity(model) == before and torch.equal(global_rng, torch.get_rng_state()),
                  "A pair query changed parameters, buffers, flags, accumulated gradients or global RNG")
        result = {"schema": c.PROFILE + ".pair", "status": "complete_original_pair", "role": role,
            "law": law, "plan": plan, "model": before, "environment_sha256": c.ENVIRONMENT_SHA,
            "case_index": case_index, "source_id": source_id, "subset": mask, "source_receipt": source_receipt,
            "data_rng_before_sha256": rng_before, "data_rng_after_sha256": q.tensor_digest(data_rng.get_state()),
            "canonical_X": value, "proper_score": float(proper["objective"]), "score_packet": score_packet,
            "paths": paths, "counts": c.pair_counts(1, with_score=with_score),
            "per_path_autograd_analytic_max_errors": errors,
            "target_passed_to_path_function_or_generation_seed": False,
            "generator_and_first_actor_layer_frozen": True, "optimizer_updates": 0,
            "global_torch_rng_before_sha256": q.tensor_digest(global_rng),
            "global_torch_rng_after_sha256": q.tensor_digest(torch.get_rng_state()),
            "cpu_seconds": time.process_time()-cpu, "wall_seconds_before_receipt": time.perf_counter()-started}
        c.write_json(root / "RESULT.json", result)
        return {"X": value, "score": joint_score, "particle_scores": particle_scores,
                "proper": proper, "receipt": result, "result_sha256": c.sha(root / "RESULT.json")}
    except BaseException as error:
        c.write_json(root / "FAILED.json", {"schema": c.PROFILE + ".failed-pair", "role": role,
            "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "completed_paths": len(paths), "all_existing_prefix_bytes_retained": True,
            "partial_pair_admissible": False, "automatic_retry_or_resample": False, "optimizer_updates": 0})
        raise


def gradient_summary(vector):
    c.require(tuple(vector) == c.PARAMETERS, "Different last-layer gradient order")
    return {"parameter_order": list(vector),
            "L2": math.sqrt(math.fsum(float(value.square().sum()) for value in vector.values())),
            "per_parameter_L2": {name: math.sqrt(float(value.square().sum())) for name, value in vector.items()}}


def estimate(model, *, ancestor, step, estimate_index, source_manifest, output):
    """Two arms share this whole-root stopping law, then select a retained vector."""
    started, cpu = time.perf_counter(), time.process_time()
    environment = verify_dependencies(source_manifest)
    before = actor.model_identity(model); global_rng = torch.get_rng_state().clone()
    plan = c.estimate_plan(ancestor, step, estimate_index)
    root = _safe_output(output, source_manifest)
    c.write_json(root / "CLAIM.json", {"profile": c.PROFILE + ".estimate", "ancestor": ancestor,
        "step": step, "estimate_index": estimate_index, "law": c.data_law("TRAIN"), "plan": plan,
        "model": before, "environment": environment, "horizon": c.HORIZON, "max_roots": c.MAX_ROOTS,
        "target": "gradient Phi_8(q), Phi_8=sum(n=1..8)(1-q)^n/n",
        "root_success_cap_is_whole_zero_but_own_excluded_cap_can_be_nonzero": True,
        "three_same_root_vectors_are_correlated": True, "optimizer_updates": 0})
    records, rows = [], []
    try:
        for row in plan:
            directory = root / f"ROOT-{row['attempt']:02d}"; directory.mkdir()
            c.write_json(directory / "STARTED.json", row)
            pair = draw_pair(model, role="TRAIN", ancestor=ancestor, counter=row["pair"]["counter"],
                attempt=row["attempt"], source_manifest=source_manifest, output=directory / "PAIR", with_score=True)
            c.require(pair["receipt"]["plan"] == row["pair"], "Actual complete pair stream identity differs")
            accepted, bits = coin.exact_float_coin(pair["X"], row["acceptance_seed"])
            coin_packet = q.save_packet(directory / "ACCEPTANCE_COIN.pt", bits)
            record = {"attempt": row["attempt"], "accepted": accepted, "canonical_X": pair["X"],
                "pair_result_sha256": pair["result_sha256"], "coin_packet": coin_packet,
                "counts": pair["receipt"]["counts"]}
            c.write_json(directory / "ROOT.json", record); records.append(record)
            rows.append({"attempt": row["attempt"], "accepted": accepted, "X": pair["X"], "score": pair["score"],
                "particle_scores": pair["particle_scores"], "pair_result_sha256": pair["result_sha256"],
                "target_kernel_expectations": [float(x) for x in pair["proper"]["target_expectations"]],
                "pair_kernel_expectation": float(pair["proper"]["offdiagonal_pair_expectations"][0, 1])})
            if accepted:
                break
        postprocessed = own.own_excluded_cycle_gradient(rows, max_roots=c.MAX_ROOTS,
            horizon=c.HORIZON, hidden_width=model.actor[2].in_features)
        centered_result = postprocessed["centered_cycle_result"]
        gradients = {"root_success": centered_result["original_success_gradient"],
                     "own_excluded_cycle": postprocessed["gradient"], "centered_cycle": centered_result["gradient"]}
        for vector in gradients.values():
            c.require(tuple(vector) == c.PARAMETERS and all(value.dtype == torch.float64 and value.device.type == "cpu"
                      and not value.requires_grad and bool(torch.isfinite(value).all()) for value in vector.values()),
                      "Nonfinite or unexpected retained actor-gradient graph")
        packet = q.save_packet(root / "ALL_SAME_ROOT_GRADIENTS.pt", {"gradients": gradients,
            "postprocess_rows": rows, "own_excluded_result": postprocessed})
        c.require(actor.model_identity(model) == before and torch.equal(global_rng, torch.get_rng_state()),
                  "An estimator changed the fixed model or global RNG")
        result = {"schema": c.PROFILE + ".estimate", "status": "complete_original_estimate", "ancestor": ancestor,
            "step": step, "estimate_index": estimate_index, "model": before, "roots": records,
            "completed_root_queries": len(records), "accepted_attempt": len(records)-1 if records[-1]["accepted"] else None,
            "registered_no_success_cap": not records[-1]["accepted"], "gradient_packet": packet,
            "gradient_summaries": {name: gradient_summary(vector) for name, vector in gradients.items()},
            "counts": {**c.pair_counts(len(records), with_score=True), "acceptance_coin_calls": len(records)},
            "all_rejected_root_costs_and_prefixes_retained": True, "optimizer_updates": 0,
            "relative_log_H_gradient_coefficient_tail_upper": "1/6561",
            "finite_PRNG_independence_binary64_unbiasedness_or_training_benefit_claimed": False,
            "cpu_seconds": time.process_time()-cpu, "wall_seconds_before_receipt": time.perf_counter()-started}
        c.write_json(root / "RESULT.json", result)
        return {"gradients": gradients, "receipt": result, "result_sha256": c.sha(root / "RESULT.json")}
    except BaseException as error:
        c.write_json(root / "FAILED.json", {"schema": c.PROFILE + ".failed-estimate",
            "exception": type(error).__name__, "message": str(error), "traceback": traceback.format_exc(),
            "completed_root_queries": len(records), "existing_failure_prefix_retained": True,
            "failure_reclassified_as_cap": False, "partial_gradient_admissible": False,
            "automatic_retry_or_resample": False, "optimizer_updates": 0})
        raise
