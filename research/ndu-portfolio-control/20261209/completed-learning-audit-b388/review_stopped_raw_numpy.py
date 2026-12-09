"""Read-only independent original stopped-tree topology/value/array audit, no Torch."""

import argparse
from collections import Counter
from fractions import Fraction as F
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np


EXPECTED = "a8fd5f0e862b57c28a9cead66106bd32923dad0565bd7fc2d9d6ba162767cefa"
LABELS = ("raw_whole_stopped_tree_score", "whole_affected_subtree_baseline")
ACTIONS = ("shared", "image", "audio", "video", "text", "verify", "stop")
FEES = {"encode": 10, "shared": 40, "image": 25, "audio": 25, "video": 25, "text": 25, "verify": 30, "stop": 5, "delivery": 50}
MEDIA = {"image": "image.png", "audio": "audio.wav", "video": "video.apng", "text": "text.txt"}
TOTAL_FIELDS = ("raw_covariance_trace", "cv_covariance_trace", "paired_difference_covariance_trace",
                "raw_mean_squared_norm", "cv_mean_squared_norm", "paired_mean_difference_squared_norm")


def require(value, message):
    if not value:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def tensor_digest(values):
    h = hashlib.sha256()
    for name in sorted(values):
        array = values[name]
        h.update(name.encode())
        h.update(str(("torch.float64", tuple(array.shape))).encode())
        h.update(array.tobytes(order="C"))
    return h.hexdigest()


def array_digest(values):
    h = hashlib.sha256()
    for name, array in values.items():
        h.update(name.encode()); h.update(str(array.shape).encode()); h.update(array.tobytes(order="C"))
    return h.hexdigest()


def weights(node, mass=F(1)):
    if node["status"] == "delivered":
        return {tuple(node["address"]): mass}
    result = {}
    for child in node["children"]:
        result.update(weights(child, mass / len(node["children"])))
    require(sum(result.values(), F()) == mass, "A normalized stopped law lost mass")
    return result


def first(node):
    while node["status"] != "delivered":
        node = node["children"][0]
    return tuple(node["address"])


def plain_topology(node):
    return {key: [plain_topology(child) for child in value] if key == "children" else value
            for key, value in node.items() if key not in ("inverse_interval", "finite_tree_inverse_interval")}


def outward(a, b):
    scale = 1 << 64
    return F((a * scale).numerator // (a * scale).denominator, scale), F(-((-b * scale).numerator // (-b * scale).denominator), scale)


def root_value(node, replacement=None):
    address = tuple(node["address"])
    if replacement is not None and address == replacement[0]:
        return replacement[1]
    if node["status"] == "delivered":
        return float(sum(map(F, node["inverse_interval"])) / 2)
    z = sum(root_value(child, replacement) for child in node["children"]) / len(node["children"])
    return z / (float(F(node["preference"]["beta"])) + float(F(node["preference"]["income"])) * z)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root, destination = args.original.resolve(), args.output.resolve()
    require(not destination.is_relative_to(root) and not root.is_relative_to(destination), "Audit output overlaps original artifacts")
    require(sha(root / "RESULTS.json") == EXPECTED, "Wrong original complete result")
    result, admission, plan = (read(root / name) for name in ("RESULTS.json", "ADMISSION.json", "PLAN.json"))
    require(result["source_pins"] == admission["source_pins"] and len(result["completed"]) == len(plan["cases"]) == 29,
            "Incomplete original source/admission/cases")
    manifest = read(root / "ALL_FILES.json")
    physical = list(root.rglob("*"))
    require(not any(p.is_symlink() for p in physical)
            and {p.relative_to(root).as_posix() for p in physical if p.is_file()} == set(manifest["files"]) | {"ALL_FILES.json"},
            "Missing, aliased or extra original evidence file")
    for name, row in manifest["files"].items():
        path = root / name
        require(path.stat().st_size == row["bytes"] and sha(path) == row["sha256"], "Changed original evidence: " + name)
    names = admission["requested_actor_parameter_order"]
    require(names == ["actor.0.weight", "actor.0.bias", "actor.2.weight", "actor.2.bias"], "Wrong complete actor order")
    original_files, by_mask = {}, {m: [] for m in (1, 8, 15)}
    counts, case_reports = Counter(), []
    numerical = {"scaled_array_difference": 0.0, "scaled_scalar_difference": 0.0,
                 "reported_direct_actor_partial_error": 0.0, "direct_partial_pair_identity_error": 0.0}
    scalar_comparisons = array_comparisons = gradients = actor_coordinates = logit_coordinates = native_cases = 0
    original_partial_rows = stochastic_stops = 0

    def bind(path):
        original_files[path.relative_to(root).as_posix()] = sha(path)

    def close(a, b, label):
        nonlocal scalar_comparisons, array_comparisons
        x, y = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
        require(x.shape == y.shape and np.isfinite(x).all() and np.isfinite(y).all(), "Invalid comparison: " + label)
        error = float(np.max(np.abs(x-y) / np.maximum(1.0, np.maximum(np.abs(x), np.abs(y))))) if x.size else 0.0
        kind = "array" if x.ndim else "scalar"
        numerical["scaled_" + kind + "_difference"] = max(numerical["scaled_" + kind + "_difference"], error)
        require(error <= 2e-11, "Independent arithmetic/array comparison failed: " + label)
        if x.ndim: array_comparisons += 1
        else: scalar_comparisons += 1

    for declared, row in zip(plan["cases"], result["completed"], strict=True):
        require(declared["case_id"] == row["case_id"], "Changed issued case order")
        folder = root / (row["role"].lower() + f"-mask-{row['mask']:02d}-rep-{row['replicate']:02d}")
        require(read(folder / "CASE.json") == declared and read(folder / "RESULTS.json") == row, "Original case differs")
        execution = read(folder / "tree" / "TREE_EXECUTION.json")
        require(sha(folder / "tree" / "TREE_EXECUTION.json") == row["tree_execution_sha256"], "Original topology receipt differs")
        before = read(folder / "tree" / "TOPOLOGY_BEFORE_TARGET.json")
        tree = before if row["role"] == "PARITY" else read(folder / "TREE.json")
        require(plain_topology(tree) == before, "Posttarget processing changed actual action topology")
        tree_counts, leaves, factors = Counter(encode=1), {}, []
        all_addresses = set()

        def scan(node, address=(), history=()):
            nonlocal stochastic_stops
            require(node["address"] == list(address) and node["depth"] == len(address) and address not in all_addresses,
                    "Repeated, malformed or wrong-depth node")
            all_addresses.add(address)
            native = folder / "tree"
            for part in address: native /= f"child-{part:02d}"
            if node["status"] == "delivered":
                require(not node["children"] and node["preference"] == {"income": "0", "beta": "1"}
                        and node["absorbed_no_future_income"], "An actual STOP has future preferences/children")
                path = read(native / "PATH.json")
                require(sha(native / "PATH.json") == node["path_sha256"] and path["actual_decisions"] == list(history)
                        and path["status"] == "delivered" and path["observation_sha256"] == node["observation_sha256"],
                        "A native complete path no longer matches its true prefix")
                cost = 10 + sum(FEES[d["selected_action"]] for d in history) + 50
                require(history[-1]["selected_action"] == "stop" and cost == path["service_account"]["spent_service_credits"]
                        == node["service_credits"] and 65 <= cost <= 190 and path["service_account"]["phase"] == "delivered",
                        "Original hard service budget or terminal STOP changed")
                require(set(path["media_sha256"]) == set(MEDIA), "A native modality is missing")
                for modality, filename in MEDIA.items():
                    require(sha(native / "media" / filename) == path["media_sha256"][modality], "Native media identity differs")
                tree_counts.update(decoder=1, emission=1, delivery=1)
                leaves[address] = {"node": node, "path": path, "directory": native}
                return
            depth = len(address)
            require(node["status"] == "complete_active_prefix" and depth < 3
                    and node["preference"] == {"income": "1/16", "beta": "1"}
                    and node["preference_known_before_child_actions"]
                    and len(node["children"]) == declared["branching"][depth], "Active predecision contract differs")
            for i, child in enumerate(node["children"]):
                child_address = address + (i,)
                child_dir = native / f"child-{i:02d}"
                decision = read(child_dir / "DECISION.json")
                action = decision["selected_action"]
                require(action in ACTIONS and decision["index"] == depth
                        and decision["before_state_sha256"] == node["state_sha256"]
                        and child["parent_state_sha256"] == node["state_sha256"]
                        and decision["legal_mask"][ACTIONS.index(action)]
                        and child["edge_action_fee"] == FEES[action], "Actual action/parent/mask/fee binding differs")
                tree_counts[action] += 1
                if decision["stochastic_actor_draw"]:
                    tree_counts["actor"] += 1
                    require(declared["fixed_actions"] is None and not decision["forced_STOP"], "Forced decision gained an actor score")
                    factors.append((child_address, decision))
                    stochastic_stops += action == "stop"
                following = (*history, decision)
                if child.get("extra_forced_stop_fee", 0):
                    extra = read(child_dir / "FORCED_STOP.json")
                    require(len(child_address) == 3 and action != "stop" and extra["selected_action"] == "stop"
                            and extra["index"] == 3 and extra["forced_STOP"] and not extra["stochastic_actor_draw"]
                            and extra["before_state_sha256"] == decision["after_state_sha256"]
                            and child["extra_forced_stop_fee"] == 5, "Incorrect final forced STOP or score")
                    following = (*following, extra); tree_counts["stop"] += 1
                    require(child["state_sha256"] == extra["after_state_sha256"], "Final absorbed state changed")
                else:
                    require(child["state_sha256"] == decision["after_state_sha256"], "Child state lost its actual parent transition")
                scan(child, child_address, following)

        scan(tree)
        for name in (*ACTIONS, "actor", "encode", "decoder", "emission", "delivery"):
            require(tree_counts[name] == execution["actual_counts"].get(name, 0), "Actual stopped tree count differs: " + name)
        require(len(leaves) == execution["actual_complete_outputs"]
                and sum(tree_counts[a] for a in ACTIONS[:5]) == execution["actual_core_transitions"]
                and sum(FEES[n]*tree_counts[n] for n in FEES) == execution["actual_execution_tariff"], "Original tree totals differ")
        law = weights(tree)
        require([{"address": list(a), "weight": str(w)} for a, w in law.items()] == execution["recursive_terminal_weights"],
                "Stopped output measure was flattened or changed")
        guards = [first(child) for child in tree["children"]]
        require(list(map(list, guards)) == execution["first_child_guard_addresses"], "First-child law guard differs")
        local = tree_counts.copy()
        if row["role"] == "PARITY":
            parity = read(folder / "original-reference" / "PARITY.json")
            path = read(folder / "original-reference" / "PATH.json")
            require(parity == row["parity"] and sha(folder / "original-reference" / "PARITY.json") == row["parity_sha256"]
                    and sha(folder / "original-reference" / "PATH.json") == parity["original_path_sha256"]
                    and parity["status"] == "passed" and len(leaves) == 1 and row["autograd_calls"] == 0,
                    "Original path parity identity changed")
            for modality, filename in MEDIA.items():
                require(sha(folder / "original-reference" / "media" / filename) == path["media_sha256"][modality], "Reference media changed")
            local.update(encode=1, decoder=1, emission=1, delivery=1)
            for decision in path["decisions"]:
                local[decision["selected_action"]] += 1
                local["actor"] += decision["stochastic_actor_draw"]
        else:
            native_cases += 1
            target, valuation = read(folder / "TARGETS.json"), read(folder / "VALUATION.json")
            require(valuation == row["native_valuation"] and sha(folder / "VALUATION.json") == row["native_valuation_sha256"], "Native value receipt differs")
            require(len(guards) == 4 and [a[0] for a in guards] == list(range(4)), "Dependent leaves replaced independent first clusters")
            expected_guard = [{"particle": i, "status": "delivered", "path_sha256": sha(leaves[a]["directory"] / "PATH.json"),
                               "observation_sha256": leaves[a]["path"]["observation_sha256"]} for i, a in enumerate(guards)]
            require(target["student_deliveries_complete_before_target_access"] == expected_guard, "Original complete-output target guard differs")
            targets = [(r["target_sha256"], F(int(r["weight"][0]), int(r["weight"][1]))) for r in target["full_support"]]
            require(sum(w for _, w in targets) == 1 and all(w > 0 for _, w in targets), "Full target Q lost mass")
            kernel_path = folder / "NATIVE_KERNEL_INTERVALS.json.gz"
            require(sha(kernel_path) == valuation["kernel_file_sha256"], "Native interval records changed")
            with gzip.open(kernel_path, "rt") as handle: kernel_data = json.load(handle)
            cache = {tuple(r["pair_key"]): r["record"] for r in kernel_data["records"]}
            require(len(cache) == len(kernel_data["records"]) == valuation["unique_native_kernel_interval_pairs"], "Native pair population differs")
            def kernel(a, b):
                record = cache[tuple(sorted((a, b)))]
                lo, hi = (F(*map(int, record[k])) for k in ("lower", "upper"))
                require(0 <= lo <= hi <= 1, "Native kernel interval is outside its registered range")
                return lo, hi
            for address, leaf in leaves.items():
                low, high = F(), F()
                for q, weight in targets:
                    a, b = kernel(leaf["path"]["observation_sha256"], q)
                    low += weight / (1+b); high += weight / (1+a)
                low, high = outward(low, high)
                low, high = max(F(1, 2), low), min(F(1), high)
                require(tuple(map(F, leaf["node"]["inverse_interval"])) == (low, high), "Independent full-Q leaf inverse differs")
            lower = (F(16, 35), F(8, 17), F(16, 33))
            def interval(node):
                if node["status"] == "delivered": return tuple(map(F, node["inverse_interval"]))
                entries = [interval(child) for child in node["children"]]
                a, b = (sum(r[k] for r in entries) / len(entries) for k in (0, 1))
                lo, hi = outward(a/(1+a/16), b/(1+b/16))
                answer = max(lower[node["depth"]], lo), min(F(16, 17), hi)
                require(tuple(map(F, node["finite_tree_inverse_interval"])) == answer, "Independent recursive outward node differs")
                return answer
            actual_interval = interval(tree)
            require(tuple(map(F, row["native_root_inverse_interval"])) == actual_interval, "Original root interval differs")
            measures = [weights(child) for child in tree["children"]]
            require([[{"address": list(a), "mass": str(w)} for a, w in c.items()] for c in measures]
                    == valuation["four_independent_normalized_first_cluster_measures"], "Cross-cluster law changed")
            lo = hi = F(); term_counts = Counter()
            def add(kind, a, b, coefficient):
                nonlocal lo, hi
                left, right = kernel(a, b)
                lo += coefficient*(left if coefficient >= 0 else right)
                hi += coefficient*(right if coefficient >= 0 else left)
                term_counts[kind] += 1
            for i in range(4):
                for j in range(i+1, 4):
                    for a, wa in measures[i].items():
                        for b, wb in measures[j].items():
                            add("PP", leaves[a]["path"]["observation_sha256"], leaves[b]["path"]["observation_sha256"], wa*wb/6)
                for a, wa in measures[i].items():
                    for b, wb in targets: add("PQ", leaves[a]["path"]["observation_sha256"], b, -wa*wb/2)
            for a, wa in targets:
                for b, wb in targets: add("QQ", a, b, wa*wb)
            require(tuple(map(F, valuation["native_cross_cluster_proper_risk_interval"])) == (max(F(-1, 4), lo), min(F(2), hi))
                    and term_counts == {"PP": valuation["complete_cluster_PP_pairs"], "PQ": valuation["complete_cluster_PQ_pairs"], "QQ": valuation["full_QQ_pairs"]},
                    "Independent complete cross-cluster PP/PQ/QQ risk differs")
            weighted_cost = sum(law[a] * leaves[a]["path"]["service_account"]["spent_service_credits"] for a in law)
            require(F(valuation["recursive_pathlaw_weighted_service_credits"]) == weighted_cost, "Random leaf-count length bias entered path cost")
            local["target_readback"] += 1
            if row["role"] == "PRIMARY":
                objective, receipt = read(folder / "OBJECTIVE.json"), read(folder / "GRADIENTS.json")
                require(sha(folder / "OBJECTIVE.json") == row["objective_sha256"]
                        and sha(folder / "GRADIENTS.json") == row["gradient_sha256"]
                        and receipt["complete_actor_gradient_vectors"] == receipt["actual_autograd_calls"] == 2
                        and receipt["requested_actor_parameter_blocks"] == 4 and receipt["requested_actor_parameter_scalars"] == 388103
                        and receipt["optimizer_updates"] == receipt["gradient_clipping_calls"] == 0, "Original complete actor gradient receipt differs")
                require([r["address"] for r in objective["factor_rows"]] == [list(a) for a, _ in factors]
                        and len(factors) == row["actual_unique_actor_factors"] == objective["actual_unique_actor_factors"],
                        "Unique actual actor factors omitted, repeated or changed")
                primal = root_value(tree)
                close(primal, float.fromhex(objective["finite_tree_inverse_hex"]), "finite stopped root primal")
                require(max(abs(F.from_float(primal)-a) for a in actual_interval) <= F(1, 10**12), "Observed finite primal error gate differs")
                for factor, (address, decision) in zip(objective["factor_rows"], factors, strict=True):
                    anchor = ((F(1, 2) if len(address) == 3 else lower[len(address)]) + 1) / 2
                    baseline = root_value(tree, (address, float(anchor)))
                    close(baseline, factor["whole_root_outside_affected_subtree_baseline"], "whole affected-child baseline")
                    close(primal, factor["raw_coefficient"], "raw score coefficient")
                    close(primal-baseline, factor["centered_coefficient"], "centered score coefficient")
                    require(F(factor["complete_child_replacement_anchor"]) == anchor
                            and factor["selected_actor_score_hex"] == decision["selected_actor_score_hex"]
                            and factor["selected_index"] == ACTIONS.index(decision["selected_action"]), "Factor law identity differs")
                archive = folder / "RAW_ACTOR_GRADIENTS.npz"
                require(sha(archive) == receipt["all_raw_vectors_sha256"], "Original full actor arrays changed")
                with np.load(archive, allow_pickle=False) as data:
                    expected_keys = {f"estimator{e}_parameter{i:02d}" for e in range(2) for i in range(4)}
                    expected_keys |= {f"estimator{e}_actor_logits_{i:03d}" for e in range(2) for i in range(len(factors))}
                    require(set(data.files) == expected_keys, "An original actor or action-logit coordinate was omitted")
                    payload = {key: data[key].copy() for key in data.files}
                require(all(a.dtype == np.float64 and np.isfinite(a).all() for a in payload.values()), "Nonfinite or wrong-dtype original actor array")
                pair = []
                for e, label in enumerate(LABELS):
                    stored = receipt["all_estimators"][e]
                    arrays = {name: payload[f"estimator{e}_parameter{i:02d}"] for i, name in enumerate(names)}
                    require(stored["estimator"] == label and stored["parameter_order"] == names
                            and sum(a.size for a in arrays.values()) == 388103
                            and tensor_digest(arrays) == stored["tensor_tree_sha256"], "Full actor block identity differs")
                    for (name, a), block in zip(arrays.items(), stored["blocks"], strict=True):
                        require(block["parameter"] == name and list(a.shape) == block["shape"] and not block["unused"], "Actor shape/None bitmap differs")
                        close(np.sum(a*a), block["squared_norm"], "original actor block squared norm")
                    numerical["reported_direct_actor_partial_error"] = max(numerical["reported_direct_actor_partial_error"], stored["maximum_direct_partial_abs_discrepancy"])
                    require(stored["direct_actor_logit_partial_count"] == len(factors)
                            and stored["maximum_direct_partial_abs_discrepancy"] <= 1e-10, "Recorded direct-logit gate failed")
                    gradients += 1; actor_coordinates += 388103
                    pair.append(arrays)
                for i, ((address, decision), factor) in enumerate(zip(factors, objective["factor_rows"], strict=True)):
                    a, b = payload[f"estimator0_actor_logits_{i:03d}"], payload[f"estimator1_actor_logits_{i:03d}"]
                    require(a.shape == b.shape == (1, 7), "Missing action support in logit partial")
                    probabilities = -a[0] / factor["raw_coefficient"]
                    probabilities[factor["selected_index"]] += 1
                    require(np.all(probabilities >= -2e-12) and np.all(probabilities <= 1+2e-12), "Raw full logit derivative is not a categorical score")
                    close(probabilities.sum(), 1.0, "full categorical support mass")
                    close(probabilities[factor["selected_index"]], math.exp(float.fromhex(factor["selected_actor_score_hex"])), "selected score probability")
                    illegal = ~np.asarray(decision["legal_mask"], dtype=bool)
                    require(np.all(a[0, illegal] == 0) and np.all(b[0, illegal] == 0), "Illegal action acquired a derivative")
                    expected = a * (factor["centered_coefficient"] / factor["raw_coefficient"])
                    error = float(np.max(np.abs(b-expected)))
                    numerical["direct_partial_pair_identity_error"] = max(numerical["direct_partial_pair_identity_error"], error)
                    require(error <= 1e-10, "Centered direct logit partial omitted or duplicated its whole-child coefficient")
                    original_partial_rows += 2; logit_coordinates += a.size+b.size
                increment = read(folder / "MOMENTS_INCREMENT.json")
                require(array_digest(pair[0]) == increment["raw_vector_sha256"] and array_digest(pair[1]) == increment["cv_vector_sha256"], "Original moments did not consume saved full actor arrays")
                for name, inc in zip(names, increment["blocks"], strict=True):
                    x, y = pair[0][name], pair[1][name]
                    for label, value in (("raw_squared_norm", np.vdot(x, x)), ("cv_squared_norm", np.vdot(y, y)),
                                         ("paired_delta_squared_norm", np.vdot(y-x, y-x)), ("raw_cv_inner_product", np.vdot(x, y))):
                        close(value, inc[label], "original increment " + label)
                    require(inc["raw_exactly_zero"] == bool((x == 0).all()) and inc["cv_exactly_zero"] == bool((y == 0).all()), "Original zero bitmap differs")
                by_mask[row["mask"]].append((row["case_id"], pair))
                local["autograd"] += 2
                bind(archive); bind(folder / "GRADIENTS.json"); bind(folder / "OBJECTIVE.json")
            else:
                require(not factors and row["autograd_calls"] == 0 and row["forced_control_has_no_actor_law_gradient"], "Forced control contributed an actor gradient")
            bind(kernel_path); bind(folder / "TARGETS.json"); bind(folder / "VALUATION.json")
        require(local["delivery"] == row["actual_complete_outputs"] and local["encode"] == row["actual_encoder_executions"]
                and local["actor"] == row["actual_actor_draws"] and local["verify"] == row["actual_verify_decoders"]
                and sum(local[a] for a in ACTIONS[:5]) == row["actual_core_transitions"]
                and sum(FEES[a]*local[a] for a in FEES) == row["actual_execution_tariff"], "Full original case totals differ")
        counts.update(local)
        case_reports.append({"case_id": row["case_id"], "role": row["role"], "mask": row["mask"],
                             "outputs_including_reference": local["delivery"], "actual_tree_unique_actor_factors": len(factors),
                             "actual_tree_first_cluster_leaf_counts": [len(weights(child)) for child in tree["children"]],
                             "actual_tree_pathlaw_mass": str(sum(law.values())),
                             "actual_execution_tariff_including_reference": sum(FEES[a]*local[a] for a in FEES)})
        for name in ("RESULTS.json", "CASE.json", "tree/TREE_EXECUTION.json", "tree/TOPOLOGY_BEFORE_TARGET.json"): bind(folder / name)
    require(gradients == 48 and native_cases == 26 and counts["encode"] == 32 and counts["delivery"] == 342
            and counts["actor"] == 548 and counts["verify"] == 65 and sum(counts[a] for a in ACTIONS[:5]) == 420,
            "Complete original actor/output/transition denominator differs")
    for name, value in counts.items():
        require(result["actual_operations"].get(name+"_attempt", 0) == result["actual_operations"].get(name+"_returned", 0) == value,
                "Independent topology differs from original actual operations: " + name)
    summaries = []
    for report in result["summaries"]:
        mask, old = report["mask"], report["statistics"]
        population = by_mask.pop(mask)
        require(len(population) == len({r[0] for r in population}) == old["independent_replicates"] == 8, "Missing paired primary vector")
        filename = root / f"summary-mask-{mask:02d}" / "RAW_AND_CENTERED_FULL_ACTOR_MOMENTS.npz"
        require(sha(filename) == report["raw_moments_sha256"], "Full original actor moments changed")
        aggregate, rising = [], []
        with np.load(filename, allow_pickle=False) as data:
            require(len(data.files) == 20, "Incomplete full4-block mean/covariance arrays")
            for i, (name, old_block) in enumerate(zip(names, old["blocks"], strict=True)):
                x = np.stack([row[1][0][name] for row in population])
                y = np.stack([row[1][1][name] for row in population])
                mx, my = x.mean(axis=0), y.mean(axis=0)
                # Independent centered two-pass covariance, not original Welford code.
                vx, vy = ((x-mx)**2).sum(axis=0), ((y-my)**2).sum(axis=0)
                d = y-x; vd = ((d-d.mean(axis=0))**2).sum(axis=0)
                for suffix, value in zip(("raw_mean", "cv_mean", "raw_m2", "cv_m2", "delta_m2"), (mx, my, vx, vy, vd), strict=True):
                    close(value, data[f"p{i:02d}_"+suffix], name+" "+suffix)
                fresh = {"raw_covariance_trace": float(vx.sum())/7, "cv_covariance_trace": float(vy.sum())/7,
                         "paired_difference_covariance_trace": float(vd.sum())/7,
                         "raw_mean_squared_norm": float(np.sum(mx*mx)), "cv_mean_squared_norm": float(np.sum(my*my)),
                         "paired_mean_difference_squared_norm": float(np.sum((my-mx)**2))}
                for field in TOTAL_FIELDS: close(fresh[field], old_block[field], name+" "+field)
                ratio = fresh["cv_covariance_trace"]/fresh["raw_covariance_trace"] if fresh["raw_covariance_trace"] else None
                require((ratio is None) == (old_block["cv_to_raw_variance_ratio"] is None), "Zero-variance denominator differs")
                if ratio is not None:
                    close(ratio, old_block["cv_to_raw_variance_ratio"], name+" covariance ratio")
                    if ratio > 1: rising.append({"parameter": name, "ratio": ratio})
                aggregate.append(fresh)
        total = {field: math.fsum(r[field] for r in aggregate) for field in TOTAL_FIELDS}
        total["cv_to_raw_variance_ratio"] = total["cv_covariance_trace"]/total["raw_covariance_trace"]
        total["paired_mean_discrepancy_over_trace_MCSE"] = math.sqrt(8*total["paired_mean_difference_squared_norm"]/total["paired_difference_covariance_trace"])
        for field, value in total.items(): close(value, old["whole_actor"][field], "whole actor "+field)
        summaries.append({"mask": mask, "independent_paired_primary_trees": 8, "complete_actor_blocks": 4,
                          "whole_actor": total, "variance_increase_blocks_retained": rising})
        bind(filename)
    require(not by_mask and len(summaries) == 3, "A whole-input gradient comparison was dropped")
    for name in ("RESULTS.json", "ADMISSION.json", "PLAN.json", "ALL_FILES.json"): bind(root / name)
    receipt = {"status": "passed_complete_retained_stopped_actor_arrays_topology_values_independent_numpy_review",
               "review_source_sha256": sha(Path(__file__).resolve()), "original_root": str(root), "original_result_sha256": EXPECTED,
               "source_pins": result["source_pins"], "original_inventory_sha256": sha(root / "ALL_FILES.json"),
               "complete_original_inventory_files_checked": len(manifest["files"]),
               "complete_original_inventory_bytes_checked": sum(r["bytes"] for r in manifest["files"].values()),
               "all29_original_case_topologies": case_reports, "independently_counted_actual_operations": dict(counts),
               "native_full_Q_and_recursive_value_cases": native_cases, "full_cross_cluster_PP_PQ_QQ_cases": native_cases,
               "actual_tree_stochastic_STOP_draws": stochastic_stops, "gradient_npz_archives_read": 24,
               "complete_actor_gradient_vectors_read": gradients, "actor_scalar_coordinates_read": actor_coordinates,
               "direct_actor_logit_partial_vectors_read": original_partial_rows, "direct_actor_logit_scalar_coordinates_read": logit_coordinates,
               "summary_npz_archives_read": 3, "all3_actor_variance_comparisons": summaries,
               "independent_array_comparisons": array_comparisons, "independent_scalar_comparisons": scalar_comparisons,
               "numerical_differences": numerical, "hash_bound_original_files": original_files,
               "numpy_version": np.__version__, "python_version": sys.version,
               "new_neural_forward": 0, "new_autograd": 0, "new_scientific_draws": 0, "optimizer_updates": 0,
               "scope": "Read-only all original files/hash, actual action topology, independent stopped path-law weights, complete native-interval Q/recursive/PP-PQ-QQ arithmetic, original48 full4-block actor gradients and direct partial pair identities, independent two-pass covariance. Native kernel enclosures and original Torch packet parity are retained evidence, not newly recomputed neural derivatives. Finite-tree actor gradients and8-replicate descriptive moments do not prove population-gradient equality or learning benefit."}
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x") as handle:
        json.dump(receipt, handle, sort_keys=True, indent=2, allow_nan=False); handle.write("\n")
    print(json.dumps({"status": receipt["status"], "receipt_sha256": sha(destination), "complete_actor_vectors": gradients}))


if __name__ == "__main__":
    main()
