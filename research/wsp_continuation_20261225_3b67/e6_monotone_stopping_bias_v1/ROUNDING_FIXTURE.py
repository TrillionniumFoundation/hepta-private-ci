"""Fixed synthetic bias-rounding counterexample; never reads model or data."""
import hashlib
import json
from pathlib import Path
import resource
import struct
import sys
import time
from fractions import Fraction


def word(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def value(w):
    sign = -1 if w >> 63 else 1
    exponent, mantissa = (w >> 52) & 2047, w & ((1 << 52) - 1)
    if exponent == 2047:
        raise ValueError("nonfinite word")
    if exponent:
        mantissa |= 1 << 52
        power = exponent - 1075
    else:
        power = -1074
    return sign * Fraction(mantissa) * Fraction(2) ** power


def ratio(x):
    return str(x.numerator) + "/" + str(x.denominator)


def check_round(a, b, result, operation, records):
    wa, wb, wr = word(a), word(b), word(result)
    exact = value(wa) + (value(wb) if operation == "add" else -value(wb))
    rounded = value(wr)
    if rounded == 0:
        previous, following = value((1 << 63) | 1), value(1)
    elif rounded > 0:
        previous, following = value(wr - 1), value(wr + 1)
    else:
        previous, following = value(wr + 1), value(wr - 1)
    lower, upper = (previous + rounded) / 2, (rounded + following) / 2
    assert lower <= exact <= upper
    if exact == lower or exact == upper:
        assert wr & 1 == 0, "tie must round to even significand"
    records.append({"operation": operation,
                    "a_word": f"{wa:016x}", "b_word": f"{wb:016x}",
                    "result_word": f"{wr:016x}", "exact": ratio(exact),
                    "rounding_cell": [ratio(lower), ratio(upper)]})
    return result


def main():
    started_wall, started_cpu = time.monotonic(), time.process_time()
    source_sha, protocol_name, output_name = sys.argv[1:]
    resource.setrlimit(resource.RLIMIT_CPU, (2, 3))
    resource.setrlimit(resource.RLIMIT_AS, (64 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024,) * 2)
    source = Path(__file__).read_bytes()
    assert hashlib.sha256(source).hexdigest() == source_sha
    protocol_bytes = Path(protocol_name).read_bytes()
    protocol = json.loads(protocol_bytes)
    assert protocol["source_sha256"] == source_sha
    assert (sys.float_info.radix, sys.float_info.mant_dig, sys.float_info.max_exp,
            sys.float_info.min_exp, sys.float_info.rounds) == (2, 53, 1024, -1021, 1)
    checks = []
    a, t = 2.0 ** -52, 2.0 ** -54
    parent_bias = [a, -1.0, -2.0]
    candidate_bias = [check_round(x, t, x - t, "sub", checks) for x in parent_bias]
    pre_bias = {"root": [0.0, 1.0 + a, 0.0],
                "B": [-1.0, 0.0, 0.0],
                "C": [1.0, 0.0, 0.0],
                "D": [-1.0, 0.0, 0.0]}
    assert word(pre_bias["root"][1]) == 0x3ff0000000000001
    masks = {state: ([True] * 6 if state != "D" else
                     [True, False, False, False, True, True]) for state in pre_bias}
    policies, head_words = {}, {}
    for label, bias in (("parent", parent_bias), ("candidate", candidate_bias)):
        policies[label], head_words[label] = {}, {}
        for state, pre in pre_bias.items():
            q = [check_round(x, b, x + b, "add", checks) for x, b in zip(pre, bias)]
            scores = [0.0, *q, 0.0, 0.0]
            winner = max((i for i in range(6) if masks[state][i]), key=lambda i: scores[i])
            policies[label][state] = winner
            head_words[label][state] = [f"{word(x):016x}" for x in scores]
    assert policies == protocol["expected_policies"]
    transitions = {("root", 1): "B", ("root", 2): "C", ("C", 1): "D"}
    trajectories = {}
    for label, policy in policies.items():
        state, trace = "root", []
        for _ in range(4):
            action = policy[state]
            trace.append({"state": state, "action": action})
            if action in (0, 4, 5):
                break
            state = transitions[(state, action)]
        else:
            raise AssertionError("fixed DAG did not terminate")
        trajectories[label] = trace
    calls = {name: len(trace) for name, trace in trajectories.items()}
    assert calls == protocol["expected_calls"] == {"parent": 2, "candidate": 3}
    deltas = [value(word(new)) - value(word(old))
              for old, new in zip(parent_bias, candidate_bias)]
    assert deltas == [-Fraction(1, 1 << 54), Fraction(0), Fraction(0)]
    assert all(new <= old for old, new in zip(parent_bias, candidate_bias))
    assert len(checks) == protocol["expected_rounding_checks"] == 27
    parent_positive_states = [step["state"] for step in trajectories["parent"]]
    prefix_violations = [state for state in parent_positive_states
                         if policies["candidate"][state] not in
                         (policies["parent"][state], 0)]
    assert prefix_violations == ["root"]
    result = {"schema": "hepta.wsp.synthetic-bias-rounding-fixture.v1",
              "status": "passed", "scope": "fixed synthetic head and DAG; no Hepta model",
              "source_sha256": source_sha,
              "protocol_sha256": hashlib.sha256(protocol_bytes).hexdigest(),
              "t_exact": ratio(value(word(t))),
              "parent_bias_words": [f"{word(x):016x}" for x in parent_bias],
              "candidate_bias_words": [f"{word(x):016x}" for x in candidate_bias],
              "actual_parameter_deltas": [ratio(x) for x in deltas],
              "all_bias_nonincreasing": True,
              "policies": policies, "head_score_words": head_words,
              "trajectories": trajectories, "calls": calls,
              "prefix_gate_violations_on_parent_support": prefix_violations,
              "rounding_checks": checks,
              "counts": {"rounding_checks": len(checks), "synthetic_heads": 8,
                         "synthetic_DAG_rollouts": 2, "actual_Hepta_model_forwards": 0,
                         "TRAIN_TEST_checkpoint_reads": 0, "native_Core_calls": 0,
                         "weight_file_writes": 0},
              "resources": {"cpu_seconds": time.process_time() - started_cpu,
                            "wall_seconds": time.monotonic() - started_wall,
                            "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    with Path(output_name).open("x") as handle:
        json.dump(result, handle, indent=2, sort_keys=True)
        handle.write("\n")


if __name__ == "__main__":
    main()
