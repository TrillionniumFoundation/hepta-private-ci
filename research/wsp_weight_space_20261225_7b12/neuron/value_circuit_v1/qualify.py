"""Exact finite qualifications of a factored value circuit; no model execution."""
import hashlib
import itertools
import json
import time
from fractions import Fraction as F
from pathlib import Path


ROOT = Path(__file__).resolve().parent
COUNTS = {"factored_nodes": 0, "bayes_nodes": 0, "flat_vectors": 0,
          "exact_dot_calls": 0, "kernel_propagations": 0}


def dot(a, b):
    COUNTS["exact_dot_calls"] += 1
    return sum((x*y for x, y in zip(a, b)), F(0))


def advance(q, matrix):
    COUNTS["kernel_propagations"] += 1
    return tuple(sum((q[i]*matrix[i][j] for i in range(3)), F(0)) for j in range(3))


def back(matrix, v):
    return tuple(dot(row, v) for row in matrix)


T = ((F(3, 4), F(1, 4), F(0)), (F(1, 8), F(3, 4), F(1, 8)),
     (F(0), F(1, 4), F(3, 4)))
I = tuple(tuple(F(i == j) for j in range(3)) for i in range(3))
ZERO = tuple(tuple(F(0) for _ in range(3)) for _ in range(3))
EMISSIONS = ((F(1), F(1, 2), F(0)), (F(0), F(1, 2), F(1)))
KERNELS = {
    3: tuple(tuple(tuple(T[i][j]*e[j] for j in range(3)) for i in range(3))
             for e in EMISSIONS)+(ZERO,),
    4: tuple(tuple(tuple(x/2 for x in row) for row in I) for _ in range(2))+(ZERO,)
}
COST = F(1, 10)
ETA = F(1, 3)


def utility(reward):
    return reward-5*max(-reward-ETA, F(0))


TERMINALS = {0: tuple(utility(F(0))-COST for _ in range(3)),
             1: tuple(utility(F(x))-COST for x in (-1, -1, 1)),
             2: tuple(utility(F(x))-COST for x in (1, 1, -1))}


def circuit(q, depth):
    COUNTS["factored_nodes"] += 1
    values = {a: dot(q, v) for a, v in TERMINALS.items()}
    if depth:
        for a, kernels in KERNELS.items():
            values[a] = -COST*sum(q)+sum(
                (max(circuit(advance(q, k), depth-1).values()) for k in kernels), F(0))
    return values


def bayes(b, depth):
    COUNTS["bayes_nodes"] += 1
    assert sum(b) == 1 and all(x >= 0 for x in b)
    values = {a: dot(b, v) for a, v in TERMINALS.items()}
    if depth:
        for a, kernels in KERNELS.items():
            value = -COST
            total = F(0)
            for k in kernels:
                raw = advance(b, k)
                probability = sum(raw)
                total += probability
                if probability:
                    posterior = tuple(x/probability for x in raw)
                    value += probability*max(bayes(posterior, depth-1).values())
            assert total == 1
            values[a] = value
    return values


def flat(depth):
    groups = {a: (v,) for a, v in TERMINALS.items()}
    if depth:
        child = flat(depth-1)
        all_vectors = tuple(v for vs in child.values() for v in vs)
        for a, kernels in KERNELS.items():
            projected = [tuple(dict.fromkeys(back(k, v) for v in all_vectors)) for k in kernels]
            vectors = []
            for choice in itertools.product(*projected):
                vectors.append(tuple(sum(x)-COST for x in zip(*choice)))
            groups[a] = tuple(dict.fromkeys(vectors))
    COUNTS["flat_vectors"] += sum(map(len, groups.values()))
    return groups


def selected(values):
    return max(sorted(values), key=lambda a: values[a])


def policy_and_residual(b, depth, epsilon):
    optimal_values = circuit(b, depth)
    perturbed = {a: v+(epsilon if a % 2 == 0 else -epsilon)
                 for a, v in optimal_values.items()}
    a = selected(perturbed)
    local = max(optimal_values.values())-optimal_values[a]
    assert 0 <= local <= 2*epsilon
    if a in TERMINALS:
        return optimal_values[a], local, F(1)
    value, residual, visits = -COST, local, F(1)
    for k in KERNELS[a]:
        raw = advance(b, k)
        probability = sum(raw)
        if probability:
            child, child_residual, child_visits = policy_and_residual(
                tuple(x/probability for x in raw), depth-1, epsilon)
            value += probability*child
            residual += probability*child_residual
            visits += probability*child_visits
    return value, residual, visits


def outward(value, scale):
    x = value*scale
    lo = x.numerator//x.denominator
    hi = -((-x.numerator)//x.denominator)
    return F(lo, scale), F(hi, scale)


def interval_dot(b, alpha, scale):
    lo = hi = F(0)
    for x, y in zip(b, alpha):
        xi, yi = outward(x, scale), outward(y, scale)
        corners = [a*c for a in xi for c in yi]
        lo += min(corners)
        hi += max(corners)
    return lo, hi


def tv(p, q):
    return sum(abs(x-y) for x, y in zip(p, q))/2


def trajectories(initial, matrix, depth):
    result = {(i,): x for i, x in enumerate(initial)}
    for _ in range(depth):
        result = {path+(j,): probability*matrix[path[-1]][j]
                  for path, probability in result.items() for j in range(3)}
    return result


def rec(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator),
            "display": float(x)}


def main():
    start = time.process_time()
    protocol_raw = (ROOT/"PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == protocol["source_sha256"]
    beliefs = [tuple(F(x, 4) for x in (i, j, 4-i-j))
               for i in range(5) for j in range(5-i)]
    for kernels in KERNELS.values():
        assert all(sum(k[i][j] for k in kernels for j in range(3)) == 1 for i in range(3))
    groups = flat(2)
    all_action_equalities = 0
    for b in beliefs:
        actual = circuit(b, 2)
        explicit = {a: max(dot(b, v) for v in vectors) for a, vectors in groups.items()}
        normalized = bayes(b, 2)
        assert actual == explicit == normalized
        all_action_equalities += len(actual)
        assert circuit(tuple(7*x/3 for x in b), 2) == {a: 7*v/3 for a, v in actual.items()}
        value, residual, visits = policy_and_residual(b, 2, F(1, 20))
        assert max(actual.values())-value == residual
        assert residual <= visits/10 <= F(3, 10)
    assert set(circuit((F(0),)*3, 2).values()) == {F(0)}
    interval_checks = 0
    max_width = F(0)
    alpha_cases = [(F(-24), F(1), F(-1, 3)), (F(7, 10), F(-5, 7), F(0)),
                   (F(-1, 2**49), F(1, 2**49), F(1, 3))]
    epsilon = F(1, 2**48)
    for b, alpha in itertools.product(beliefs, alpha_cases):
        lo, hi = interval_dot(b, alpha, 2**48)
        assert lo <= dot(b, alpha) <= hi
        assert hi-lo <= epsilon*(1+3*max(map(abs, alpha)))+6*epsilon**2
        max_width = max(max_width, hi-lo)
        interval_checks += 1
    changed = tuple(tuple((63*T[i][j]+I[i][j])/64 for j in range(3)) for i in range(3))
    one_step = max(tv(a, b) for a, b in zip(T, changed))
    trajectory_checks = 0
    for b in beliefs:
        left, right = trajectories(b, T, 3), trajectories(b, changed, 3)
        distance = sum(abs(left[k]-right[k]) for k in left)/2
        assert distance <= 1-(1-one_step)**3
        trajectory_checks += 1
    raw = tuple(tuple(x*(1+F((-1)**i, 1024)) for x in row) for i, row in enumerate(T))
    terminal = (F(-1), F(0), F(1))
    left = right = terminal
    for _ in range(3):
        left, right = back(raw, left), back(T, right)
    raw_error = max(abs(x-y) for x, y in zip(left, right))
    raw_bound = (1+F(1, 1024))**3-1
    assert raw_error <= raw_bound
    source = ROOT.parent/"e6_representation_v1/RESULT.json"
    raw_result = source.read_bytes()
    assert hashlib.sha256(raw_result).hexdigest() == protocol["E6_previous_result_sha256"]
    previous = json.loads(raw_result)
    corrections = [F(int(v["row_normalization_max_l1_change"]["numerator"]),
                     int(v["row_normalization_max_l1_change"]["denominator"]))
                   for v in previous["transition_sign_lumpability"]]
    maximum = max(corrections)
    e6_bound = (1+maximum)**6-1
    result = {"schema": "hepta-value-circuit-qualification-v1", "completed": True,
              "protocol_sha256": hashlib.sha256(protocol_raw).hexdigest(),
              "source_sha256": protocol["source_sha256"], "belief_grid_points": len(beliefs),
              "depth": 2, "all_legal_action_equalities": all_action_equalities,
              "positive_homogeneity_checks": len(beliefs), "zero_mass_passed": True,
              "Bellman_telescoping_and_regret_checks": len(beliefs),
              "Q48_interval_checks": interval_checks, "maximum_interval_width": rec(max_width),
              "trajectory_coupling_checks": trajectory_checks,
              "raw_terminal_algebra": {"error": rec(raw_error), "bound": rec(raw_bound)},
              "E6_previous_audit_reuse": {"sha256": protocol["E6_previous_result_sha256"],
                  "tables": len(corrections), "maximum_exact_row_L1_correction": rec(maximum),
                  "six_step_unit_terminal_raw_word_product_bound": rec(e6_bound),
                  "is_probability_TV_bound": False, "includes_F64_operations": False,
                  "includes_policy_or_Bayes_error": False},
              "counts": COUNTS, "new_model_forwards": 0, "new_checkpoint_candidates": 0,
              "new_holdout_reads": 0, "scientific_scope": "synthetic algebra qualification plus prior-audit arithmetic",
              "CPU_seconds": time.process_time()-start}
    with (ROOT/"RESULT.json").open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
