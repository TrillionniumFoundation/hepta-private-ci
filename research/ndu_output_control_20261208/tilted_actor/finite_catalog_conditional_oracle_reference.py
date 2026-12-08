"""Exact colliding-public catalog and positive-flow oracle; no neural/RNG work."""

import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path


CASES = [("a", b"visible-0", 0), ("b", b"visible-0", 0),
         ("c", b"visible-0", 1), ("d", b"visible-1", 1)]
WEIGHT, HORIZON = F(1, 4), 2


def policy(x, z):
    return F(1 + int(x == b"visible-1") + z, 4)


def edges(x, z):
    p = policy(x, z)
    return [(pa*pr, z ^ a ^ r) for a, pa in ((0, 1-p), (1, p))
            for r, pr in ((0, F(2, 3)), (1, F(1, 3)))]


def reciprocal(z, target):
    return F(1, 1 + (z == target))


def bernoulli_factory_mean(q, beta):
    return q/(beta+(1-beta)*q)


def backward(public, boundary):
    current = {(x, z): boundary(x, z) for x in public for z in (0, 1)}
    recorded = [{"time": HORIZON, "values": current}]
    for t in reversed(range(HORIZON)):
        following = {}
        for x in public:
            for z in (0, 1):
                q = sum(probability*current[x, zp] for probability, zp in edges(x, z))
                following[x, z] = bernoulli_factory_mean(q, F(1, 2))
                assert F(1, 2) <= following[x, z] <= 1
        current = following
        recorded.append({"time": t, "values": current})
    return current, recorded


def exact(value):
    if isinstance(value, F):
        return {"fraction": str(value), "decimal": float(value)}
    if isinstance(value, bytes):
        return value.hex()
    if isinstance(value, dict):
        return {str(key): exact(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [exact(item) for item in value]
    return value


def main(output):
    public = sorted({x for _, x, _ in CASES})
    groups = {x: [(key, target, WEIGHT) for key, px, target in CASES if px == x] for x in public}
    masses = {x: sum(weight for _, _, weight in groups[x]) for x in public}
    posterior = {x: {target: sum(w for _, y, w in groups[x] if y == target)/masses[x]
                     for target in (0, 1)} for x in public}
    assert masses == {b"visible-0": F(3, 4), b"visible-1": F(1, 4)}
    assert posterior[b"visible-0"] == {0: F(2, 3), 1: F(1, 3)}
    joint, histories = {}, {}
    for case, x, target in CASES:
        for history in itertools.product((0, 1), repeat=2*HORIZON):
            probability, z = WEIGHT, 0
            for step in range(HORIZON):
                action, noise = history[2*step:2*step+2]
                p = policy(x, z)
                probability *= (p if action else 1-p)*(F(1, 3) if noise else F(2, 3))
                z ^= action ^ noise
            key = (x, history)
            joint[key, target] = joint.get((key, target), F(0))+probability
            histories[key] = histories.get(key, F(0))+probability
    assert sum(histories.values()) == 1 and len(histories) == 32
    for key, probability in histories.items():
        for target in (0, 1):
            assert joint.get((key, target), F(0))/probability == posterior[key[0]][target]
    boundary = lambda x, z: sum(posterior[x][target]*reciprocal(z, target) for target in (0, 1))
    values, layers = backward(public, boundary)
    global_c = sum(masses[x]*values[x, 0] for x in public)
    assert bernoulli_factory_mean(global_c, F(1)) == global_c
    wrong_half_root = bernoulli_factory_mean(global_c, F(1, 2))
    wrong_fixed_target_c = F(0)
    for _, x, target in CASES:
        private, _ = backward([x], lambda px, z: reciprocal(z, target))
        wrong_fixed_target_c += WEIGHT*private[x, 0]
    assert wrong_half_root != global_c and wrong_fixed_target_c != global_c
    mean_class_utility = sum(masses[x]/values[x, 0] for x in public)
    assert mean_class_utility != 1/global_c
    x, z = b"visible-0", 0
    correct_leaf = boundary(x, z)
    shared_second = sum(posterior[x][target]*reciprocal(z, target)**2 for target in (0, 1))
    assert correct_leaf == F(2, 3) and shared_second == F(1, 2) != correct_leaf**2
    wrong_deduplicated = sum(reciprocal(z, target) for target in (0, 1))/2
    wrong_inverse_of_mean = 1/(1+posterior[x][z])
    assert wrong_deduplicated == F(3, 4) != correct_leaf
    assert wrong_inverse_of_mean == F(3, 5) != correct_leaf
    # Private-target-dependent action law violates conditional independence.
    leaked = posterior[x][1]*F(3, 4)/(posterior[x][0]*F(1, 4)+posterior[x][1]*F(3, 4))
    assert leaked == F(3, 5) != posterior[x][1]
    result = {"schema": "hepta.finite-catalog.conditional-target-oracle.exact-reference.v1", "status": "passed",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "cases": CASES, "case_weight": WEIGHT, "groups": groups, "class_masses": masses,
        "target_posteriors": posterior, "generated_complete_case_histories": 64,
        "observed_public_history_nodes": len(histories), "posterior_invariant_at_all_nodes": True,
        "horizon": HORIZON, "positive_flow_reciprocal_layers": layers,
        "virtual_beta_one_global_C": global_c, "global_U": 1/global_c,
        "wrong_virtual_half_root_U": 1/wrong_half_root,
        "wrong_private_target_reuse_U": 1/wrong_fixed_target_c,
        "wrong_mean_of_class_utilities": mean_class_utility,
        "correct_leaf_reciprocal": correct_leaf, "shared_hidden_target_second": shared_second,
        "independent_leaf_product": correct_leaf**2, "wrong_deduplicated_target_mean": wrong_deduplicated,
        "wrong_inverse_of_mean_kernel": wrong_inverse_of_mean, "leaked_action_target_posterior": leaked,
        "native_catalog_collision_or_neural_qualification_claimed": False,
        "random_draws": 0, "Torch_imports": 0, "neural_calls": 0, "optimizer_updates": 0, "provider_calls": 0}
    with Path(output).open("x") as stream:
        json.dump(exact(result), stream, sort_keys=True, indent=2, allow_nan=False); stream.write("\n")
    print(json.dumps({"status": "passed", "output": str(Path(output).resolve())}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    main(parser.parse_args().output)
