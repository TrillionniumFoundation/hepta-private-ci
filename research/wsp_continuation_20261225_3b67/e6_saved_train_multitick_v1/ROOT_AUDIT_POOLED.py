"""Independent exact ascending-CDF audit of already saved pooled PMFs.

No imports from the implementation under audit, no graph propagation, and no
world, model, threshold, selection or parameter queries.
"""
import gzip
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
import resource
import sys
import time

HERE = Path(__file__).resolve().parent
PINS = {
    "reference/ORIGINAL_POOLED_BASELINE.json": (65179, "6d58436453ce9c8ba79f242f9e399c9c1516ecfb974109e8a9838095d830c2ef"),
    "data_q1/POOLED_REPORT.json": (83240, "2a5af01785bec757e14aca65a50601495191e79ef85e416631125a916158d20b"),
    "data_q1/POOLED_COMPOSITE.jsonl.gz": (11901, "d9027d07c7f917fbc583b3e2eec8a369a3362240d21ddf0c8246d2bd7db55b9c"),
    "data_q1/RESULT.json": (3222, "072b2ae54d25b5f5156366f2c92658f830a31a4022c9b5e4c11527e931f6d9ce"),
}


def read(name):
    path = HERE / name
    assert path.resolve(strict=True) == path and path.stat().st_nlink == 1
    raw = path.read_bytes()
    assert (len(raw), hashlib.sha256(raw).hexdigest()) == PINS[name]
    return raw


def parse(rows):
    assert type(rows) is list and 1 <= len(rows) <= 65536
    out = {}
    for row in rows:
        assert type(row) is list and len(row) == 3
        x, n, p = row
        assert type(x) is str and type(n) is int and type(p) is str
        x, p = F(x), F(p)
        assert -3 <= x <= 1 and 1 <= n <= 7 and 0 < p <= 1
        assert (x, n) not in out
        out[x, n] = p
    assert sum(out.values(), F()) == 1
    return out


def metrics(distribution, supplied_eta):
    # An ascending-CDF overlap integral, rather than the producer's descending
    # tail depletion algorithm. Different calls with equal loss share a bucket.
    losses = {}
    mean = calls = F()
    for (x, n), p in distribution.items():
        losses[-x] = losses.get(-x, F()) + p
        mean += p * x
        calls += p * n
    cdf = integral = overlap_mass = F()
    for loss, mass in sorted(losses.items()):
        right = cdf + mass
        overlap = max(F(), right - max(cdf, F(19, 20)))
        integral += overlap * loss
        overlap_mass += overlap
        cdf = right
    assert cdf == 1 and overlap_mass == F(1, 20)
    risk = 20 * integral
    eta = F(supplied_eta)
    hinge = sum((p * max(F(), -x - eta) for (x, _n), p in distribution.items()), F())
    strict = sum((p for loss, p in losses.items() if loss > eta), F())
    weak = sum((p for loss, p in losses.items() if loss >= eta), F())
    assert strict <= F(1, 20) <= weak and risk == eta + 20 * hinge
    return {"mean": mean, "calls": calls, "risk": risk,
            "J": mean - risk / 4 - calls / 100, "eta": eta,
            "hinge": hinge, "tail_mass_strict": strict, "tail_mass_weak": weak}


def main():
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (5, 8))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20,) * 2)
    start, cpu = time.monotonic(), time.process_time()
    original = {name: read(name) for name in PINS}
    before = json.loads(original["reference/ORIGINAL_POOLED_BASELINE.json"])
    report = json.loads(original["data_q1/POOLED_REPORT.json"])
    producer = json.loads(original["data_q1/RESULT.json"])
    assert producer["passed"] is True and producer["worlds_completed"] == 128
    assert producer["source_after_complete"] and producer["inputs_after_complete"]
    assert producer["new_model_calls"] == producer["TEST_reads"] == producer["new_parameter_writes"] == 0
    raw = gzip.decompress(original["data_q1/POOLED_COMPOSITE.jsonl.gz"])
    assert len(raw) <= 16 << 20
    old = parse(before["joint_pmf"])
    new = parse([json.loads(line) for line in raw.splitlines()])
    verified = {}
    for label, distribution in (("baseline", old), ("composite", new)):
        result = metrics(distribution, report[label]["eta"])
        assert set(result) == set(report[label])
        assert all(value == F(report[label][key]) for key, value in result.items())
        verified[label] = result
    assert all(F(before["metrics"][k]) == verified["baseline"][k] for k in before["metrics"])
    eta0 = F("42604052474924893/36028797018963968")
    assert F(report["fixed_eta"]) == verified["baseline"]["eta"] == eta0
    def hinge_at(distribution):
        return sum((p * max(F(), -x - eta0) for (x, _n), p in distribution.items()), F())
    delta = {k: verified["composite"][k] - verified["baseline"][k]
             for k in ("mean", "risk", "calls", "J")}
    assert all(v == F(report["actual_changes"][k]) for k, v in delta.items())
    vector = {"mean": delta["mean"], "calls": delta["calls"],
              "hinge": hinge_at(new) - hinge_at(old)}
    assert all(v == F(report["vector_change"][k]) for k, v in vector.items())
    lower = vector["mean"] - 5 * vector["hinge"] - vector["calls"] / 100
    assert lower == F(report["J_lower"]) > 0
    assert delta["J"] >= lower and delta["risk"] <= 20 * vector["hinge"] <= 0
    assert delta["mean"] >= 0 and delta["calls"] <= 0
    assert all(read(name) == value for name, value in original.items())
    result = {
        "schema": "hepta.saved-multitick.independent-pooled-audit.v1", "passed": True,
        "method": "independent exact ascending CDF overlap integral; no producer modules imported",
        "inputs": {k: {"bytes": v[0], "sha256": v[1]} for k, v in PINS.items()},
        "atoms": {"baseline": len(old), "composite": len(new)},
        "independent_tail_integrals": 2, "exact_report_metric_equalities": 16,
        "exact_change_equalities": 4, "exact_fixed_eta_vector_equalities": 3,
        "exact_NDU_lower_bound_and_CVaR_bound_verified": True,
        "input_after_identity": True, "new_graph_propagations": 0, "new_model_calls": 0,
        "new_TRAIN_or_TEST_queries": 0, "new_selection_passes": 0, "new_parameter_writes": 0,
        "decimal_display_only": {label: {k: float(v) for k, v in values.items()}
                                 for label, values in verified.items()},
        "delta_decimal_display_only": {k: float(v) for k, v in delta.items()},
        "strict_relative_improvement": True,
        "absolute_positive_NDU_gate_passed": verified["composite"]["J"] > 0,
        "policy_implemented_as_shared_weights": False, "decision": None,
        "process_cpu_seconds": time.process_time() - cpu,
        "wall_seconds": time.monotonic() - start, "python": sys.version,
    }
    path = HERE / "ROOT_SAVED_POOLED_AUDIT.json"
    payload = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(payload)
    print(json.dumps({"passed": True, "bytes": len(payload),
                      "sha256": hashlib.sha256(payload).hexdigest(),
                      "delta": result["delta_decimal_display_only"],
                      "absolute_positive_NDU_gate_passed": result["absolute_positive_NDU_gate_passed"]},
                     sort_keys=True))


if __name__ == "__main__":
    main()
