"""Reweight frozen full trees under an explicit, fixed action-quantizer menu."""

import argparse
import hashlib
import importlib.util
import json
import tarfile
from fractions import Fraction as F
from pathlib import Path

from quantization import quantize, total_variation, trajectory_tv_bound

HERE = Path(__file__).parent
AUDIT = HERE.parent / "scientific_results/independent_review/audit_s32.py"
AUDIT_SHA = "108c3b898b8bd813f4cdd1b3e0a953964646a5e61187bbdfedbd415e1a7bf702"
ARCHIVES = {"s32": "ndu_persistent_s32_17c28d0_noncheckpoint_originals.tar.gz",
            "pure": "ndu_pure_supervised_6c429d1_noncheckpoint_originals.tar.gz"}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load_arithmetic():
    assert digest(AUDIT.read_bytes()) == AUDIT_SHA, "reviewed arithmetic source changed"
    spec = importlib.util.spec_from_file_location("reviewed_ndu_arithmetic", AUDIT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def represented(node):
    p = tuple(F(int(a), int(b)) for a, b in node["normalized_represented_probabilities"])
    legal = tuple(node["legal_actions"])
    assert len(p) == 5 and sum(p) == 1
    assert all(p[i] > 0 if i in legal else p[i] == 0 for i in range(5))
    return p, legal


def distributions(tree, setting):
    result = []
    for node in tree["policy_nodes"]:
        p, legal = represented(node)
        if setting["scheme"] == "represented-continuous":
            result.append(p)
        else:
            counts = quantize(p, legal, setting["shares"], setting["scheme"])
            result.append(tuple(F(n, setting["shares"]) for n in counts))
    assert len(result) == 9
    return tuple(result)


def path_weights(tree, policy):
    assert len(tree["leaves"]) == 73 and len(tree["first_branches"]) == 8
    root = policy[0]
    weights = []
    for leaf in tree["leaves"]:
        path = leaf["path"]
        if path == ["STOP"]:
            probability = root[4]
        else:
            first, sign = path[0:2]
            assert first in range(4) and sign in (-1, 1)
            branch_index = 2 * first + (sign == 1)
            branch = tree["first_branches"][branch_index]
            node = tree["policy_nodes"][branch_index + 1]
            assert branch["first_action"] == first
            assert branch["public_key"] == node["public_history_sha256"]
            assert tree["leaves"][branch["stop_leaf"]]["path"] == [first, sign, "STOP"]
            second = policy[branch_index + 1]
            if len(path) == 3:
                assert path[2] == "STOP"
                probability = root[first] * second[4] / 2
            else:
                last, last_sign = path[2:4]
                assert len(path) == 4 and last in range(4) and last_sign in (-1, 1)
                probability = root[first] * second[last] / 4
        weights.append(probability)
    assert sum(weights) == 1 and all(w >= 0 for w in weights)
    return tuple(weights)


def summarize(trees, setting, arithmetic):
    weights, policies, continuous_weights, continuous_policies = [], [], [], []
    seen = {}
    for tree in trees:
        p = distributions(tree, setting)
        cp = distributions(tree, {"scheme": "represented-continuous", "shares": None})
        weights.append(path_weights(tree, p))
        policies.append(p)
        continuous_weights.append(path_weights(tree, cp))
        continuous_policies.append(cp)
        for node, vector in zip(tree["policy_nodes"], p):
            key = node["public_history_sha256"]
            value = (tuple(node["legal_actions"]), vector)
            assert seen.setdefault(key, value) == value
    moments = {name: F(0) for name in ("joint_quality", "logical_fee", "net_reward",
                                      "refinement_depth", "structural_failure")}
    atoms = []
    for tree, probabilities in zip(trees, weights):
        for leaf, p in zip(tree["leaves"], probabilities):
            p /= 8
            reward = arithmetic.frac(leaf["reward"])
            moments["joint_quality"] += p * arithmetic.frac(leaf["quality"])
            moments["logical_fee"] += p * arithmetic.frac(leaf["fee"])
            moments["net_reward"] += p * reward
            moments["refinement_depth"] += p * leaf["depth"]
            moments["structural_failure"] += p * int(not leaf["structural_complete"])
            if p:
                atoms.append((p, reward))
    ce = arithmetic.ce_enclosure(tuple(atoms))
    node_tv = [total_variation(a, b) for p, cp in zip(policies, continuous_policies)
               for a, b in zip(p, cp)]
    trajectory_tv = sum(total_variation(a, b)
                        for a, b in zip(weights, continuous_weights)) / 8
    coupling = sum(trajectory_tv_bound((node_tv[9*i], max(node_tv[9*i+1:9*i+9])))
                   for i in range(8)) / 8
    assert trajectory_tv <= coupling
    if setting == {"scheme": "reserve-one", "shares": 16}:
        for tree, probabilities in zip(trees, weights):
            assert probabilities == tuple(F(x["count"], 1024) for x in tree["leaves"])
    vectors = {v for p in policies for v in p}
    record = {"setting": setting,
              "moments": {k: arithmetic.qrecord(v) for k, v in moments.items()},
              "ce": arithmetic.interval_record(ce),
              "distinct_probability_vectors": len(vectors),
              "max_node_tv_from_continuous": arithmetic.qrecord(max(node_tv)),
              "full_trajectory_tv_from_continuous": arithmetic.qrecord(trajectory_tv),
              "coupling_tv_upper_bound": arithmetic.qrecord(coupling),
              "weight_identity_sha256": digest(json.dumps(
                  [[[str(v.numerator), str(v.denominator)] for v in row] for row in weights],
                  separators=(",", ":")).encode())}
    return record, ce


def run(archive_directory):
    plan_raw = (HERE / "QUANTIZATION_PLAN.json").read_bytes()
    plan = json.loads(plan_raw)
    arithmetic = load_arithmetic()
    results, identities = {}, []
    for group, name in ARCHIVES.items():
        archive_path = archive_directory / name
        raw = archive_path.read_bytes()
        assert digest(raw) == plan["archive_sha256"][name]
        with tarfile.open(archive_path) as archive:
            names = archive.getnames()
            assert len(names) == len(set(names))
            for arm in plan["cohorts"][group]:
                trees = []
                for i in range(8):
                    member = f"calculation/{arm}/eval_final/tree_{i:02}.json"
                    entry = archive.getmember(member)
                    assert entry.isfile() and 0 < entry.size < 200_000
                    data = archive.extractfile(entry).read()
                    trees.append(json.loads(data, object_pairs_hook=arithmetic.unique))
                    identities.append({"archive": name, "member": member,
                                       "bytes": len(data), "sha256": digest(data)})
                rows, bounds = [], []
                for setting in plan["policy_menu"]:
                    row, interval = summarize(trees, setting, arithmetic)
                    rows.append(row)
                    bounds.append(interval)
                for row, interval in zip(rows, bounds):
                    row["ce_minus_original_M16"] = arithmetic.interval_record(
                        arithmetic.subtract_interval(interval, bounds[0]))
                    row["ce_minus_continuous"] = arithmetic.interval_record(
                        arithmetic.subtract_interval(interval, bounds[-1]))
                results[group + "/" + arm] = rows
        assert digest(archive_path.read_bytes()) == plan["archive_sha256"][name]
    return {"schema": plan["schema"], "passed": True, "scope": plan["scope"],
            "plan_sha256": digest(plan_raw), "new_neural_training": False,
            "model_forward_calls": 0, "original_archive_bytes_unchanged": True,
            "tree_count": len(identities), "counterfactual_arm_setting_laws": 42,
            "arithmetic_source_sha256": AUDIT_SHA,
            "source_sha256": {name: digest((HERE / name).read_bytes())
                              for name in ("quantization.py", "quantization_sweep.py")},
            "input_tree_identities": identities, "arms": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archives", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=HERE / "quantization_results.json")
    args = parser.parse_args()
    results = run(args.archives)
    args.output.write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"passed": results["passed"], "tree_count": results["tree_count"],
                      "counterfactual_laws": results["counterfactual_arm_setting_laws"],
                      "result": str(args.output)}, sort_keys=True))
