"""Run the frozen finite-state scientific qualification, retaining all attempts."""

import argparse
import datetime
import hashlib
import itertools
import json
import platform
import sys
import time
import traceback
from pathlib import Path

import mpmath
import numpy as np
import scipy

import model
import oracles


ROOT = Path(__file__).resolve().parent


class Checks:
    def __init__(self):
        self.records = []
        self.failures = []
        self.groups = {}

    def near(self, name, actual, expected, atol, rtol):
        actual, expected = np.asarray(actual), np.asarray(expected)
        ratio = np.abs(actual-expected)/(atol+rtol*np.abs(expected))
        finite = np.all(np.isfinite(actual)) and np.all(np.isfinite(expected))
        maximum = float(np.max(ratio)) if finite else float("inf")
        passed = finite and maximum <= 1
        record = {"name": name, "passed": bool(passed),
                  "max_tolerance_ratio": maximum if np.isfinite(maximum) else None}
        self.records.append(record)
        group = name.split(":")[0]
        summary = self.groups.setdefault(group, {"count": 0, "failed": 0,
                                                 "max_tolerance_ratio": 0.0})
        summary["count"] += 1
        summary["failed"] += int(not passed)
        if np.isfinite(maximum):
            summary["max_tolerance_ratio"] = max(summary["max_tolerance_ratio"],
                                                  maximum)
        else:
            summary["nonfinite_comparisons"] = summary.get("nonfinite_comparisons", 0)+1
        if not passed:
            self.failures.append({**record, "actual": actual.tolist(),
                                  "expected": expected.tolist()})

    def condition(self, name, passed, details=None):
        record = {"name": name, "passed": bool(passed), "details": details}
        self.records.append(record)
        group = name.split(":")[0]
        summary = self.groups.setdefault(group, {"count": 0, "failed": 0})
        summary["count"] += 1
        summary["failed"] += int(not passed)
        if not passed:
            self.failures.append(record)


def _hashes():
    return {name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
            for name in ("PROTOCOL.json", "model.py", "oracles.py", "qualify.py")}


def run(checks, report, protocol):
    grid = protocol["grid"]
    gates = protocol["gates"]
    value_tol = (gates["value_atol"], gates["value_rtol"])
    jac_tol = (gates["jacobian_atol"], gates["jacobian_rtol"])
    moment_tol = (gates["moment_atol"], gates["moment_rtol"])
    cases = list(itertools.product(grid["rates"], grid["initial"],
                                   grid["duration"], grid["eta"]))
    report["grid_case_count"] = len(cases)
    for k, rates in enumerate(grid["rates"]):
        q = model.generator(rates)
        off = q-np.diag(np.diag(q))
        checks.near(f"generator:{k}:conservation", q.sum(axis=0),
                    np.zeros(4), gates["generator_atol"], 0)
        checks.condition(f"generator:{k}:offdiagonal", bool(np.min(off) >= 0))
        checks.near(f"generator:{k}:explicit", q,
                    oracles.explicit_generator(rates, [0, 0])[0],
                    gates["generator_atol"], 0)
    for index, (rates, initial, duration, eta) in enumerate(cases):
        report["active_case"] = {"group": "grid", "index": index}
        result = model.step(rates, duration, eta, initial)
        expected_value, expected_jac = oracles.uniformization(
            rates, duration, eta, initial)
        checks.near(f"uniformization_value:{index}", result.value,
                    expected_value, *value_tol)
        checks.near(f"uniformization_jacobian:{index}", result.jacobian,
                    expected_jac, *jac_tol)
        law = result.value[1:]
        checks.condition(f"probability:{index}", bool(
            np.min(law) >= -gates["simplex_atol"]
            and abs(law.sum()-1) <= gates["simplex_atol"]))
        poisson_bound = duration*np.expm1(eta).sum()
        checks.condition(f"count_transform_bound:{index}", bool(
            -gates["simplex_atol"] <= result.value[0]
            <= poisson_bound+gates["simplex_atol"]))
        if eta == [0.0, 0.0]:
            observed = np.r_[law[1]+law[3], law[2]+law[3], law[3],
                             result.jacobian[0, 4:6]]
            checks.near(f"physical_moments:{index}", observed,
                        oracles.physical_moments(rates, duration, initial),
                        *moment_tol)
        if (index+1) % 160 == 0:
            print(f"grid {index+1}/{len(cases)}, failed gates={len(checks.failures)}",
                  flush=True)
    selected = [(37*k+11) % 960 for k in range(32)]
    report["high_precision_indices"] = selected
    for k, index in enumerate(selected):
        report["active_case"] = {"group": "high_precision", "index": index}
        rates, initial, duration, eta = cases[index]
        result = model.step(rates, duration, eta, initial)
        value, jac = oracles.high_precision(rates, duration, eta, initial)
        checks.near(f"mp80_value:{index}", result.value, value, *value_tol)
        checks.near(f"mp80_jacobian:{index}", result.jacobian, jac, *jac_tol)
        if (k+1) % 8 == 0:
            print(f"mp80 {k+1}/32, failed gates={len(checks.failures)}", flush=True)
    for k, (duration, eta) in enumerate(itertools.product(
            [0, 1e-8, .3, 3, 20], grid["eta"])):
        result = model.step([[0, 1], [0, 1]], duration, eta)
        value, moments = oracles.feedback_closed(duration, eta)
        checks.near(f"feedback_closed_value:{k}", result.value, value, *value_tol)
        if eta == [0.0, 0.0]:
            law = result.value[1:]
            observed = np.r_[law[1]+law[3], law[2]+law[3], law[3],
                             result.jacobian[0, 4:6]]
            checks.near(f"feedback_closed_moments:{k}", observed, moments,
                        *moment_tol)
    for k, (rates, duration, eta) in enumerate(itertools.product(
            [[[.2, .2], [.7, .7]], [[1, 1], [1, 1]]],
            [0, .3, 20], grid["eta"])):
        initial = [.12, .28, .18, .42]
        result = model.step(rates, duration, eta, initial)
        value = oracles.uncoupled_closed(rates, duration, eta, initial)
        checks.near(f"uncoupled_closed:{k}", result.value, value, *value_tol)
    exact = model.physical_statistics([[0, 1], [0, 1]], 20)
    wrong_ready, wrong_count = oracles.incorrect_mean_closure(20)
    report["negative_control"] = {
        "time": 20, "exact_ready": exact["ready"].tolist(),
        "exact_count": exact["count_mean"].tolist(),
        "exact_covariance": float(exact["ready_covariance"]),
        "wrong_product_closure_ready": float(wrong_ready),
        "wrong_product_closure_count": float(wrong_count),
        "per_neuron_count_gap": float(wrong_count-exact["count_mean"][0]),
    }
    checks.condition("negative_control:count", bool(
        wrong_count-exact["count_mean"][0] > 1), report["negative_control"])
    checks.condition("negative_control:ready", bool(
        abs(wrong_ready-exact["ready"][0]) > .09))
    _sequences(checks, report, value_tol, jac_tol)
    _invalid_inputs(checks)
    u = 40*np.exp(2)
    report["uniformization_real_arithmetic_tail_log_bound"] = float(
        -40-1025*np.log(1025/u)+1025)
    report["uniformization_derivative_tail_log_bound"] = float(
        np.log(20*(1+np.exp(2)))-40-1024*np.log(1024/u)+1024)
    risk = model.step([[0, 1], [0, 1]], 20, [1, 1])
    report["feedback_total_count_entropic_risk_at_eta_1"] = float(risk.value[0])
    report.pop("active_case", None)


def _sequences(checks, report, value_tol, jac_tol):
    h = [[.37, .81], [.14, .62]]
    experiments = [
        [([[.1, .9], [.8, .2]], .3), ([[.8, .1], [.3, .9]], 2.7)],
        [([[0, 1], [0, 1]], 4), ([[1, 0], [1, 0]], 5),
         ([[.2, .2], [.7, .7]], 11)],
        [(h, .5), (h, 3.7), (h, 15.8)],
    ]
    eta, initial = [.4, 1.1], [.12, .28, .18, .42]
    report["sequence_values"] = []
    for k, segments in enumerate(experiments):
        result = model.sequence(segments, eta, initial)
        value, jac = oracles.uniformization_sequence(segments, eta, initial)
        checks.near(f"sequence_value:{k}", result.value, value, *value_tol)
        checks.near(f"sequence_jacobian:{k}", result.jacobian, jac, *jac_tol)
        report["sequence_values"].append(result.value.tolist())
    direct = model.step(h, 20, eta, initial)
    checks.near("sequence_semigroup:value", result.value, direct.value, *value_tol)
    collapsed = np.column_stack([
        sum(result.jacobian[:, 5*k:5*k+4] for k in range(3)),
        result.jacobian[:, 15:17], result.jacobian[:, 14],
        result.jacobian[:, 17:],
    ])
    checks.near("sequence_semigroup:jacobian", collapsed, direct.jacobian, *jac_tol)


def _invalid_inputs(checks):
    good = {"rates": [[.2, .8], [.5, .7]], "duration": 1,
            "eta": [0, 1], "initial": [0, 0, 0, 1]}
    patches = [
        {"rates": [[-1e-8, 0], [0, 0]]}, {"rates": [[2, 0], [0, 0]]},
        {"rates": [[np.nan, 0], [0, 0]]}, {"rates": [0, 0]},
        {"eta": [-1e-8, 0]}, {"eta": [0, 3]}, {"eta": [0, np.nan]},
        {"eta": [0]}, {"duration": -1e-8}, {"duration": 21},
        {"duration": np.nan}, {"initial": [0, 0, 1]},
        {"initial": [-.1, 0, 0, 1.1]}, {"initial": [0, 0, 0, .9]},
        {"initial": [np.nan, 0, 0, 1]},
    ]
    for k, patch in enumerate(patches):
        rejected = False
        try:
            model.step(**{**good, **patch})
        except ValueError:
            rejected = True
        checks.condition(f"invalid_inputs:step:{k}", rejected)
    for k, parts in enumerate([
        [], [(good["rates"], 0)]*33, [(good["rates"], 10.1)]*2,
        [(good["rates"], -1)], [(good["rates"],)],
    ]):
        rejected = False
        try:
            model.sequence(parts)
        except ValueError:
            rejected = True
        checks.condition(f"invalid_inputs:sequence:{k}", rejected)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output
    if output is None:
        version = 1
        while (ROOT/f"RESULTS.local.v{version}.json").exists():
            version += 1
        output = ROOT/f"RESULTS.local.v{version}.json"
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite {output}")
    protocol = json.loads((ROOT/"PROTOCOL.json").read_text())
    checks = Checks()
    report = {
        "protocol_id": protocol["protocol_id"], "source_sha256": _hashes(),
        "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "runtime": {"kind": "local_cpu_small_matrix_qualification",
                    "python": platform.python_version(), "numpy": np.__version__,
                    "scipy": scipy.__version__, "mpmath": mpmath.__version__},
    }
    started = time.monotonic()
    try:
        run(checks, report, protocol)
    except Exception:
        report["execution_error"] = traceback.format_exc()
    report.update({"elapsed_seconds": time.monotonic()-started,
                   "check_count": len(checks.records),
                   "passed_count": sum(item["passed"] for item in checks.records),
                   "groups": checks.groups, "failures": checks.failures,
                   "checks": checks.records})
    report["passed"] = not checks.failures and "execution_error" not in report
    with output.open("x") as handle:
        json.dump(report, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"output": str(output), "passed": report["passed"],
                      "checks": report["check_count"],
                      "failed": len(checks.failures),
                      "elapsed_seconds": report["elapsed_seconds"]}), flush=True)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
