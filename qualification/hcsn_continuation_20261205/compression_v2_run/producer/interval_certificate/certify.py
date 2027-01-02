"""Independent directed-Decimal uniform certificate for two fixed positive kernels."""
import decimal
from decimal import (Context, Decimal, ROUND_CEILING, ROUND_FLOOR,
                     ROUND_HALF_EVEN, DivisionByZero, FloatOperation,
                     InvalidOperation, Overflow, Underflow)
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
import warnings

import numpy as np

HERE = Path(__file__).resolve().parent
PRECISION = 50
ZERO, ONE = Decimal(0), Decimal(1)
VALUE_TAIL = Decimal("0.00000625")
DERIVATIVE_TAIL = Decimal("0.0000109375")
THRESHOLD = Decimal("0.00002")
REFERENCE_SHA = "36192439c6d11a3162274350f906371d472e80d579c66b59bca46a01422b7fb0"
REFERENCE_KEYS = ("fine_log_weights", "fine_slopes", "fine_features")
CANDIDATE_KEYS = ("compressed_log_weights", "compressed_slopes", "compressed_features")


def context(rounding):
    ctx = Context(prec=PRECISION, rounding=rounding, Emin=-999999, Emax=999999)
    for signal in (DivisionByZero, FloatOperation, InvalidOperation, Overflow, Underflow):
        ctx.traps[signal] = True
    return ctx


LOW, HIGH, NEAR = [context(r) for r in (ROUND_FLOOR, ROUND_CEILING, ROUND_HALF_EVEN)]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value, replace=False):
    text = json.dumps(value, indent=2, allow_nan=False) + "\n"
    if replace:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(text)
        os.replace(tmp, path)
    else:
        with path.open("x") as stream:
            stream.write(text)


def node(index):
    number = index - 4000
    digits = tuple(int(c) for c in str(abs(number)))
    return Decimal((int(number < 0), digits, -2))


def make_rows(logs, slopes, features):
    rows = []
    for ell, q, feature in zip(logs, slopes, features):
        terms = []
        for c, f in enumerate(feature):
            if f != ZERO:
                terms.append((c, f, LOW.multiply(f, q), HIGH.multiply(f, q)))
        rows.append((ell, q, terms))
    return rows


def load_kernel(path, expected_sha, keys):
    if digest(path) != expected_sha:
        raise ArithmeticError("Input SHA256 mismatch: " + path.name)
    with np.load(path, allow_pickle=False) as data:
        ell, q, features = [data[key].copy() for key in keys]
    count = ell.size
    if count < 1 or ell.shape != (count,) or q.shape != (count,) or features.shape != (count, 3):
        raise ValueError("Kernel shape must be (N,), (N,), (N,3), N>=1")
    if any(a.dtype.kind != "f" or a.dtype.itemsize != 8 for a in (ell, q, features)):
        raise ValueError("Kernel inputs must be binary64")
    if not all(np.isfinite(a).all() for a in (ell, q, features)):
        raise ValueError("Every stored log weight, slope and feature must be finite")
    logs = [Decimal.from_float(float(a)) for a in ell]
    slopes = [Decimal.from_float(float(a)) for a in q]
    feature = [[Decimal.from_float(float(a)) for a in row] for row in features]
    if any(not ZERO <= a <= ONE for a in slopes):
        raise ValueError("Slope outside exact [0,1]")
    if any(not ZERO <= a <= ONE for row in feature for a in row):
        raise ValueError("Feature outside exact [0,1]")
    refractory = [j for j in range(count)
                  if slopes[j] == ZERO and feature[j] == [ONE, ZERO, ZERO]]
    if len(refractory) != 1:
        raise ValueError("Require one declared refractory atom")
    exact = {"log_weights": [str(a) for a in logs],
             "slopes": [str(a) for a in slopes],
             "features": [[str(a) for a in row] for row in feature],
             "refractory_index": refractory[0]}
    metadata = {"path": path.name, "sha256": expected_sha, "keys": list(keys),
                "atom_count": count, "refractory_log_weight": str(logs[refractory[0]])}
    return make_rows(logs, slopes, feature), metadata, exact


def exponential_interval(ell, q, u):
    product_low, product_high = LOW.multiply(u, q), HIGH.multiply(u, q)
    logit_low = LOW.subtract(ell, product_high)
    logit_high = HIGH.subtract(ell, product_low)
    lower = LOW.next_minus(NEAR.exp(logit_low))
    upper = HIGH.next_plus(NEAR.exp(logit_high))
    return max(ZERO, lower), upper


def enclose(rows, u):
    zlow = zhigh = qlow = qhigh = ZERO
    nlow, nhigh = [ZERO]*3, [ZERO]*3
    fqlow, fqhigh = [ZERO]*3, [ZERO]*3
    for ell, q, terms in rows:
        elo, ehi = exponential_interval(ell, q, u)
        zlow, zhigh = LOW.add(zlow, elo), HIGH.add(zhigh, ehi)
        qlow = LOW.add(qlow, LOW.multiply(elo, q))
        qhigh = HIGH.add(qhigh, HIGH.multiply(ehi, q))
        for c, f, fqlo, fqhi in terms:
            nlow[c] = LOW.add(nlow[c], LOW.multiply(elo, f))
            nhigh[c] = HIGH.add(nhigh[c], HIGH.multiply(ehi, f))
            fqlow[c] = LOW.add(fqlow[c], LOW.multiply(elo, fqlo))
            fqhigh[c] = HIGH.add(fqhigh[c], HIGH.multiply(ehi, fqhi))
    if zlow <= ZERO or not zlow.is_finite() or not zhigh.is_finite():
        raise ArithmeticError("No finite strictly positive denominator enclosure")
    mean_q = (LOW.divide(qlow, zhigh), HIGH.divide(qhigh, zlow))
    value, derivative = [], []
    for c in range(3):
        f = (LOW.divide(nlow[c], zhigh), HIGH.divide(nhigh[c], zlow))
        fq = (LOW.divide(fqlow[c], zhigh), HIGH.divide(fqhigh[c], zlow))
        du = (LOW.subtract(LOW.multiply(f[0], mean_q[0]), fq[1]),
              HIGH.subtract(HIGH.multiply(f[1], mean_q[1]), fq[0]))
        if not all(a.is_finite() for a in (*f, *du)) or f[0] > f[1] or du[0] > du[1]:
            raise ArithmeticError("Invalid interval endpoint")
        value.append(f)
        derivative.append(du)
    return value, derivative


def subtract_intervals(left, right):
    return [(LOW.subtract(a[0], b[1]), HIGH.subtract(a[1], b[0]))
            for a, b in zip(left, right)]


def serialize(intervals):
    return [[str(a), str(b)] for a, b in intervals]


def maximum_abs(interval):
    return max(interval[0].copy_abs(), interval[1].copy_abs())


def arithmetic_controls():
    one = make_rows([ZERO], [Decimal(".25")],
                    [[Decimal(".125"), Decimal(".5"), ONE]])
    controls = []
    for u in (Decimal(-40), ZERO, Decimal(27)):
        value, derivative = enclose(one, u)
        targets = [Decimal(".125"), Decimal(".5"), ONE]
        passed = all(a <= t <= b for (a, b), t in zip(value, targets))
        passed = passed and all(a <= ZERO <= b for a, b in derivative)
        controls.append({"name": "one_atom", "u": str(u), "passed": passed})
    two = make_rows([ZERO, ZERO], [ZERO, ONE],
                    [[ZERO, ONE, Decimal(".25")], [ONE, ZERO, Decimal(".75")]])
    value, derivative = enclose(two, ZERO)
    targets = [Decimal("-.25"), Decimal(".25"), Decimal("-.125")]
    passed = all(a <= Decimal(".5") <= b for a, b in value)
    passed = passed and all(a <= t <= b for (a, b), t in zip(derivative, targets))
    controls.append({"name": "two_atom_covariance", "u": "0", "passed": passed})
    if not all(item["passed"] for item in controls):
        raise ArithmeticError("Analytic interval arithmetic control failed")
    return controls


def source_identity():
    seal = json.loads((HERE/"SOURCE_SEAL.json").read_text())
    expected_names = {"PROTOCOL.md", "certify.py", "SOURCES.md", "INPUT_CONTRACT.example.json"}
    if set(seal["sha256"]) != expected_names:
        raise ValueError("Unexpected sealed source set")
    for name, expected in seal["sha256"].items():
        if digest(HERE/name) != expected:
            raise ArithmeticError("Sealed source changed: " + name)
    return seal


def main():
    started, cpu_started = time.perf_counter(), time.process_time()
    result = {"complete": False, "certified": False, "nodes_committed": 0,
              "bounds_committed_bytes": 0, "exceptions": [], "warnings": [],
              "precision": PRECISION, "interval": ["-40", "27"],
              "exact_node_count": 6701, "exact_gap": "0.01",
              "value_tail": str(VALUE_TAIL), "derivative_tail": str(DERIVATIVE_TAIL),
              "threshold": str(THRESHOLD),
              "python": platform.python_version(), "numpy": np.__version__,
              "decimal_version": decimal.__version__,
              "libmpdec_version": decimal.__libmpdec_version__,
              "device": "cpu", "training_steps": 0}
    index = None
    captured = []
    try:
        if any((HERE/name).exists() for name in (
                "results.json", "progress.json", "node_bounds.jsonl.gz", "exact_parameters.json")):
            raise FileExistsError("Scientific output already exists; no overwrite or retry")
        result["source_seal"] = source_identity()
        result["source_seal_sha256"] = digest(HERE/"SOURCE_SEAL.json")
        contract = json.loads((HERE/"INPUT_CONTRACT.json").read_text())
        result["input_contract"] = contract
        result["input_contract_sha256"] = digest(HERE/"INPUT_CONTRACT.json")
        if contract["reference"]["file"] != "reference.npz" or contract["candidate"]["file"] != "candidate.npz":
            raise ValueError("Input filenames differ from the sealed contract")
        if contract["reference"]["sha256"] != REFERENCE_SHA:
            raise ValueError("Wrong original fine reference identity")
        candidate_sha = contract["candidate"]["sha256"]
        if len(candidate_sha) != 64 or any(c not in "0123456789abcdef" for c in candidate_sha):
            raise ValueError("Candidate SHA must be fixed before execution")
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            reference, ref_meta, ref_exact = load_kernel(HERE/"reference.npz", REFERENCE_SHA, REFERENCE_KEYS)
            candidate, cand_meta, cand_exact = load_kernel(HERE/"candidate.npz", candidate_sha, CANDIDATE_KEYS)
            result["reference"], result["candidate"] = ref_meta, cand_meta
            if Decimal(ref_meta["refractory_log_weight"]) != Decimal(cand_meta["refractory_log_weight"]):
                raise ValueError("Refractory atom log weight changed")
            result["refractory_atom_preserved"] = True
            exact = {"reference": ref_exact, "candidate": cand_exact,
                     "model": "exact binary64 dyadic l,q,f; real exp(l-u*q)"}
            write_json(HERE/"exact_parameters.json", exact)
            result["exact_parameters_sha256"] = digest(HERE/"exact_parameters.json")
            result["arithmetic_controls"] = arithmetic_controls()
            max_value, max_du = [ZERO]*3, [ZERO]*3
            value_at, du_at = [0]*3, [0]*3
            max_width = ZERO
            pending = []
            write_json(HERE/"progress.json", result)
            with (HERE/"node_bounds.jsonl.gz").open("xb") as stream:
                for index in range(6701):
                    u = node(index)
                    rv, rd = enclose(reference, u)
                    cv, cd = enclose(candidate, u)
                    diff_v, diff_d = subtract_intervals(rv, cv), subtract_intervals(rd, cd)
                    for c in range(3):
                        vb, db = maximum_abs(diff_v[c]), maximum_abs(diff_d[c])
                        if vb > max_value[c]:
                            max_value[c], value_at[c] = vb, index
                        if db > max_du[c]:
                            max_du[c], du_at[c] = db, index
                        max_width = max(max_width, HIGH.subtract(diff_v[c][1], diff_v[c][0]),
                                        HIGH.subtract(diff_d[c][1], diff_d[c][0]))
                    record = {"index": index, "u": str(u),
                              "reference_value": serialize(rv), "reference_du": serialize(rd),
                              "candidate_value": serialize(cv), "candidate_du": serialize(cd),
                              "difference_value": serialize(diff_v), "difference_du": serialize(diff_d)}
                    pending.append(json.dumps(record, separators=(",", ":"))+"\n")
                    if len(pending) == 100 or index == 6700:
                        stream.write(gzip.compress("".join(pending).encode(), compresslevel=6, mtime=0))
                        stream.flush()
                        os.fsync(stream.fileno())
                        pending = []
                        result["nodes_committed"] = index+1
                        result["bounds_committed_bytes"] = stream.tell()
                        result["wall_seconds"] = time.perf_counter()-started
                        write_json(HERE/"progress.json", result, replace=True)
                        print(json.dumps({"nodes_committed": index+1,
                                          "wall_seconds": result["wall_seconds"]}), flush=True)
            value_bounds = [HIGH.add(a, VALUE_TAIL) for a in max_value]
            derivative_bounds = [HIGH.add(a, DERIVATIVE_TAIL) for a in max_du]
            result.update({
                "complete": result["nodes_committed"] == 6701,
                "nodal_value_error_upper": [str(a) for a in max_value],
                "nodal_derivative_error_upper": [str(a) for a in max_du],
                "nodal_value_maximizer_index": value_at,
                "nodal_derivative_maximizer_index": du_at,
                "largest_difference_interval_width_upper": str(max_width),
                "uniform_value_error_upper": [str(a) for a in value_bounds],
                "uniform_derivative_error_upper": [str(a) for a in derivative_bounds],
                "value_gates": [a <= THRESHOLD for a in value_bounds],
                "derivative_gates": [a <= THRESHOLD for a in derivative_bounds],
                "node_bounds_sha256": digest(HERE/"node_bounds.jsonl.gz"),
                "node_bounds_bytes": (HERE/"node_bounds.jsonl.gz").stat().st_size,
            })
            result["certified"] = bool(result["complete"] and
                                       all(result["value_gates"]) and all(result["derivative_gates"]))
    except Exception as exc:
        result["exceptions"].append({"index": index, "type": type(exc).__name__, "message": str(exc)})
    result["warnings"] = [{"category": w.category.__name__, "message": str(w.message)} for w in captured]
    result["decimal_flags"] = {
        label: [signal.__name__ for signal, active in ctx.flags.items() if active]
        for label, ctx in [("floor", LOW), ("ceiling", HIGH), ("nearest", NEAR)]}
    result["wall_seconds"] = time.perf_counter()-started
    result["cpu_seconds"] = time.process_time()-cpu_started
    result["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    result["not_a_continuous_physics_certificate"] = True
    if not (HERE/"results.json").exists():
        write_json(HERE/"results.json", result)
    if result["nodes_committed"]:
        write_json(HERE/"progress.json", result, replace=True)
    print(json.dumps({k: result[k] for k in (
        "complete", "certified", "nodes_committed", "wall_seconds", "cpu_seconds", "exceptions")}), flush=True)
    if not result["complete"]:
        sys.exit(1)


if __name__ == "__main__":
    main()

