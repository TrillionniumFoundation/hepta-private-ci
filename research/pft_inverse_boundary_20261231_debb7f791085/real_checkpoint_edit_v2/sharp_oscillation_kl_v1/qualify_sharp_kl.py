#!/usr/bin/env python3
"""Fixed deterministic scalar qualification; does not load model material."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time
from fractions import Fraction
from sharp_kl import (
    BITS, SCALE, ONE, ZERO, LOG_TWO, add, sub, mul, div, rational,
    exp_nonnegative, log_positive, optimal_kl_interval, inverse_bracket,
    interval_record, fraction_record,
)

POINTS = [Fraction(1, 10), Fraction(1, 2), Fraction(1), Fraction(2),
          Fraction(4), Fraction(8), Fraction(16)]
BUDGETS = [Fraction(1, 1000), Fraction(1, 100), Fraction(1, 10), Fraction(1), Fraction(4)]

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def encloses(iv, value):
    return Fraction(iv[0], SCALE) <= value <= Fraction(iv[1], SCALE)

def require(ok, what):
    if not ok:
        raise ArithmeticError(what)

def reject(call, allowed):
    try:
        call()
    except allowed:
        return True
    raise ArithmeticError("expected rejection did not occur")

def main():
    if len(sys.argv) != 3:
        raise ValueError("usage: qualify_sharp_kl.py PROTOCOL.json OUTPUT.json")
    protocol_path, output_path = map(Path, sys.argv[1:])
    protocol_raw = protocol_path.read_bytes()
    protocol = json.loads(protocol_raw)
    base = Path(__file__).resolve().parent
    observed_sources = {}
    for name, pin in protocol["sources"].items():
        path = base / name
        raw = path.read_bytes()
        observed_sources[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
        require(observed_sources[name] == pin, "source identity mismatch: " + name)
    require(protocol["points"] == [str(x) for x in POINTS], "point list changed")
    require(protocol["budgets"] == [str(x) for x in BUDGETS], "budget list changed")
    require(protocol["inverse_steps"] == 72, "step count changed")
    require(not output_path.exists(), "refusing output overwrite")
    start_cpu, start_wall = time.process_time(), time.monotonic()
    primitive_checks = 0
    values = [Fraction(-7, 3), Fraction(-1, 10), Fraction(0), Fraction(1, 7), Fraction(11, 2)]
    for x in values:
        for y in values:
            a, b = rational(x), rational(y)
            require(encloses(add(a, b), x + y), "addition enclosure")
            require(encloses(sub(a, b), x - y), "subtraction enclosure")
            require(encloses(mul(a, b), x * y), "signed product enclosure")
            primitive_checks += 3
            if y > 0:
                require(encloses(div(a, b), x / y), "division enclosure")
                primitive_checks += 1
    require(exp_nonnegative(ZERO) == ONE, "exp zero identity")
    require(log_positive(ONE) == ZERO, "log one identity")
    require(optimal_kl_interval(Fraction(0))["C"] == ZERO, "C zero identity")
    primitive_checks += 3
    rejections = [
        (lambda: optimal_kl_interval(1.0), (TypeError,)),
        (lambda: optimal_kl_interval(Fraction(-1)), (ValueError,)),
        (lambda: optimal_kl_interval(Fraction(1, 2048)), (ValueError,)),
        (lambda: optimal_kl_interval(Fraction(17)), (ValueError,)),
        (lambda: rational(Fraction(1 << 257)), (ValueError,)),
        (lambda: div(ONE, (-1, 1)), (ValueError,)),
        (lambda: log_positive((0, SCALE)), (ValueError,)),
        (lambda: inverse_bracket(Fraction(0)), (ValueError,)),
        (lambda: inverse_bracket(Fraction(1), 73), (ValueError,)),
    ]
    for call, types in rejections:
        reject(call, types)
    rows = []
    for r in POINTS:
        record = optimal_kl_interval(r)
        c, q = record["C"], record["q_star"]
        quadratic = r * r / 8
        require(0 < c[0] <= c[1], "C positivity")
        require(Fraction(c[1], SCALE) < quadratic, "strict quadratic improvement")
        require(0 < q[0] <= q[1] < SCALE, "internal optimizer")
        require(c[1] - c[0] < (1 << (BITS - 180)), "C enclosure width")
        rr = rational(r)
        a = sub(exp_nonnegative(rr), ONE)
        endpoint_value = sub(log_positive(add(ONE, mul(q, a))), mul(q, rr))
        require(max(c[0], endpoint_value[0]) <= min(c[1], endpoint_value[1]),
                "two equivalent formulas have disjoint enclosures")
        gain = sub(ONE, div(c, rational(quadratic)))
        rows.append({
            "r": fraction_record(r), "C": interval_record(c),
            "q_star": interval_record(q), "quadratic_bound": fraction_record(quadratic),
            "relative_bound_reduction": interval_record(gain),
            "endpoint_formula": interval_record(endpoint_value),
        })
    inverse_rows = []
    for kappa in BUDGETS:
        b = inverse_bracket(kappa, 72)
        lo, hi = b["lower"], b["upper"]
        require(hi - lo == Fraction(16, 1 << 72), "bisection width")
        require(lo * lo > 8 * kappa, "strict sufficient-radius improvement")
        gain_sq = (lo * lo / (8 * kappa), hi * hi / (8 * kappa))
        inverse_rows.append({
            "kappa": fraction_record(kappa), "steps": b["steps"],
            "radius_lower": fraction_record(lo), "radius_upper": fraction_record(hi),
            "radius_decimal": interval_record((rational(lo)[0], rational(hi)[1])),
            "C_lower_endpoint": interval_record(b["C_lower_endpoint"]),
            "C_upper_endpoint": interval_record(b["C_upper_endpoint"]),
            "radius_gain_squared_lower": fraction_record(gain_sq[0]),
            "radius_gain_squared_upper": fraction_record(gain_sq[1]),
            "old_radius_squared": fraction_record(8 * kappa),
        })
    elapsed_cpu = time.process_time() - start_cpu
    elapsed_wall = time.monotonic() - start_wall
    require({name: {"bytes": (base / name).stat().st_size, "sha256": sha256(base / name)}
             for name in protocol["sources"]} == observed_sources, "source changed during run")
    result = {
        "schema": "hepta.pft.sharp-oscillation-kl-scalar.v1",
        "status": "COMPLETE_SCALAR_ONLY",
        "protocol_sha256": hashlib.sha256(protocol_raw).hexdigest(),
        "sources": observed_sources,
        "scale_bits": BITS,
        "primitive_exact_checks": primitive_checks,
        "expected_rejections": len(rejections),
        "fixed_point_count": len(rows),
        "inverse_budget_count": len(inverse_rows),
        "inverse_iterations_total": 72 * len(inverse_rows),
        "points": rows, "inverse_budgets": inverse_rows,
        "log_two": interval_record(LOG_TWO),
        "entry_cpu_seconds": elapsed_cpu, "entry_wall_seconds": elapsed_wall,
        "max_rss_bytes_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "new_model_loads": 0, "new_model_forwards": 0, "new_weight_edits": 0,
        "new_random_draws": 0, "new_distributed_workers": 0, "native_hia_executions": 0,
        "actual_layernorm_parameters_evaluated": False,
        "native_rounding_global_bound_available": False,
        "guard": "Theory and deterministic scalar arithmetic, not checkpoint risk admission",
    }
    encoded = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    if len(encoded) > 1 << 20:
        raise ValueError("result byte limit exceeded")
    fd = os.open(output_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(encoded)
        f.flush()
        os.fsync(f.fileno())
    print(json.dumps({
        "status": result["status"], "bytes": len(encoded),
        "sha256": hashlib.sha256(encoded).hexdigest(),
        "entry_cpu_seconds": elapsed_cpu, "entry_wall_seconds": elapsed_wall,
        "primitive_exact_checks": primitive_checks, "expected_rejections": len(rejections),
        "fixed_point_count": len(rows), "inverse_budget_count": len(inverse_rows),
    }, sort_keys=True), flush=True)

if __name__ == "__main__":
    main()

