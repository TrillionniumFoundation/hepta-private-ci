"""Focused qualification for the paired/global-data-law candidate, 0 updates.

Components exercise the new full pair RB, partial-graph factor, and data-stream
binding. Native qualification retains D4/N12/K8-r2, one target-only pair replay
and one no-grad pair replay. No training/controller improvement is claimed.
"""

import copy
from itertools import product
import math
from pathlib import Path
import time
import traceback

import numpy as np
import torch

import paired_global_objective_v1 as q
import paired_global_multiplier_v1 as multiplier


PROFILE = "hepta.proper-pair.global-data-law-qualification.v1"
STUDY_SEED = 2026120806
CASES = [(s, m) for s in (0, 1) for m in (1, 2, 8, 15)]
SCHEDULE = ["shared", "shared", "shared"]
ANCESTORS = ("hepta-17-32", "ordinary-17-32", "hepta-29-32", "ordinary-29-32")
ATOL, RTOL, RARE_RTOL = 2e-12, 2e-11, 1e-9
TARGET_SCORE_MIN_CHANGE = 1e-12
FORWARD_TRACE_FIELDS = ("gaussian", "uniform", "hit", "unreset_endpoint_audit_only", "voltage",
                        "active", "drift", "diffusion", "boundary", "duration")


def failure(root, exc):
    q.write_json(root / "FAILED.json", {"profile": PROFILE, "exception": type(exc).__name__,
        "message": str(exc), "traceback": traceback.format_exc(), "optimizer_updates": 0,
        "automatic_retry_or_resample": False, "partial_qualification_admissible": False})


def full_pair_oracle(distances, pair_distance, laws, target_text):
    """All 1071 squared pair entries, with no match-class compression."""
    alphabet = torch.tensor(list(product(range(63), range(17))), dtype=torch.int64)
    target = torch.tensor(target_text, dtype=torch.int64)
    target_mismatch = (alphabet != target).sum(-1).to(torch.float64)
    pair_mismatch = (alphabet[:, None, :] != alphabet[None, :, :]).sum(-1).to(torch.float64)
    target_k = [torch.stack([torch.exp(-(distance+target_mismatch)/(2*h*h))
                            for h in q.BANDWIDTHS]).mean(0) for distance in distances]
    pair_k = torch.stack([torch.exp(-(pair_distance+pair_mismatch)/(2*h*h))
                          for h in q.BANDWIDTHS]).mean(0)
    left = (laws[0][0][:, None]*laws[0][1][None, :]).reshape(-1)
    right = (laws[1][0][:, None]*laws[1][1][None, :]).reshape(-1)
    full_score = target_k[0][:, None]+target_k[1][None, :]-pair_k
    expected_s = (left[:, None]*right[None, :]*full_score).sum()
    return (5-expected_s)/6, {"pair_entries": full_score.numel(), "target_entries": 2*len(alphabet),
        "pair_score_table_sha256": q.tensor_digest(full_score), "all_pair_entries_present": True}


def text_components(root):
    rows = []
    for case in range(5):
        rare = case == 4
        target_text = [0, 0] if rare else [[0, 0], [62, 16], [31, 8], [7, 3]][case]
        logits = []
        for path in range(2):
            for head, count in enumerate(q.CLASSES):
                value = (torch.linspace(-2+path/3, 2+head/5, count, dtype=torch.float64)
                         if not rare else torch.full((count,), -80., dtype=torch.float64))
                if rare:
                    value[0] = 0.
                logits.append(value.requires_grad_())
        laws = [tuple(logits[2*i+j].softmax(-1) for j in range(2)) for i in range(2)]
        distances = torch.tensor([.12+.01*case, .27+.01*case], dtype=torch.float64)
        pairs = torch.tensor([[0., .03], [.03, 0.]], dtype=torch.float64)
        actual = (5-q.stable_text_terms(distances, pairs, laws, target_text)["objective"])/6
        oracle, oracle_receipt = full_pair_oracle(distances, pairs[0, 1], laws, target_text)
        first = torch.autograd.grad(actual, logits, retain_graph=True)
        second = torch.autograd.grad(oracle, logits)
        q.require(torch.allclose(actual, oracle, atol=ATOL, rtol=RTOL)
                  and all(torch.allclose(a, b, atol=ATOL, rtol=RTOL) for a, b in zip(first, second)),
                  "Full 1071-squared pair value/logit gradient oracle differs")
        support = []
        if rare:
            for law in laws:
                for p in law:
                    other = p[1:].sum()
                    q.require(float(1-p[0]) == 0. and float(other) > 0., "Rare full-support fixture changed")
                    support.append(float(other))
            for head in range(2):
                joint = laws[0][head][:, None]*laws[1][head][None, :]
                off = joint[~torch.eye(len(laws[0][head]), dtype=torch.bool)].sum()
                q.require(float(1-torch.dot(laws[0][head], laws[1][head])) == 0. and float(off) > 0.,
                          "Pair off-diagonal support vanished")
                support.append(float(off))
            q.require(all(bool((b[1:] != 0).all()) and torch.allclose(a[1:], b[1:], atol=0., rtol=RARE_RTOL)
                          for a, b in zip(first, second)), "Tiny off-target logit gradient lost relatively")
        packet = q.save_packet(root / f"TEXT-{case}.pt", {"logits": logits, "laws": laws,
            "distances": distances, "pairs": pairs, "actual_X": actual, "oracle_X": oracle,
            "actual_gradients": first, "oracle_gradients": second})
        rows.append({"case": case, "rare": rare, "target_text": target_text,
            "actual_X": float(actual.detach()), "oracle_X": float(oracle.detach()),
            "maximum_gradient_error": max(float((a-b).abs().max()) for a, b in zip(first, second)),
            "all_160_logit_coordinates_compared": True, "rare_explicit_nonzero_masses": support,
            "oracle": oracle_receipt, "packet": packet})
    return {"cases": rows, "atol": ATOL, "rtol": RTOL, "rare_off_target_atol": 0.,
            "rare_off_target_rtol": RARE_RTOL, "target_softmax_coordinate_nonzero_not_required_after_rounding": True}


def partial_graph_components():
    rows = []
    off = math.fsum(math.exp(-1/(2*h*h)) for h in q.BANDWIDTHS)/len(q.BANDWIDTHS)
    for count in (4, 8):
        theta = torch.tensor(.4, dtype=torch.float64, requires_grad=True)
        terms, unscaled = [], []
        for target in range(2):
            for values in product(range(2), repeat=count):
                mass = (.75 if target == 0 else .25)*math.prod(.4 if y == 0 else .6 for y in values)
                a = torch.tensor([1. if y == target else off for y in values], dtype=torch.float64)
                b = torch.tensor([[0. if i == j else (1. if y == z else off) for j, z in enumerate(values)]
                                  for i, y in enumerate(values)], dtype=torch.float64)
                canonical = {"objective": 2*a.mean()-b.sum()/(count*(count-1)), "target_expectations": a,
                    "offdiagonal_pair_expectations": b, "score_coefficients": (2/count)*(a-b.sum(1)/(count-1))}
                logs = [torch.log(theta if y == 0 else 1-theta) for y in values]
                hit = torch.stack([value if i < 2 else theta.new_zeros(()).detach() for i, value in enumerate(logs)])
                result = q.control_variate_surrogate(canonical, canonical, canonical, hit, torch.zeros_like(hit))
                raw = torch.autograd.grad((5-result["surrogate"])/6, theta)[0]
                terms.append(mass*(count/2)*float(raw)); unscaled.append(mass*float(raw))
        actual, expected = math.fsum(terms), -(1-off)*7/30
        q.require(math.isclose(actual, expected, abs_tol=ATOL, rel_tol=RTOL), "K/r partial-graph factor differs")
        q.require(not math.isclose(math.fsum(unscaled), expected, abs_tol=ATOL, rel_tol=RTOL),
                  "Missing-factor negative control failed to distinguish")
        rows.append({"particles": count, "active": 2, "outcomes": 2*2**count, "actual_gradient": actual,
                     "independent_closed_form_gradient": expected, "missing_K_over_r": math.fsum(unscaled)})
    return {"actual_registered_surrogate_called": True, "native_Hepta_calls": 0,
            "inactive_H_slots_are_detached_arithmetic_zeros_not_probability": True,
            "finite_binary_law_component_not_native_ablation": True, "cases": rows}


def data_stream_components():
    law = q.data_law("QUALIFICATION", CASES)
    plans = {role: q.sampling_plan(law, role, STUDY_SEED, 0) for role in q.ROLES}
    changed = q.sampling_plan(q.data_law("QUALIFICATION", [(s+50, m) for s, m in CASES]), "D", STUDY_SEED, 0)
    q.require([row["streams"] for row in plans["D"]["groups"]] == [row["streams"] for row in changed["groups"]],
              "Private data source identities entered generation seeds")
    def seeds(plan):
        return {plan["data_seed"], *[s[k] for row in plan["groups"] for s in row["streams"] for k in ("core_seed", "emission_seed")]}
    q.require(seeds(plans["D"]).isdisjoint(seeds(plans["NORMALIZER"])), "D/A data or generation streams overlap")
    q.require([r["case_index"] for r in plans["D"]["groups"]]
              == [r["case_index"] for r in plans["BASELINE"]["groups"]], "Baseline data pairing changed")
    return {"plans": plans, "changed_private_source_D_plan": changed, "owned_data_case_index_draws": 24,
            "source_constructor_calls": 0, "neural_generator_calls": 0, "finite_PRNG_independence_certified": False}


def qualify_components(output):
    root = Path(output); root.mkdir(parents=True, exist_ok=False)
    rng = torch.get_rng_state().clone()
    q.write_json(root / "PLAN.json", {"profile": PROFILE, "text_cases": 5, "full_pair_entries_per_case": 1071**2,
        "partial_graph_finite_outcomes": 544, "data_index_draws": 24, "optimizer_updates": 0})
    try:
        result = {"profile": PROFILE, "status": "qualified", "text": text_components(root),
            "partial_graph": partial_graph_components(), "data_streams": data_stream_components(),
            "actual_generator_particles": 0, "actual_core_transitions": 0, "actual_media_files": 0,
            "optimizer_updates": 0, "TRAIN_DEV_TEST_opened": False,
            "global_rng_before_sha256": q.tensor_digest(rng), "global_rng_after_sha256": q.tensor_digest(torch.get_rng_state())}
        q.require(torch.equal(rng, torch.get_rng_state()), "Components polluted global Torch RNG")
        q.write_json(root / "RESULT.json", result)
        return result
    except BaseException as exc:
        failure(root, exc); raise


def target_replay(model, d, output):
    group = d["receipt"]["groups"][0]
    original = group["group"]
    directory = Path(d["result_path"]).parent / "GROUP-00"
    public = torch.load(directory / "PUBLIC.pt", weights_only=True, map_location="cpu")
    with np.load(directory / "TARGET.npz", allow_pickle=False) as values:
        target = {name: values[name].copy() for name in values.files}
    for name in ("image", "video"):
        target[name] = 255-target[name]
    target["audio"] = -target["audio"]
    target["text"] = (target["text"]+1) % np.array(q.CLASSES)
    _, _, changed = q.draw_group(model, public, target, SCHEDULE, group["sampling"]["streams"], 2, output)
    q.require(original["public_sha256"] == changed["public_sha256"]
              and original["target_sha256"] != changed["target_sha256"], "Target-only fixture did not isolate target")
    difference = abs(original["X"]-changed["X"])
    q.require(difference > TARGET_SCORE_MIN_CHANGE,
              "Predeclared target transform did not change the score; no adaptive replacement target")
    for left, right in zip(original["particles"], changed["particles"], strict=True):
        keys = ("stream", "active_graph", "initial_rng", "final_rng", "media", "observation_sha256")
        q.require(all(left[k] == right[k] for k in keys)
                  and left["generation_packet"]["payload_sha256"] == right["generation_packet"]["payload_sha256"],
                  "Target changed actual path/raw media/RNG")
        for a, b in zip(left["transitions"], right["transitions"], strict=True):
            q.require(a["before"]["payload_sha256"] == b["before"]["payload_sha256"]
                      and a["trace"]["payload_sha256"] == b["trace"]["payload_sha256"] and a["receipt"] == b["receipt"],
                      "Target changed a full native transition")
    return {"original_X": original["X"], "changed_X": changed["X"], "actual_generation_noninterference": True,
            "absolute_X_difference": difference, "predeclared_minimum_score_change": TARGET_SCORE_MIN_CHANGE,
            "main_D_or_normalizer_population_member": False, "generator_particles": 2,
            "core_transitions": changed["actual_core_transitions"], "media_files": changed["actual_media_files"],
            "replay_backward_calls": 0}


def inactive_replay(model, d, output):
    """Same physical path, different gradient representation; strict bit gate."""
    group = d["receipt"]["groups"][0]
    original = group["group"]
    directory = Path(d["result_path"]).parent / "GROUP-00"
    public = torch.load(directory / "PUBLIC.pt", weights_only=True, map_location="cpu")
    with np.load(directory / "TARGET.npz", allow_pickle=False) as values:
        target = {name: values[name].copy() for name in values.files}
    _, surrogate, replay = q.draw_group(model, public, target, SCHEDULE, group["sampling"]["streams"], 0, output)
    q.require(surrogate is None and replay["X"] == original["X"]
              and replay["public_sha256"] == original["public_sha256"]
              and replay["target_sha256"] == original["target_sha256"], "No-grad replay changed public/target/payoff")
    excluded_receipt = {"complete_core_trace_sha256", "kernel_log_mass_sha256"}
    for index, (left, right) in enumerate(zip(original["particles"], replay["particles"], strict=True)):
        keys = ("stream", "initial_rng", "final_rng", "media", "observation_sha256")
        q.require(all(left[key] == right[key] for key in keys) and left["whole_H_log_mass_available"]
                  and right["unavailable_H_score_stored_as_None"], "No-grad replay changed innovations/media or score availability")
        paths = [directory / f"PARTICLE-{index:02d}", Path(output) / f"PARTICLE-{index:02d}"]
        saved = [torch.load(path / "GENERATION.pt", weights_only=True, map_location="cpu") for path in paths]
        q.require(torch.is_tensor(saved[0]["whole_H_log_mass"]) and saved[1]["whole_H_log_mass"] is None
                  and q.tensor_digest({k: v for k, v in saved[0].items() if k != "whole_H_log_mass"})
                  == q.tensor_digest({k: v for k, v in saved[1].items() if k != "whole_H_log_mass"}),
                  "No-grad replay changed exact content state/raw/text/media/Gaussian score")
        for step, (a, b) in enumerate(zip(left["transitions"], right["transitions"], strict=True)):
            q.require(a["before"]["payload_sha256"] == b["before"]["payload_sha256"]
                      and {k: v for k, v in a["receipt"].items() if k not in excluded_receipt}
                      == {k: v for k, v in b["receipt"].items() if k not in excluded_receipt},
                      "No-grad replay changed full pre-state/RNG or sampled action receipt")
            trace = [torch.load(path / f"STEP-{step:02d}-TRACE.pt", weights_only=True, map_location="cpu") for path in paths]
            for first, second in zip(*trace, strict=True):
                q.require(first["training_gradient_representation_available"] is True
                          and second["training_gradient_representation_available"] is False
                          and torch.is_tensor(first["observed_global_hit_log_mass"])
                          and second["observed_global_hit_log_mass"] is None
                          and q.tensor_digest({k: first[k] for k in FORWARD_TRACE_FIELDS})
                          == q.tensor_digest({k: second[k] for k in FORWARD_TRACE_FIELDS}),
                          "Forward trace differs or no-grad invented a training score")
    payoff = torch.load(Path(output) / "PAYOFF.pt", weights_only=True, map_location="cpu")
    q.require(all(payoff[k] is None for k in ("cv", "cv_H_arithmetic_slots", "q_surrogate"))
              and not payoff["X"].requires_grad, "No-grad replay constructed an active CV/gradient")
    return {"bit_exact_content_media_RNG_passed": True, "whole_H_log_mass_is_None_without_gradient": True,
            "forward_trace_fields_compared": list(FORWARD_TRACE_FIELDS), "score_transport_diagnostics_expected_different": True,
            "actual_X": replay["X"], "generator_particles": 2, "core_transitions": replay["actual_core_transitions"],
            "media_files": replay["actual_media_files"], "replay_backward_calls": 0,
            "main_D_or_normalizer_population_member": False, "training_guard_domain_not_extended": True}


def packet_negatives(d, n, baseline, root):
    changed_x = {**n, "X": [n["X"][0]+.01, *n["X"][1:]]}
    changed_d = {**d, "D": dict(d["D"])}
    key = next(name for name, value in d["D"].items() if value is not None)
    changed_d["D"][key] = changed_d["D"][key].clone().contiguous()
    first = changed_d["D"][key].reshape(-1)
    first[0] = 0. if float(first[0]) != 0. else 1.
    header = {**n, "receipt": copy.deepcopy(n["receipt"])}
    header["receipt"]["sampling"]["data_seed"] = d["receipt"]["sampling"]["data_seed"]
    partial = root / "NEGATIVE-PARTIAL"
    partial.mkdir()
    (partial / "RESULT.json").write_bytes(Path(n["result_path"]).read_bytes())
    partial_n = {**n, "result_path": str(partial / "RESULT.json")}
    cases = [("D_used_as_normalizer", d, d), ("baseline_used_as_registered_D", baseline, n),
             ("returned_X_changed", d, changed_x), ("returned_D_changed", changed_d, n),
             ("data_seed_header_tampered", d, header), ("original_receipt_but_incomplete_files", d, partial_n)]
    rows = []
    for label, left, right in cases:
        try:
            multiplier.check_independent_global_packets(left, right)
        except (ValueError, KeyError) as exc:
            rows.append({"case": label, "rejected": True, "exception": type(exc).__name__, "message": str(exc)})
        else:
            raise AssertionError("Admitted invalid packet: " + label)
    return {"cases": rows, "extra_generator_calls": 0,
            "tampered_header_is_integrity_negative_not_native_reused_data_experiment": True}


def qualify_ancestor(model, ancestor, source_manifest, output):
    q.require(ancestor in ANCESTORS, "Unregistered immutable ancestor")
    root = Path(output); root.mkdir(parents=True, exist_ok=False)
    started, before, rng = time.perf_counter(), q.validate_model(model), torch.get_rng_state().clone()
    law = q.data_law("QUALIFICATION", CASES)
    q.write_json(root / "PLAN.json", {"profile": PROFILE, "ancestor": ancestor, "data_law": law,
        "schedule": SCHEDULE, "study_seed": STUDY_SEED, "main_particles": 64, "target_replay_particles": 2,
        "no_grad_replay_particles": 2, "expected_core_transitions": 204, "expected_media_files": 272, "optimizer_updates": 0})
    try:
        packets = {role: q.estimate_global_q(model, law, SCHEDULE, source_manifest=source_manifest, role=role,
            study_seed=STUDY_SEED, counter=0, output=root / role) for role in q.ROLES}
        admission = multiplier.check_independent_global_packets(packets["D"], packets["NORMALIZER"])
        multiplier.verify_packet(packets["BASELINE"])
        gradient = multiplier.multiply_global_fixed12(packets["D"], packets["NORMALIZER"], root / "ROOT")
        contrast = target_replay(model, packets["D"], root / "TARGET-REPLAY")
        inactive = inactive_replay(model, packets["D"], root / "NO-GRAD-REPLAY")
        negatives = packet_negatives(packets["D"], packets["NORMALIZER"], packets["BASELINE"], root)
        statistics = {}
        for role in ("D", "BASELINE"):
            statistics[role] = {name: {"None": value is None, "nonzero": 0 if value is None else int(torch.count_nonzero(value)),
                "l2": None if value is None else float(value.norm())} for name, value in packets[role]["D"].items()}
            for prefix in ("encoder_fusion.", "core.", "emissions.image.", "emissions.audio.", "emissions.video.", "emissions.text."):
                q.require(any(name.startswith(prefix) and not row["None"] for name, row in statistics[role].items()),
                          "A required generator group is disconnected: " + prefix)
            q.require(any(row["nonzero"] for row in statistics[role].values()), "All generator gradients vanished")
        q.require(q.validate_model(model) == before and all(p.grad is None for p in model.parameters())
                  and torch.equal(rng, torch.get_rng_state()), "Model/None/global RNG state changed")
        actual = {"generator_particles": sum(p["receipt"]["counts"]["generator_particles"] for p in packets.values())+4,
            "core_transitions": sum(p["receipt"]["counts"]["core_transitions"] for p in packets.values())
                +contrast["core_transitions"]+inactive["core_transitions"],
            "media_files": sum(p["receipt"]["counts"]["media_files"] for p in packets.values())
                +contrast["media_files"]+inactive["media_files"]}
        q.require(actual == {"generator_particles": 68, "core_transitions": 204, "media_files": 272}, "Actual qualification cost differs")
        result = {"profile": PROFILE, "status": "qualified", "ancestor": ancestor, "counts": actual,
            "packet_sha256": {role: p["result_sha256"] for role, p in packets.items()}, "admission": admission,
            "root_gradient_sha256": gradient["result_sha256"], "target_replay": contrast,
            "no_grad_replay": inactive, "packet_negatives": negatives,
            "gradient_statistics": statistics, "optimizer_updates": 0, "model_unchanged": True,
            "global_rng_before_sha256": q.tensor_digest(rng), "global_rng_after_sha256": q.tensor_digest(torch.get_rng_state()),
            "TRAIN_DEV_TEST_opened": False, "finite_gradient_does_not_prove_unbiasedness_or_moments": True,
            "training_or_control_benefit_claimed": False, "wall_seconds_before_receipt": time.perf_counter()-started}
        q.write_json(root / "RESULT.json", result)
        return result
    except BaseException as exc:
        failure(root, exc); raise
