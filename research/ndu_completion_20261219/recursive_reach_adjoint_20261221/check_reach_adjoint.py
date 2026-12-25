"""Frozen finite Fraction qualification; execute only after publication authorization."""
import argparse
import hashlib
import itertools
import json
import pathlib
import traceback
from fractions import Fraction as F

from finite_oracle import reference

PLAN = {"profile_cases": 27, "counterexamples": 12, "case_records": 39,
        "physical_path_atoms": 108, "counterexample_atoms": 22, "atom_records": 130,
        "mathematical_checks": 294, "model_calls": 0, "optimizer_updates": 0,
        "dataset_reads": 0}
SOURCES = ("THEORY_ZH.md", "IMPLEMENTATION_CONTRACT_ZH.md", "finite_oracle.py",
           "check_reach_adjoint.py", "PROTOCOL.md")
INTERNAL, LEAVES = ((), (1,), (1, 1)), ((0,), (1, 0), (1, 1, 0), (1, 1, 1))
COST = {((), 0): 1, ((), 1): 2, ((1,), 0): 1, ((1,), 1): 2,
        ((1, 1), 0): 2, ((1, 1), 1): 3}
ZERO = (F(0), F(0))


def plus(a, b):
    return tuple(x + y for x, y in zip(a, b))


def times(c, a):
    return tuple(c * x for x in a)


def vsum(items):
    result = ZERO
    for item in items:
        result = plus(result, item)
    return result


def hidden_closed(theta, history):
    depth = len(history)
    slope = F(1, 4 ** (depth + 1)) + sum((F(1, 4 ** k) for k in range(1, depth + 1)), F(0))
    constant = sum((F(a, 4 ** (depth - i)) for i, a in enumerate(history)), F(0))
    return slope * theta + constant, slope


def local_tree(profile, theta, phi):
    """Handwritten local partials; h uses its closed form, independently of Dual."""
    nodes = {}

    def visit(n):
        h, ht = hidden_closed(theta, n)
        if n in LEAVES:
            value, direct = 1 + h + theta * phi + F(LEAVES.index(n), 8), (ht + phi, theta)
            nodes[n] = {"witness": value, "h": h,
                        "direct": times(-1 / value, direct) if profile == "entropic" else direct}
            return value
        values = tuple(visit(n + (a,)) for a in (0, 1))
        p, dp = (1 + phi + h) / 4, (ht / 4, F(1, 4))
        q, dq = (1 - p, p), (times(-1, dp), dp)
        local, dl = F(1, 8) + (h + theta * phi) / 16, ((ht + phi) / 16, theta / 16)
        extra = {}
        if profile == "affine":
            beta = tuple(1 / (1 + (theta + h) / 8 + phi * a / 16) for a in (0, 1))
            db = tuple(times(-b * b, ((1 + ht) / 8, F(a, 16))) for a, b in enumerate(beta))
            b = tuple(local - F(COST[n, a], 32) + beta[a] * values[a] for a in (0, 1))
            value = sum(q[a] * b[a] for a in (0, 1))
            alpha = tuple(q[a] * beta[a] for a in (0, 1))
            direct = vsum(times(q[a], plus(dl, times(values[a], db[a]))) for a in (0, 1))
            extra = {"beta": beta}
        elif profile == "entropic":
            value = sum(q[a] * values[a] for a in (0, 1))
            alpha = tuple(q[a] * values[a] / value for a in (0, 1))
            b, direct = tuple(-v / value for v in values), ZERO
        elif profile == "implicit":
            gamma, k = (phi + h) / 16, (theta + h) / 16
            dg, dk = (ht / 16, F(1, 16)), ((1 + ht) / 16, F(0))
            terms = tuple(v + gamma * v * v - F(COST[n, a], 32) for a, v in enumerate(values))
            value = (local + sum(q[a] * terms[a] for a in (0, 1))) / (1 - k)
            alpha = tuple(q[a] * (1 + 2 * gamma * v) / (1 - k) for a, v in enumerate(values))
            b = tuple(term / (1 - k) for term in terms)
            direct = times(1 / (1 - k), plus(dl, plus(times(sum(q[a] * v * v for a, v in enumerate(values)), dg), times(value, dk))))
            extra = {"gamma": gamma, "k": k, "local": local, "terms": terms}
        else:
            raise ValueError("unknown_profile")
        nodes[n] = {"witness": value, "h": h, "q": q, "dq": dq, "values": values,
                    "alpha": alpha, "b": b, "direct": direct, **extra}
        return value

    visit(())
    reach, adjoint = {(): F(1)}, {(): F(1)}
    for n in INTERNAL:
        for a in (0, 1):
            reach[n + (a,)] = reach[n] * nodes[n]["q"][a]
            adjoint[n + (a,)] = adjoint[n] * nodes[n]["alpha"][a]
    gradient = vsum(times(adjoint[n], plus(v["direct"],
        vsum(times(v["b"][a], v["dq"][a]) for a in (0, 1)) if n in INTERNAL else ZERO))
        for n, v in nodes.items())
    return nodes, reach, adjoint, gradient


def path_atoms(nodes, reach, adjoint):
    atoms = []
    for leaf in LEAVES:
        n, probability, cost, gradient, cv = (), F(1), 0, ZERO, ZERO
        for a in leaf:
            v, weight = nodes[n], adjoint[n] / reach[n]
            score, baseline = times(1 / v["q"][a], v["dq"][a]), 1 + v["h"] + F(len(n), 8)
            gradient = plus(gradient, times(weight, plus(v["direct"], times(v["b"][a], score))))
            cv = plus(cv, times(weight * baseline, score))
            probability *= v["q"][a]
            cost += COST[n, a]
            n += (a,)
        gradient = plus(gradient, times(adjoint[leaf] / reach[leaf], nodes[leaf]["direct"]))
        atoms.append({"path": leaf, "probability": probability, "resource_units": cost,
                      "zero_baseline_gradient": gradient, "baseline_control": cv,
                      "predictable_baseline_gradient": plus(gradient, times(-1, cv))})
    return atoms


def profile_identity(profile, nodes, reach, adjoint):
    if profile == "affine":
        for n in nodes:
            gamma, prefix = F(1), ()
            for a in n:
                gamma *= nodes[prefix]["beta"][a]
                prefix += (a,)
            if adjoint[n] / reach[n] != gamma:
                return False
        return True
    if profile == "entropic":
        return sum(adjoint[l] for l in LEAVES) == 1 and all(
            adjoint[l] == reach[l] * nodes[l]["witness"] / nodes[()]["witness"] for l in LEAVES)
    return all(v["witness"] * (1 - v["k"]) == v["local"] + sum(v["q"][a] * v["terms"][a] for a in (0, 1))
               and sum(v["alpha"]) > 1 and 0 <= v["k"] < 1 and v["gamma"] >= 0 and min(v["values"]) >= 0
               for n, v in nodes.items() if n in INTERNAL)


def counterexamples():
    half, theta = F(1, 2), F(1, 3)
    pair = [{"probability": half, "outcome": a} for a in (0, 1)]
    step = F(1, 12)
    quadratic = (((theta + step) ** 2 + 1) / 2 - ((theta - step) ** 2 + 1) / 2) / (2 * step)
    linear = (((theta + step) + 1) / 2 - ((theta - step) + 1) / 2) / (2 * step)
    yield "nonlinear_terminal_flattening", pair, [(quadratic, F(1, 3)), (quadratic != linear, True)], {"recursive_gradient": quadratic, "mean_leaf_gradient": linear}
    correct, mean_leaf = -half / (half * 2 + half), -half / 2
    yield "entropic_not_mean_leaf", pair, [(correct, F(-1, 3)), (mean_leaf != correct, True)], {"recursive_gradient": correct, "mean_leaf_gradient": mean_leaf}
    actual, tilted = half * 1 + half * 3, F(2, 3) * 1 + F(1, 3) * 3
    yield "physical_cost_not_sensitivity", pair, [(actual, F(2)), (tilted != actual and tilted == F(5, 3), True)], {"physical_cost": actual, "sensitivity_cost": tilted}
    draws = [{"probability": half, "value": x} for x in (half, F(3, 2))]
    mean = sum(x["probability"] * x["value"] for x in draws)
    square = sum(x["probability"] * x["value"] ** 2 for x in draws)
    yield "unbiased_value_jensen", draws, [(mean, F(1)), (square == F(5, 4) and square != mean * mean, True)], {"mean_input": mean, "mean_square": square}
    ratio = sum(x["probability"] / x["value"] for x in draws)
    yield "unbiased_denominator_ratio", draws, [((F(1), mean), (F(1), F(1))), (ratio == F(4, 3) and ratio != 1, True)], {"mean_ratio": ratio, "ratio_of_means": 1 / mean}
    yield "correlated_unbiased_products", draws, [((mean, mean), (F(1), F(1))), (square == F(5, 4) and square != 1, True)], {"mean_product": square, "product_of_means": mean * mean}
    scored = [{"probability": half, "outcome": a, "score": (a - half) / (half * half),
               "weight": 1 + a - half} for a in (0, 1)]
    ew = sum(x["probability"] * x["weight"] for x in scored)
    ews = sum(x["probability"] * x["weight"] * x["score"] for x in scored)
    yield "unbiased_weight_not_predictable", scored, [(ew, F(1)), (ews, F(1))], {"mean_weight": ew, "false_zero_mean_control": ews, "added_bias": -ews}
    eas = sum(x["probability"] * x["outcome"] * x["score"] for x in scored)
    yield "action_dependent_baseline", scored, [(eas, F(1)), (-eas, F(-1))], {"true_gradient": F(0), "wrong_baseline_gradient": -eas}
    signed = [{"probability": half, "sensitivity": a, "leaf_direct": d}
              for a, d in ((F(1), F(0)), (F(-1), F(1)))]
    signed_gradient = sum(x["probability"] * x["sensitivity"] / half * x["leaf_direct"] for x in signed)
    yield "nonmonotone_signed_adjoint", signed, [(signed_gradient, F(-1)), (1 - F(3, 4) < 1 - half, True)], {"signed_gradient": signed_gradient, "value_before": 1 - half, "value_after_child_increase": 1 - F(3, 4)}
    boundary = [{"probability": F(1), "outcome": 0, "support_score_estimate": F(0)}]
    right_derivative = ((F(1, 4) * 1 + F(3, 4) * 0) - 0) / F(1, 4)
    yield "zero_reach_boundary", boundary, [(right_derivative, F(1)), (boundary[0]["support_score_estimate"], F(0))], {"right_derivative": right_derivative, "observed_support_score": F(0)}
    yield "ancestor_score_double_count", scored, [(eas, F(1)), (eas + eas, F(2))], {"correct_gradient": eas, "double_counted_gradient": eas + eas}
    one = [{"probability": F(1), "theta": half, "leaf": half, "sensitivity": 2 * half}]
    proper = ((half + step) ** 2 - (half - step) ** 2) / (2 * step)
    undetached = (2 * (half + step) ** 2 - 2 * (half - step) ** 2) / (2 * step)
    yield "missing_adjoint_stop_gradient", one, [(proper, F(1)), (undetached, F(2))], {"proper_gradient": proper, "undetached_surrogate_gradient": undetached}


def encode(value):
    if isinstance(value, F):
        return str(value)
    raise TypeError(type(value).__name__)


def json_text(value):
    return json.dumps(value, default=encode, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def source_snapshot():
    base = pathlib.Path(__file__).resolve().parent
    freeze = json.loads((base / "SOURCE_FREEZE.json").read_text())
    actual = {name: identity(base / name) for name in SOURCES}
    if freeze["plan"] != PLAN or freeze["files"] != actual:
        raise ValueError("source_freeze_mismatch")
    return actual


class Records:
    def __init__(self, output):
        self.handles = {kind: (output / (kind + ".jsonl")).open("x", encoding="utf-8")
                        for kind in ("cases", "atoms", "checks")}
        self.counts = {kind: 0 for kind in self.handles}

    def write(self, kind, value):
        self.handles[kind].write(json_text(value))
        self.handles[kind].flush()
        self.counts[kind] += 1

    def check(self, case, name, actual, expected):
        passed = actual == expected
        self.write("checks", {"case": case, "check": name, "actual": actual,
                              "expected": expected, "passed": passed})
        if not passed:
            raise AssertionError(case + ":" + name)

    def close(self):
        for handle in self.handles.values():
            handle.close()


def qualify(records):
    grid = (F(1, 4), F(1, 2), F(3, 4))
    for profile, theta, phi in itertools.product(("affine", "entropic", "implicit"), grid, grid):
        case = profile + ":" + str(theta) + ":" + str(phi)
        nodes, reach, adjoint, gradient = local_tree(profile, theta, phi)
        ref, atoms = reference(profile, theta, phi), path_atoms(nodes, reach, adjoint)
        mass = sum(x["probability"] for x in atoms)
        resource = sum(x["probability"] * x["resource_units"] for x in atoms)
        occupation = sum(reach[n] * sum(v["q"][a] * COST[n, a] for a in (0, 1))
                         for n, v in nodes.items() if n in INTERNAL)
        tests = [("positive_legal_probabilities", all(0 < p < 1 for n in INTERNAL for p in nodes[n]["q"]), True),
                 ("physical_mass", mass, F(1)), ("path_budget", all(x["resource_units"] <= 7 for x in atoms), True),
                 ("physical_resource_occupation", resource, occupation),
                 ("monotone_child_partials", all(x >= 0 for n in INTERNAL for x in nodes[n]["alpha"]), True),
                 ("independent_dual_and_adjoint", (gradient, nodes[()]["witness"]), (ref["gradient"], ref["root_witness"])),
                 ("zero_baseline_path_mean", vsum(times(x["probability"], x["zero_baseline_gradient"]) for x in atoms), gradient),
                 ("predictable_baseline_path_mean", vsum(times(x["probability"], x["predictable_baseline_gradient"]) for x in atoms), gradient),
                 ("baseline_zero_mean", vsum(times(x["probability"], x["baseline_control"]) for x in atoms), ZERO),
                 ("profile_identity", profile_identity(profile, nodes, reach, adjoint), True)]
        records.write("cases", {"case": case, "profile": profile, "theta": theta, "phi": phi,
            "reference": ref, "adjoint_gradient": gradient, "physical_resource_mean": resource,
            "sensitivity_weighted_leaf_resource_not_physical_mean": sum(adjoint[x["path"]] * x["resource_units"] for x in atoms),
            "nodes": [{"history": n, "reach": reach[n], "adjoint": adjoint[n], **v} for n, v in sorted(nodes.items())]})
        for atom in atoms:
            records.write("atoms", {"case": case, **atom})
        for name, actual, expected in tests:
            records.check(case, name, actual, expected)
    for case, atoms, tests, values in counterexamples():
        records.write("cases", {"case": case, "profile": "counterexample", "comparisons": tests, "values": values})
        for atom in atoms:
            records.write("atoms", {"case": case, **atom})
        for i, (actual, expected) in enumerate(tests):
            records.check(case, "analytic_" + str(i), actual, expected)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=pathlib.Path, required=True)
    args = parser.parse_args()
    before = source_snapshot()
    args.output.mkdir(parents=True, exist_ok=False)
    records = Records(args.output)
    result, code = {"passed": False, "plan": PLAN, "identity_before": before}, 1
    try:
        qualify(records)
        expected = {"cases": PLAN["case_records"], "atoms": PLAN["atom_records"], "checks": PLAN["mathematical_checks"]}
        if records.counts != expected:
            raise ValueError("declared_count_mismatch")
        after = source_snapshot()
        if after != before:
            raise ValueError("source_changed")
        result.update(passed=True, identity_after=after)
        code = 0
    except BaseException as error:
        result["failure"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
        (args.output / "FAILURE.json").write_text(json_text(result["failure"]), encoding="utf-8")
    finally:
        records.close()
        result["observed_counts"] = records.counts
        (args.output / "RESULT.json").write_text(json_text(result), encoding="utf-8")
        members = {p.name: identity(p) for p in sorted(args.output.iterdir()) if p.is_file()}
        (args.output / "MANIFEST.json").write_text(json_text({"files": members, "excludes_self": True}), encoding="utf-8")
    print(json_text({"passed": result["passed"], **records.counts}), end="")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
