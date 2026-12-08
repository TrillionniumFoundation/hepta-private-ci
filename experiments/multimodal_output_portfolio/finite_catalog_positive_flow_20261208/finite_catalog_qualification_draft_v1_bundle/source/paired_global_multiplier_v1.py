"""Admission and fixed-K12 multiplier for the NEW global-data paired law.

This cannot admit old fixed-target harmonic packets or a partial normalizer.
No generator, data constructor, RNG draw, policy or optimizer is called here.
"""

import json
import math
from pathlib import Path
import traceback

import torch

import paired_global_objective_v1 as objective
from experiments.multimodal_output_portfolio.joint_hepta_20261029.contract import digest
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import tensor_digest
from experiments.multimodal_output_portfolio.joint_hepta_20261029.proper_fitting_worker_v4 import sha, write_json


PROFILE = "hepta.proper-pair.global-data-law-fixed12.v1"
require = objective.require


def verify_packet(result):
    path = Path(result["result_path"]).resolve()
    require(path.name == "RESULT.json" and sha(path) == result["result_sha256"], "Original result identity changed")
    receipt = json.loads(path.read_bytes())
    require(receipt == result["receipt"] and receipt["profile"] == objective.PROFILE
            and receipt["status"] == "complete", "Unrecognized or changed complete global-law result")
    files = receipt["files"]
    require({p.relative_to(path.parent).as_posix() for p in path.parent.rglob("*") if p.is_file()}
            == set(files) | {"RESULT.json"}, "Incomplete or extra scientific files")
    for name, expected in files.items():
        member = path.parent / name
        require(not Path(name).is_absolute() and ".." not in Path(name).parts and not member.is_symlink()
                and member.resolve().is_relative_to(path.parent) and member.stat().st_size == expected["bytes"]
                and sha(member) == expected["sha256"], "Retained scientific bytes differ")
    condition, role, plan = receipt["condition"], receipt["role"], receipt["sampling"]
    require(condition["profile"] == objective.PROFILE and condition["module_sha256"] == sha(objective.__file__)
            and condition["base_source_sha256"] == objective.BASE_SOURCE_SHA256
            and receipt["condition_sha256"] == digest(condition), "Changed objective source/condition")
    law = condition["data_law"]
    require(law == objective.data_law(law["role"], law["cases"])
            and condition["population"] == "q=E_complete_data_case E_iid_Y1_Y2_given_public[(5-S)/6]"
            and condition["payoff"] == "G=6/(5-S); S=k(Y1,T)+k(Y2,T)-k(Y1,Y2)"
            and condition["sample_X_bounds"] == [.5, 1.] and condition["population_q_bounds"] == [2/3, 1.]
            and condition["external_kernel_parameters"] == {"bandwidths": [.1, .3, 1.], "generator_optimized": False},
            "Fixed-target or changed data law cannot be admitted")
    require(role in objective.ROLES and plan["role"] == role, "Changed gradient/normalizer role")
    count, particles, active = objective.ROLES[role]
    require(len(plan["groups"]) == len(receipt["groups"]) == plan["data_draws"] == count,
            "Incomplete complete-case population")
    data_role = "D" if role == "BASELINE" else role
    require(plan["data_seed"] == objective.seed_identity(plan["study_seed"], plan["counter"], data_role, "data"),
            "Data seed is not the declared independent owned stream")
    all_seeds = [plan["data_seed"]]
    for i, (row, recorded) in enumerate(zip(plan["groups"], receipt["groups"], strict=True)):
        require(row == recorded["sampling"] and row["index"] == i and row["active_paths"] == active
                and 0 <= row["case_index"] < len(law["cases"])
                and [row["source_id"], row["subset"]] == law["cases"][row["case_index"]], "Changed complete data draw")
        data = recorded["data_receipt"]
        group = recorded["group"]
        require(data["namespace"] == law["namespace"] and data["source_id"] == row["source_id"]
                and data["observation_sha256"] == group["target_sha256"]
                and len(row["streams"]) == len(group["particles"]) == group["generation_count"] == particles
                and group["gradient_graph_count"] == active, "Different target/path population")
        require(group["CV_constructed"] == bool(active)
                and group["inactive_CV_H_placeholder_indices"] == (list(range(active, particles)) if active else [])
                and group["inactive_CV_H_slots_detached_zero_not_probability"]
                and group["forward_only_native_H_score_preserved_as_None"], "Changed inactive score semantics")
        for j, (stream, particle) in enumerate(zip(row["streams"], group["particles"], strict=True)):
            expected = {"particle": j, **{kind + "_seed": objective.seed_identity(
                plan["study_seed"], plan["counter"], role, i, j, kind) for kind in ("core", "emission")}}
            require(stream == particle["stream"] == expected and particle["active_graph"] == (j < active),
                    "Generation stream/partial graph identity changed")
            require(particle["training_gradient_representation_available"] == (j < active)
                    and particle["whole_H_log_mass_available"] == (j < active)
                    and particle["unavailable_H_score_stored_as_None"] == (j >= active), "Forward-only score was fabricated")
            require(particle["actual_core_transitions"] == len(particle["transitions"]) == len(condition["schedule"])
                    and particle["actual_media_files"] == 4, "Actual native/codec count changed")
            all_seeds += [stream["core_seed"], stream["emission_seed"]]
    require(len(all_seeds) == len(set(all_seeds)), "Owned stream collision")
    require(receipt["counts"] == {"data_draws": count, "generator_particles": count*particles,
            "gradient_graphs": count*active, "core_transitions": count*particles*len(condition["schedule"]),
            "media_files": 4*count*particles}, "Changed actual cost dimensions")
    require(result["X"] == receipt["X"] == [r["group"]["X"] for r in receipt["groups"]]
            and all(type(x) is float and math.isfinite(x) and .5 <= x <= 1. for x in result["X"]), "Changed reciprocal values")
    require(receipt["global_torch_rng_before_sha256"] == receipt["global_torch_rng_after_sha256"]
            and receipt["optimizer_updates"] == 0 and receipt["model_unchanged"], "Changed global state or model")
    if role == "NORMALIZER":
        require(result["D"] is None and receipt["gradient_packet"] is None, "Normalizer reused a gradient graph")
    else:
        require(result["D"] is not None and tensor_digest(result["D"]) == receipt["gradient_packet"]["payload_sha256"],
                "Returned D differs from the complete retained gradient")
        require(all(g is None or (g.dtype == torch.float64 and g.device.type == "cpu" and not g.requires_grad
                                  and bool(torch.isfinite(g).all())) for g in result["D"].values()), "Invalid raw gradient")
    return receipt, set(all_seeds)


def check_independent_global_packets(gradient_result, normalizer_result):
    d, ds = verify_packet(gradient_result)
    n, ns = verify_packet(normalizer_result)
    require(d["role"] == "D" and n["role"] == "NORMALIZER" and d["condition"] == n["condition"],
            "Different population model/data laws, or wrong packet roles")
    require(d["sampling"]["study_seed"] == n["sampling"]["study_seed"]
            and d["sampling"]["counter"] == n["sampling"]["counter"] and ds.isdisjoint(ns),
            "D/A data, core or emission streams are not independently owned at this frozen update")
    return {"condition_sha256": d["condition_sha256"], "D_sha256": gradient_result["result_sha256"],
            "N_sha256": normalizer_result["result_sha256"], "whole_data_streams_separated": True,
            "generation_streams_separated": True, "same_realized_data_case_duplicates_allowed": True,
            "finite_PRNG_independence_certified": False, "extra_random_draws": 0}


def multiply_global_fixed12(gradient_result, normalizer_result, output):
    admission = check_independent_global_packets(gradient_result, normalizer_result)
    root = Path(output).resolve()
    for source in (Path(__file__).resolve().parent, Path(gradient_result["result_path"]).resolve().parent,
                   Path(normalizer_result["result_path"]).resolve().parent):
        require(not root.is_relative_to(source), "Multiplier cannot alter source/admitted inputs")
    root.mkdir(parents=True, exist_ok=False)
    write_json(root / "PLAN.json", {"profile": PROFILE, "admission": admission, "K": 12, "optimizer_updates": 0})
    try:
        product = 1.
        terms = [{"n": 0, "X": None, "product": 1., "weight": 1, "term": 1.}]
        for n, x in enumerate(normalizer_result["X"], 1):
            product *= 1-x
            terms.append({"n": n, "X": x, "product": product, "weight": n+1, "term": (n+1)*product})
        coefficient = math.fsum(row["term"] for row in terms)
        require(len(terms) == 13 and 1 <= coefficient <= 4 and math.isfinite(coefficient), "Invalid fixed-K multiplier")
        with torch.no_grad():
            gradients = {name: None if value is None else -coefficient*value for name, value in gradient_result["D"].items()}
        require(all(g is None or bool(torch.isfinite(g).all()) for g in gradients.values()), "Nonfinite root gradient")
        packet = objective.save_packet(root / "RAW_G_K.pt", gradients)
        require(check_independent_global_packets(gradient_result, normalizer_result) == admission, "Input changed during multiplication")
        receipt = {"profile": PROFILE, "status": "complete", "module_sha256": sha(__file__), "admission": admission,
            "K": 12, "normalizer_terms": terms, "A_K": coefficient, "gradient_packet": packet,
            "ascent_gradient": "G_K=-A_K*D", "minimizing_optimizer_gradient": "A_K*D",
            "ideal_target_primitive": "sum(n=0..13)(1-q)^n; q is the GLOBAL complete-data paired moment",
            "ideal_H_coefficient_relative_tail_bound": "29/4782969",
            "primitive_relative_value_gap_bound": "1/4782969", "primitive_absolute_value_gap_bound": "1/3188646",
            "sample_X_bounds": [.5, 1.], "population_q_bounds": [2/3, 1.], "normalizer_detached": True,
            "exact_H_gradient_claimed": False, "normalized_CE_claimed": False, "recursive_NDU_claimed": False,
            "first_order_ideal_D_conditions_required": True, "binary64_roundoff_certificate": False,
            "normalizer_data_draws": 12, "normalizer_generator_particles": 24,
            "additional_generator_calls": 0, "additional_random_draws": 0, "optimizer_updates": 0,
            "None_preserved": True}
        write_json(root / "RESULT.json", receipt)
        return {"gradient": gradients, "receipt": receipt, "result_path": str(root / "RESULT.json"),
                "result_sha256": sha(root / "RESULT.json")}
    except BaseException as exc:
        write_json(root / "FAILED.json", {"profile": PROFILE, "exception": type(exc).__name__, "message": str(exc),
            "traceback": traceback.format_exc(), "admission": admission, "optimizer_updates": 0,
            "partial_gradient_admissible": False, "automatic_retry": False})
        raise
