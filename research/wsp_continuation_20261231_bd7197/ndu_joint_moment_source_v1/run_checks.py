"""Independent path and geometric-law checks for the fixed-policy moment evaluator."""
from fractions import Fraction as Q
import hashlib
import json
from pathlib import Path
import resource
import signal
import time
import sys

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import joint_moments as M
START = time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
resource.setrlimit(resource.RLIMIT_AS, (128 * 1024 * 1024, 128 * 1024 * 1024))
signal.alarm(10)
CASES = []
COUNTS = {"evaluate_attempts": 0, "evaluate_returns": 0, "expected_rejections": 0,
          "enumerated_terminal_paths": 0, "model_calls": 0, "gradient_calls": 0,
          "RNG_calls": 0, "HIA_calls": 0, "new_checkpoint_or_financial_labels": 0}

def encode(value):
    if type(value) is Q:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if isinstance(value, dict):
        return {k: encode(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(v) for v in value]
    return value

def evaluate(edges, terminal, initial):
    COUNTS["evaluate_attempts"] += 1
    result = M.evaluate(edges, terminal, initial)
    COUNTS["evaluate_returns"] += 1
    return result

def record(name, result):
    CASES.append({"name": name, "pass": True, "result": encode(result)})

def enumerate_paths(edges, terminal, initial):
    # Uses the original joint event list and cumulative cash, without kernel matrices.
    work = [(i, p, Q(), 0) for i, p in enumerate(initial) if p]
    paths = []
    while work:
        state, mass, cash, depth = work.pop()
        assert depth <= 8 and len(paths) + len(work) <= 65536
        for kind, target, p, reward in edges[state]:
            branch_mass, branch_cash = mass * p, cash + reward
            if kind == "A":
                paths.append((branch_mass, branch_cash + terminal[target]))
            else:
                work.append((target, branch_mass, branch_cash, depth + 1))
    assert sum(p for p, g in paths) == 1
    COUNTS["enumerated_terminal_paths"] += len(paths)
    mean = sum((p * g for p, g in paths), Q())
    second = sum((p * g * g for p, g in paths), Q())
    return mean, second, len(paths)

def expect_reject(name, function, message):
    try:
        function()
    except M.ContractError as error:
        assert message in str(error), (name, str(error))
        COUNTS["expected_rejections"] += 1
        record(name, {"reason": str(error)})
    else:
        raise AssertionError("accepted invalid contract: " + name)

a = ((("A", 0, Q(1, 2), Q(-1, 2)), ("A", 1, Q(1, 2), Q(-3, 2))),)
b = ((("A", 0, Q(1, 2), Q(-3, 2)), ("A", 1, Q(1, 2), Q(-1, 2))),)
terminal, initial = (Q(2), Q()), (Q(1),)
ra, rb = evaluate(a, terminal, initial), evaluate(b, terminal, initial)
assert ra["kernel"]["B"] == rb["kernel"]["B"]
assert ra["kernel"]["c"] == rb["kernel"]["c"]
assert ra["mean"] == rb["mean"] == 0
assert ra["variance"] == Q(9, 4) and rb["variance"] == Q(1, 4)
ba, bb = M.ndu_bounds(ra["mean"], ra["second"]), M.ndu_bounds(rb["mean"], rb["second"])
assert bb[0] > ba[1]
record("same_marginal_absorption_and_mean_cost_different_joint_NDU",
       {"environment_A": ra, "environment_B": rb, "NDU_A_bounds": ba, "NDU_B_bounds": bb,
        "interpretation": "two different environment laws, not an achieved weight-edit gain"})

cycle = ((("T", 0, Q(1, 2), Q(-1, 4)),
          ("A", 0, Q(1, 4), Q()), ("A", 1, Q(1, 4), Q())),)
rc = evaluate(cycle, terminal, initial)
# Reset count has geometric failures with mean 1 and variance 2;
# terminal Bernoulli reward has mean 1 and variance 1 and is independent here.
assert rc["mean"] == Q(3, 4)
assert rc["variance"] == Q(9, 8)
assert rc["second"] == Q(27, 16)
assert rc["fundamental"] == ((Q(2),),)
record("cyclic_reset_against_independent_geometric_formula", rc)

dag = (
    (("T", 1, Q(1, 2), Q(1, 4)), ("T", 2, Q(1, 2), Q(-1, 8))),
    (("A", 0, Q(3, 4), Q(-1, 4)), ("A", 1, Q(1, 4), Q(-1, 4))),
    (("A", 0, Q(1, 2), Q(-1, 2)), ("A", 1, Q(1, 2), Q(-1, 2))),
)
g = (Q(2), Q(-1))
for name, alpha in (
    ("DAG_all_complete_paths", (Q(1), Q(), Q())),
    ("mixed_initial_state_includes_between_state_variance", (Q(), Q(1, 2), Q(1, 2))),
):
    result = evaluate(dag, g, alpha)
    mean, second, path_count = enumerate_paths(dag, g, alpha)
    assert (result["mean"], result["second"]) == (mean, second)
    if name.startswith("mixed"):
        conditional_variance_average = sum(
            (alpha[i] * (result["state_seconds"][i] - result["state_means"][i] ** 2)
             for i in range(3)), Q())
        assert result["variance"] > conditional_variance_average
    record(name, {"moments": result, "enumerated_terminal_paths": path_count})

new_g = (Q(3, 2), Q(1, 3))
rr = evaluate(dag, new_g, (Q(1), Q(), Q()))
mean, second, count = enumerate_paths(dag, new_g, (Q(1), Q(), Q()))
assert (rr["mean"], rr["second"]) == (mean, second)
assert rr["fundamental"] == result["fundamental"]
record("terminal_revaluation_same_transition_kernel", {"moments": rr, "path_count": count})

expect_reject("nonabsorbing_reset_rejected",
              lambda: evaluate(((("T", 0, Q(1), Q()),),), (Q(),), (Q(1),)),
              "SINGULAR_NOT_PROPER")
expect_reject("inexact_float_probability_rejected",
              lambda: evaluate(((("A", 0, 1.0, Q()),),), (Q(),), (Q(1),)),
              "EXACT_FRACTION_REQUIRED")
expect_reject("unnormalized_probability_rejected",
              lambda: evaluate(((("A", 0, Q(1, 2), Q()),),), (Q(),), (Q(1),)),
              "EXACT_ROW_PROBABILITY")
expect_reject("boolean_state_index_rejected",
              lambda: evaluate(((("A", False, Q(1), Q()),),), (Q(),), (Q(1),)),
              "EVENT_TARGET")
expect_reject("negative_probability_rejected",
              lambda: evaluate(((("A", 0, Q(-1), Q()),),), (Q(),), (Q(1),)),
              "POSITIVE_EVENT_PROBABILITY")
expect_reject("state_size_bound_rejected",
              lambda: evaluate(tuple((("A", 0, Q(1), Q()),) for i in range(9)),
                               (Q(),), (Q(1),) + (Q(),) * 8),
              "STATE_BOUND")
assert M.ndu_bounds(Q(3, 2), Q(9, 4)) == (Q(3, 2), Q(3, 2))
assert M.ndu_bounds(Q(2), Q(5), Q()) == (Q(2), Q(2))
for value in (Q(), Q(1, 9), Q(2), Q(13, 4), Q(5, 4), Q(7, 19)):
    low, high = M.sqrt_bounds(value)
    assert low >= 0 and low * low <= value <= high * high
record("outward_NDU_intervals_and_zero_risk_limit", {"sqrt_cases": 6})

sources = {}
for name in ("joint_moments.py", "run_checks.py", "METHOD_ZH.md"):
    raw = (ROOT / name).read_bytes()
    sources[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
report = {"schema": "hepta.joint-markov-moment.actual-checks.v1", "pass": True,
          "cases": CASES, "counts": COUNTS, "source": sources,
          "wall_prefix_seconds": time.monotonic() - START,
          "scope": "bounded independent fixed-policy mathematics checks",
          "real_trading_quality_evaluated": False, "production_adoptions": 0}
raw = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
with (ROOT / "ACTUAL_RESULT.json").open("xb") as output:
    output.write(raw)
    output.flush()
    import os
    os.fsync(output.fileno())
print(json.dumps({"pass": True, "cases": len(CASES), "counts": COUNTS,
                  "result_bytes": len(raw), "result_sha256": hashlib.sha256(raw).hexdigest()}))
