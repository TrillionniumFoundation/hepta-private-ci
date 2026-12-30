"""Frozen exact PDMP comparisons and finite-bank gain qualification."""

from fractions import Fraction as F
import hashlib
import importlib.util
import itertools
import json
import math
from pathlib import Path
import sys
import time
import traceback

import mpmath as mp
import numpy as np

import admission
import oracles

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def clean(value):
    if isinstance(value, F):
        return float(value)
    if isinstance(value, dict):
        return {k:clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return repr(value)
    return value


class Checks:
    def __init__(self):
        self.rows, self.failures = [], []

    def add(self, name, passed, detail=None):
        row = dict(name=name, passed=bool(passed))
        self.rows.append(row)
        if not passed:
            self.failures.append(dict(**row, detail=clean(detail)))


def compile_case(network, bank, gamma, mode):
    return admission.compile_margin(network["rho"], network["lower"],
        network["L"], bank["rates"], bank["weights"], network["alpha"], gamma, mode)


def run(protocol, checks, report):
    cases = []
    for bi, ni, ratio, mode in itertools.product(
            range(3), range(6), protocol["gamma_ratios"], ("lowpass", "raw")):
        bank, net = protocol["small_banks"][bi], protocol["networks"][ni]
        gamma = min(map(F, bank["rates"]))*F(ratio)
        result = compile_case(net, bank, gamma, mode)
        record = dict(bank=bi, network=net["name"], gamma=gamma, mode=mode,
                      admitted=result["admitted"], gain=result["gain"], slack=result["slack"])
        label = f"small:{bi}:{ni}:{ratio}:{mode}"
        checks.add(label+":finite", math.isfinite(float(result["gain"])))
        if result["admitted"]:
            residual = oracles.weighted_columns(result)
            checks.add(label+":exact_columns", max(residual) < 0, residual)
            checks.add(label+":positive_metric", min(x for row in result["beta"] for x in row) > 0)
            abscissa = max(np.linalg.eigvals(oracles.dense_matrix(result)).real)
            checks.add(label+":spectrum", np.isfinite(abscissa) and abscissa <= -float(gamma)+2e-12,
                       dict(abscissa=float(abscissa), gamma=gamma))
            record["spectral_abscissa"] = float(abscissa)
        cases.append(record)
    report["small_cases"] = cases
    for mode in ("lowpass", "raw"):
        result = compile_case(protocol["networks"][1], protocol["small_banks"][0], F(1,10), mode)
        abscissa = max(np.linalg.eigvals(oracles.dense_matrix(result)).real)
        exact = -(1.5-math.sqrt(.5*.5+4*.1))/2
        checks.add("one_mode:"+mode, abs(abscissa-exact) <= 2e-12,
                   dict(observed=float(abscissa), expected=exact))
    _pointwise(protocol, checks, report)
    _negative_controls(protocol, checks, report)
    _theta(protocol, checks, report)


def _pointwise(protocol, checks, report):
    settings = protocol["pointwise_pdmp"]
    bank = protocol["small_banks"][settings["bank_index"]]
    rho, lower = tuple(map(F, settings["rho"])), tuple(map(F, settings["lower"]))
    for mode in ("lowpass", "raw"):
        result = compile_case(settings, bank, F(settings["gamma"]), mode)
        checks.add("pointwise_admission:"+mode, result["admitted"])
        states = oracles.states(settings["memory_patterns"], result["rates"], mode)
        for index, pair in enumerate(itertools.product(states, repeat=2)):
            for edited in (False, True):
                epsilon = tuple(map(F, settings["edited_hazard_offset"])) if edited else (F(0), F(0))
                observed = oracles.actual_drift(*pair, result, rho, lower, epsilon)
                label = f"pointwise:{mode}:{index}:edited={edited}"
                checks.add(label+":comparison", observed["component"], observed)
                checks.add(label+":metric", observed["contraction"], observed)
    report["pointwise_states_per_variant"] = len(states)
    report["pointwise_pairs_per_variant"] = len(states)**2


def _negative_controls(protocol, checks, report):
    bank, net = protocol["small_banks"][1], protocol["networks"][3]
    gamma = min(map(F, bank["rates"]))/10
    actual = compile_case(net, bank, gamma, "lowpass")
    transposed = dict(net, L=list(map(list, zip(*net["L"]))))
    wrong = compile_case(transposed, bank, gamma, "lowpass")
    inconsistent = dict(wrong, influence=actual["influence"])
    residual = oracles.weighted_columns(inconsistent)
    checks.add("negative:wrong_rows", wrong["admitted"] and not actual["admitted"] and max(residual) > 0,
               residual)
    slow = admission.compile_margin(["1/2"],[0],[["2/5"]],["1/100"],[1],[1],"1/200")
    false_slack = F(1,2)-F(1,200)-F(2,5)
    checks.add("negative:omit_memory_gain", false_slack > 0 and not slow["admitted"])
    strong = compile_case(protocol["networks"][5], bank, F(0), "lowpass")
    checks.add("negative:strong_gate_inconclusive", not strong["admitted"])
    report["negative_controls"] = dict(wrong_row_positive_column=max(residual),
        omitted_gain_false_slack=false_slack, true_gain=slow["gain"],
        true_slack=slow["slack"], strong_scope="No actual instability inference")


def _mp_fraction(value):
    return mp.mpf(value.numerator)/mp.mpf(value.denominator)


def _theta(protocol, checks, report):
    config = protocol["theta_bank"]
    path = ROOT/config["source"]
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != config["sha256"]:
        raise ValueError("Frozen positive-memory source mismatch")
    spec = importlib.util.spec_from_file_location("memory_feedback_bank_source", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    source = module.from_tolerance(1e-6)
    lam, w, total = admission.unit_bank(source.rates.tolist(), source.weights.tolist())
    checks.add("theta:mode_count", len(lam) == config["expected_modes"])
    rows = []
    with mp.workdps(80):
        for ratio, mode in itertools.product(config["gain_ratios"], ("lowpass", "raw")):
            gamma = min(lam)*F(ratio)
            exact = admission.gain(lam, w, gamma, mode)
            ref = sum(_mp_fraction(wk)*(_mp_fraction(lk) if mode == "lowpass" else 1)
                      /(_mp_fraction(lk)-_mp_fraction(gamma)) for wk, lk in zip(w, lam))
            error = abs(mp.mpf(float(exact))/ref-1)
            checks.add(f"theta:mp80:{ratio}:{mode}", error <= mp.mpf('2e-14'), float(error))
            rows.append(dict(gamma_ratio=ratio, gamma=gamma, mode=mode, gain=exact,
                             hx_column_abs_limit=(F(1,2)-gamma)/(exact*F(2189,1600)),
                             relative_float_conversion_error=float(error)))
    admissions = []
    bank = dict(rates=lam, weights=w)
    for net in protocol["networks"]:
        if net["name"] not in config["admission_networks"]:
            continue
        for mode in ("lowpass", "raw"):
            result = compile_case(net, bank, min(lam)*F(config["admission_gamma_ratio"]), mode)
            entry = dict(name=net["name"], mode=mode, admitted=result["admitted"], slack=result["slack"])
            if result["admitted"]:
                residual = oracles.weighted_columns(result)
                checks.add(f"theta:exact_columns:{net['name']}:{mode}", max(residual) < 0, residual)
                entry["beta_min"] = min(x for row in result["beta"] for x in row)
                entry["beta_max"] = max(x for row in result["beta"] for x in row)
            admissions.append(entry)
    report["theta_bank"] = dict(source_sha256=digest, modes=len(lam),
        rates_hex=[float(x).hex() for x in source.rates], weights_hex=[float(x).hex() for x in source.weights],
        exact_weight_sum_as_float=float(total), normalization_l1=abs(total-1),
        minimum_rate=min(lam), maximum_rate=max(lam), gamma_half_min=min(lam)/2,
        reciprocal_gamma_half_min=2/min(lam), gains=rows, admissions=admissions)


def main():
    version = 1
    while (HERE/f"RESULTS.local.v{version}.json").exists():
        version += 1
    output = HERE/f"RESULTS.local.v{version}.json"
    protocol = json.loads((HERE/"PROTOCOL.json").read_text())
    names = ("PROTOCOL.json", "admission.py", "oracles.py", "qualify.py")
    report = dict(source_sha256={name:hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                                for name in names}, numpy=np.__version__, mpmath=mp.__version__)
    checks = Checks()
    started = time.perf_counter()
    try:
        run(protocol, checks, report)
    except Exception:
        report["execution_error"] = traceback.format_exc()
    report.update(checked=len(checks.rows), failed=len(checks.failures),
                  all_checks_passed=not checks.failures and "execution_error" not in report,
                  failures=checks.failures, checks=checks.rows,
                  elapsed_seconds=time.perf_counter()-started)
    with output.open("x") as handle:
        json.dump(clean(report), handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({k:report[k] for k in ("checked","failed","all_checks_passed","elapsed_seconds")}))
    return 0 if report["all_checks_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
