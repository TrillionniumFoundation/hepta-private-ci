"""Draft new-interface qualification only; no training, policy or optimizer.

Components compare the actual Torch tree surrogate to an independent rational
finite-law oracle. Ancestors use one new synthetic case with D4/N12/replay1.
No neural work is performed at module import. A separate frozen outer CLI must
admit the runtime, source tree and original ancestor before calling these APIs.
"""

import itertools
import json
import math
from pathlib import Path
import time
import traceback

import numpy as np
import torch

import recursive_q_gradient_v1 as q
import recursive_harmonic_two_step_reference_v2 as oracle


PROFILE = q.PROFILE + ".qualification"
CORE_SHA256 = "bbad55f56117b6347fbac371d79c2ee4ac3e6cd2cefbc29a2a77b3917ee17af4"
ORACLE_SHA256 = "1069ccd4e7da8347ad8dfa51568753a24331af3449bd58fcfd0e97dc77a2dc67"
ATOL, RTOL = 2e-12, 2e-11


def _admit_sources():
    q.require(q.sha(q.__file__) == CORE_SHA256 and q.sha(oracle.__file__) == ORACLE_SHA256,
              "The reviewed recursive implementation or independent oracle changed")


def _failure(root, exc):
    q.write_json(root / "FAILED.json", {"profile": PROFILE, "exception": type(exc).__name__,
        "message": str(exc), "traceback": traceback.format_exc(), "optimizer_updates": 0,
        "partial_population_admissible": False, "drop_resample_or_automatic_retry": False})


def _linear(value, theta):
    return theta.new_tensor(float(value.value)) + (theta * theta.new_tensor([float(x) for x in value.grad])).sum()


def _finite_trees():
    """Integrate actual surrogate gradients; differentiate the closed-form oracle independently."""
    rows = []
    for cap in (1, 2, 3, 4):
        observed = {key: [[] for _ in range(oracle.DIM)] for key in
                    ("correct", "missing_prefix", "repeated_prefix", "wrong_prefix_coefficient")}
        means, expected_leaves, trajectories = [], [], 0
        for state, node in enumerate(oracle.NODES):
            prefix = oracle.PREFIX if state == 0 else 1-oracle.PREFIX
            for count in range(1, cap+1):
                length_p = oracle.F(1, 2**count) if count < cap else oracle.F(1, 2**(cap-1))
                for bits in itertools.product((0, 1), repeat=count):
                    theta = torch.zeros(oracle.DIM, dtype=torch.float64, requires_grad=True)
                    values = [_linear(node["x"][bit], theta) for bit in bits]
                    probabilities = [node["p"] if bit else 1-node["p"] for bit in bits]
                    weight = float(prefix.value * length_p * oracle.product(p.value for p in probabilities))
                    leaf_surrogates = [value + value.detach()*_linear(p, theta).log()
                        for value, p in zip(values, probabilities, strict=True)]
                    combined, weights, _ = q.capped_combination(values)
                    prefix_log = _linear(prefix, theta).log()
                    correct = q.tree_surrogate(combined, values, leaf_surrogates, weights, prefix_log)
                    prefix_term = combined.detach()*prefix_log
                    wrong_coefficient = torch.stack([w*c.detach() for w, c in zip(weights, values, strict=True)]).sum()
                    alternatives = {"correct": correct, "missing_prefix": correct-prefix_term,
                        "repeated_prefix": correct+(count-1)*prefix_term,
                        "wrong_prefix_coefficient": correct-prefix_term+wrong_coefficient.detach()*prefix_log}
                    for key, surrogate in alternatives.items():
                        grad = torch.autograd.grad(surrogate, theta, retain_graph=True)[0]
                        for column, value in zip(observed[key], grad.tolist(), strict=True):
                            column.append(weight*value)
                    means.append(weight*float(combined.detach())); expected_leaves.append(weight*count)
                    trajectories += 1
        exact, _ = oracle.forward(cap)
        gradients = {key: [math.fsum(column) for column in columns] for key, columns in observed.items()}
        reference = [float(value) for value in exact.grad]
        close = lambda left, right: all(math.isclose(a, b, abs_tol=ATOL, rel_tol=RTOL)
                                       for a, b in zip(left, right, strict=True))
        q.require(math.isclose(math.fsum(means), float(exact.value), abs_tol=ATOL, rel_tol=RTOL)
                  and close(gradients["correct"], reference), "Actual tree surrogate differs from finite-law oracle")
        q.require(not close(gradients["missing_prefix"], reference), "Missing-prefix negative was not separated")
        for key in ("repeated_prefix", "wrong_prefix_coefficient"):
            q.require(close(gradients[key], reference) == (cap == 1), "Prefix negative has the wrong J=1 boundary")
        q.require(math.isclose(math.fsum(expected_leaves), 2*(1-2.**(-cap)), abs_tol=ATOL, rel_tol=RTOL),
                  "Capped population law changed")
        rows.append({"cap": cap, "finite_outcome_trees": trajectories, "mean": math.fsum(means),
            "oracle_mean": float(exact.value), "expected_leaves": math.fsum(expected_leaves),
            "gradient_expectations": gradients, "oracle_gradient": reference,
            "all_five_directions_checked":
                ["prefix law", "leaf law A", "leaf law B", "shared prefix into leaf law and payoff", "leaf direct"]})
    return rows


def _polynomial_boundaries():
    cases = [[oracle.F(1, 2)], [oracle.F(1)], [oracle.F(1, 2)]*12, [oracle.F(1)]*12,
             [oracle.F(1, 2), oracle.F(1)]*6,
             [oracle.F(1, 2)+oracle.F(j, 22) for j in range(12)]]
    rows = []
    for values in cases:
        tensors = [torch.tensor(float(value), dtype=torch.float64, requires_grad=True) for value in values]
        combined, weights, _ = q.capped_combination(tensors)
        grad = torch.autograd.grad(combined, tensors)
        expected, expected_weights = oracle.polynomial(values, [oracle.F(1, 2)]*len(values))
        q.require(math.isclose(float(combined.detach()), float(expected), abs_tol=ATOL, rel_tol=RTOL)
                  and all(not w.requires_grad and math.isclose(float(w), float(v), abs_tol=ATOL, rel_tol=RTOL)
                    and math.isclose(float(g), float(v), abs_tol=ATOL, rel_tol=RTOL)
                    for w, g, v in zip(weights, grad, expected_weights, strict=True)),
                  "Capped polynomial boundary or leave-one-out derivative changed")
        rows.append({"values": [float(x) for x in values], "combined": float(combined.detach()),
                     "weights": [float(w) for w in weights], "oracle_weights": [str(w) for w in expected_weights]})
    theta = torch.tensor(0., dtype=torch.float64, requires_grad=True)
    values = [.75+theta, .75+theta]
    combined, weights, _ = q.capped_combination(values)
    surrogates = [x+x.detach()*math.log(.5) for x in values]
    correct = q.tree_surrogate(combined, values, surrogates, weights, theta*0)
    active_weights = [.5*(2-values[1]), .5*(1-values[0])]
    wrong = combined + sum(w*(s-c) for w, s, c in zip(active_weights, surrogates, values, strict=True))
    first = float(torch.autograd.grad(correct, theta, retain_graph=True)[0])
    second = float(torch.autograd.grad(wrong, theta)[0])
    q.require(math.isclose(first, .75, abs_tol=ATOL, rel_tol=RTOL)
              and math.isclose(second, .75+.75*math.log(2), abs_tol=ATOL, rel_tol=RTOL),
              "Weight-detachment negative control changed")
    return {"cases": rows, "weight_stop_gradient_counterexample": {"correct": first, "wrong": second}}


def qualify_components(output):
    _admit_sources()
    root = Path(output); root.mkdir(parents=True, exist_ok=False)
    before = torch.get_rng_state().clone()
    q.write_json(root / "PLAN.json", {"profile": PROFILE, "mode": "components",
        "finite_caps": [1, 2, 3, 4], "polynomial_boundary_cases": 6,
        "generator_calls": 0, "actual_media_files": 0, "optimizer_updates": 0})
    try:
        finite, boundaries = _finite_trees(), _polynomial_boundaries()
        q.require(torch.equal(torch.get_rng_state(), before), "Component checks polluted global RNG")
        result = {"profile": PROFILE, "status": "qualified", "finite_tree_rows": finite,
            "polynomial_boundaries": boundaries, "absolute_tolerance": ATOL, "relative_tolerance": RTOL,
            "core_sha256": CORE_SHA256, "independent_oracle_sha256": ORACLE_SHA256,
            "generator_calls": 0, "actual_media_files": 0, "random_draws": 0, "optimizer_updates": 0,
            "global_Torch_RNG_unchanged": True, "formal_TRAIN_DEV_TEST_consumed": False,
            "full_native_generator_or_tail_second_moment_qualification_claimed": False}
        q.write_json(root / "RESULT.json", result)
        return result
    except BaseException as exc:
        _failure(root, exc); raise


def _target_noninterference(original, changed):
    a, b = original["receipt"], changed["receipt"]
    q.require(a["condition_sha256"] != b["condition_sha256"]
              and a["generation_binding"] == b["generation_binding"]
              and a["generation_sha256"] == b["generation_sha256"], "Private target changed generation binding")
    left, right = a["trees"][0], b["trees"][0]
    keys = ("plan", "N", "coin_rng_before_sha256", "coin_rng_after_sha256", "prefix_rng_before_sha256",
            "prefix_rng_after_sha256", "prefix_sha256", "prefix_transition")
    q.require(all(left[key] == right[key] for key in keys), "Private target changed prefix or coin plan")
    roots = [Path(result["result_path"]).parent / "TREE-000" for result in (original, changed)]
    for filename in ("COINS.pt", "PREFIX_START.pt", "PREFIX_TRACE.pt", "PREFIX_END.pt"):
        values = [torch.load(root / filename, weights_only=True, map_location="cpu") for root in roots]
        q.require(q.tensor_digest(values[0]) == q.tensor_digest(values[1]), "Target changed raw prefix tensors/RNG")
    leaf_keys = ("plan", "prefix_sha256", "initial_rng", "final_rng", "files", "observation_sha256",
                 "terminal_state_sha256", "transition")
    for index, (first, second) in enumerate(zip(left["leaves"], right["leaves"], strict=True)):
        q.require(all(first[key] == second[key] for key in leaf_keys), "Target changed an actual leaf or media")
        paths = [root / f"LEAF-{index:02d}" for root in roots]
        for filename in ("START.pt", "TRACE.pt"):
            values = [torch.load(path / filename, weights_only=True, map_location="cpu") for path in paths]
            q.require(q.tensor_digest(values[0]) == q.tensor_digest(values[1]), "Target changed a leaf core draw")
        packets = [torch.load(path / "LEAF.pt", weights_only=True, map_location="cpu") for path in paths]
        for key in ("terminal_state", "raw_latents", "text_probabilities", "fixed_continuous_media",
                    "pathwise_continuous_media", "suffix_only_H_log_mass", "raw_media_gaussian_log_probability"):
            q.require(q.tensor_digest(packets[0][key]) == q.tensor_digest(packets[1][key]), "Target changed raw leaf law")
    return {"same_role_draw_tree_prefix_leaf_coin_seeds": True, "raw_prefix_leaves_media_rng_equal": True,
        "objective_identity_changed_only": True, "replay_excluded_from_D_and_A": True,
        "main_tree_X": left["X"], "changed_target_tree_X": right["X"], "actual_replayed_leaves": left["N"]}


def _packet_negatives(d, n, changed, root):
    altered_x = dict(n, X=list(n["X"]))
    altered_x["X"][0] += 1e-5
    altered_d = dict(d, D=dict(d["D"]))
    name = next(key for key, value in d["D"].items() if value is not None)
    altered_d["D"][name] = d["D"][name]+1.
    partial = root / "PARTIAL_NORMALIZER"; partial.mkdir(parents=True, exist_ok=False)
    (partial / "RESULT.json").write_bytes(Path(n["result_path"]).read_bytes())
    incomplete = dict(n, result_path=str(partial / "RESULT.json"))
    controls = [("same_D_as_normalizer", d, d), ("changed_target_condition", changed, n),
                ("returned_X_changed", d, altered_x), ("returned_D_changed", altered_d, n),
                ("unsealed_partial_normalizer", d, incomplete)]
    rows = []
    for label, left, right in controls:
        try:
            q.check_independent_tree_packets(left, right)
        except (ValueError, KeyError, OSError) as exc:
            rows.append({"name": label, "rejected": type(exc).__name__, "message": str(exc)})
        else:
            raise AssertionError("A negative recursive packet was admitted: "+label)
    return rows


def qualify_ancestor(model, ancestor, source_manifest, output):
    _admit_sources()
    started = time.perf_counter()
    root = Path(output); root.mkdir(parents=True, exist_ok=False)
    before = q.leaf.validate_model(model)
    q.write_json(root / "PLAN.json", {"profile": PROFILE, "ancestor": ancestor,
        "source_id": 0, "subset": 9, "schedule": ["shared", "shared"],
        "main_D_trees": 4, "normalizer_trees": 12, "target_replay_trees": 1,
        "encoded_prefixes": 17, "planned_leaves_min": 17, "planned_leaves_max": 204,
        "planned_core_min": 34, "planned_core_max": 221, "planned_media_min": 68, "planned_media_max": 816,
        "optimizer_updates": 0})
    try:
        public, target, case = q.qualification_case(0, 9)
        schedule = ["shared", "shared"]
        d = q.estimate_recursive_q(model, public, target, schedule, source_manifest=source_manifest,
                                  role="D", count=4, draw_id=0, output=root / "D")
        n = q.estimate_recursive_q(model, public, target, schedule, source_manifest=source_manifest,
                                  role="NORMALIZER", count=12, draw_id=0, output=root / "NORMALIZER")
        target2 = {name: value.copy() for name, value in target.items()}
        for name in ("image", "video"):
            target2[name] = 255-target2[name]
        target2["audio"] = -target2["audio"]
        target2["text"] = (target2["text"]+1) % np.array(q.leaf.CLASSES)
        changed = q.estimate_recursive_q(model, public, target2, schedule, source_manifest=source_manifest,
                                  role="D", count=1, draw_id=0, output=root / "TARGET_REPLAY")
        contrast = _target_noninterference(d, changed)
        g = q.multiply_recursive_fixed12(d, n, root / "ROOT_GRADIENT")
        negatives = _packet_negatives(d, n, changed, root / "NEGATIVES")
        statistics = {name: {"None": value is None, "elements": 0 if value is None else value.numel(),
            "nonzero": 0 if value is None else int(torch.count_nonzero(value)),
            "l2": None if value is None else float(value.norm())} for name, value in d["D"].items()}
        q.require(any(row["nonzero"] > 0 for row in statistics.values()), "All recursive generator gradients vanished")
        q.require(all(any(not row["None"] for name, row in statistics.items() if name.startswith(prefix))
                  for prefix in ("encoder_fusion.", "core.", "emissions.image.", "emissions.audio.",
                                 "emissions.video.", "emissions.text.")), "A required generator block is disconnected")
        q.require(q.leaf.validate_model(model) == before, "Ancestor model parameters or execution changed")
        counts = {name: sum(result["receipt"][name] for result in (d, n, changed)) for name in
            ("actual_encoded_prefixes", "actual_terminal_emissions", "actual_core_transitions", "actual_media_files")}
        q.require(counts["actual_encoded_prefixes"] == 17
                  and counts["actual_core_transitions"] == 17+counts["actual_terminal_emissions"]
                  and counts["actual_media_files"] == 4*counts["actual_terminal_emissions"], "Incorrect realized population")
        receipt = {"profile": PROFILE, "status": "qualified", "ancestor": ancestor, "case": case,
            "D_result_sha256": d["result_sha256"], "normalizer_result_sha256": n["result_sha256"],
            "replay_result_sha256": changed["result_sha256"], "root_gradient_result_sha256": g["result_sha256"],
            "main_D_trees": 4, "normalizer_trees": 12, "target_replay_trees": 1, **counts,
            "realized_leaf_counts": {label: [tree["N"] for tree in result["receipt"]["trees"]]
                for label, result in (("D", d), ("NORMALIZER", n), ("TARGET_REPLAY", changed))},
            "target_noninterference": contrast, "gradient_statistics": statistics, "packet_negatives": negatives,
            "model_unchanged": True, "optimizer_updates": 0, "formal_TRAIN_DEV_TEST_consumed": False,
            "exact_recursive_NDU_gradient_claimed": False, "dynamic_controller_or_training_gain_claimed": False,
            "finite_gradient_primitive": g["receipt"]["finite_gradient_primitive"],
            "finite_gradient_does_not_certify_full_law_unbiasedness_or_second_moments": True,
            "wall_seconds_before_receipt": time.perf_counter()-started}
        q.write_json(root / "RESULT.json", receipt)
        return receipt
    except BaseException as exc:
        _failure(root, exc); raise
