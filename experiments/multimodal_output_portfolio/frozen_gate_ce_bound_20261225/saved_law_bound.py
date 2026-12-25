"""Exact outward moment bounds on the declared normalized saved-atom law.
Reads fixed prior evidence only; no model, graph, solver or training import.
"""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import traceback

INPUT_SHA = "f041954a7c1c7e3e91805b76095808194ff618bddc8db6d48d72a42957227e1f"
INPUT_BYTES = 104476
SERIES_ORDER = 64
DYADIC_BITS = 96
ETA = Fraction(4)
PRICE = Fraction.from_float(0.0005)
SCALE = 1 << DYADIC_BITS
counts = {"exponential_requests": 0, "unique_exponentials": 0,
          "series_advances": 0, "atoms": 0}
cache = {}

def rational(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator)}

def pair(lo, hi):
    assert lo <= hi
    return {"lower": rational(lo), "upper": rational(hi),
            "display_lower": float(lo), "display_upper": float(hi)}

def number(x):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise ValueError("finite numeric atom field")
    q = Fraction(x)
    if max(abs(q.numerator).bit_length(), q.denominator.bit_length()) > 64:
        raise ValueError("fixed atom rational bit domain")
    return q

def exp_bounds(z):
    counts["exponential_requests"] += 1
    if z in cache:
        return cache[z]
    if abs(z) > 8:
        raise ValueError("fixed exponential input bound")
    counts["unique_exponentials"] += 1
    if not z:
        cache[z] = (Fraction(1), Fraction(1))
        return cache[z]
    y = abs(z)
    term = total = Fraction(1)
    for n in range(1, SERIES_ORDER + 1):
        term = term * y / n
        total += term
        counts["series_advances"] += 1
    following = term * y / (SERIES_ORDER + 1)
    ratio = y / (SERIES_ORDER + 2)
    assert ratio < 1
    tail_upper = following / (1 - ratio)
    lower, upper = total, total + tail_upper
    if z < 0:
        lower, upper = 1 / upper, 1 / lower
    lower_scaled = lower * SCALE
    upper_scaled = upper * SCALE
    lo = Fraction(lower_scaled.numerator // lower_scaled.denominator, SCALE)
    hi = Fraction(-(-upper_scaled.numerator // upper_scaled.denominator), SCALE)
    cache[z] = lo, hi
    return lo, hi

def write(path, obj):
    raw = (json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def analyze(document):
    if document.get("passed") is not True:
        raise ValueError("original independent readback did not pass")
    atoms = document["joint_law"]["atoms"]
    expected = {(i, b, y, t) for i in range(2) for b in range(3)
                for y in range(3) for t in range(10)}
    if type(atoms) is not list or len(atoms) != 180:
        raise ValueError("fixed180 saved atoms")
    seen = set()
    groups = {(i, a): [] for i in range(2) for a in ("stop20", "query37")}
    for row in atoms:
        if type(row) is not list or len(row) != 7:
            raise ValueError("atom shape")
        i, b, y, token, weight, work, reward = row
        if any(type(v) is not int for v in (i, b, y, token, work)):
            raise ValueError("atom index type")
        key = i, b, y, token
        if key not in expected or key in seen:
            raise ValueError("atom index/support")
        if work != (20 if b == 0 else 37):
            raise ValueError("complete original work charge")
        mass, value = number(weight), number(reward)
        if mass <= 0 or abs(ETA * value) > 8:
            raise ValueError("positive fixed mass and bounded exponent")
        seen.add(key)
        groups[(i, "stop20" if b == 0 else "query37")].append((mass, value))
        counts["atoms"] += 1
    assert seen == expected
    moments = {}
    rows = []
    for i in range(2):
        item = {"context": i}
        for action in ("stop20", "query37"):
            support = groups[(i, action)]
            mass = sum((w for w, _ in support), Fraction())
            lo = hi = Fraction()
            for w, reward in support:
                a, b = exp_bounds(-ETA * reward)
                lo += w * a
                hi += w * b
            lo, hi = lo / mass, hi / mass
            moments[(i, action)] = lo, hi
            item[action] = {"atoms": len(support),
                "saved_action_mass_before_normalization": rational(mass),
                "normalized_conditional_moment": pair(lo, hi)}
        sl, su = moments[(i, "stop20")]
        ql, qu = moments[(i, "query37")]
        item["query_minus_stop_moment"] = pair(ql - su, qu - sl)
        item["query_strictly_dominated_for_external_ce"] = ql > su
        rows.append(item)
    best_lo = sum((min(moments[(i, "stop20")][0],
                       moments[(i, "query37")][0]) for i in range(2)), Fraction()) / 2
    best_hi = sum((min(moments[(i, "stop20")][1],
                       moments[(i, "query37")][1]) for i in range(2)), Fraction()) / 2
    stop_lo = sum((moments[(i, "stop20")][0] for i in range(2)), Fraction()) / 2
    stop_hi = sum((moments[(i, "stop20")][1] for i in range(2)), Fraction()) / 2
    factor_lo, factor_hi = exp_bounds(-ETA * PRICE)
    base_lo, base_hi = factor_lo * stop_lo, factor_hi * stop_hi
    gap_lo, gap_hi = best_lo - base_hi, best_hi - base_lo
    return {
        "profile": "normalize saved binary64 atomic masses separately within each context/action; keep all saved net reward words exact; static bypass adds exact binary64 PRICE",
        "scope": "all free per-context q in[0,1] on this explicitly declared frozen law; not unknown population law or altered generator weights",
        "contexts": rows, "best_free_gate_moment": pair(best_lo, best_hi),
        "static_bypass_moment": pair(base_lo, base_hi),
        "gate_best_minus_bypass_moment": pair(gap_lo, gap_hi),
        "outcome": ("all_gate_choices_excluded_on_declared_law" if gap_lo > 0
                    else "not_excluded_by_fixed_bound"),
        "all_contexts_query_dominated": all(
            x["query_strictly_dominated_for_external_ce"] for x in rows),
        "display_only_best_ce_upper": -math.log(float(best_lo)) / 4,
        "display_only_bypass_ce_interval": [
            -math.log(float(base_hi)) / 4, -math.log(float(base_lo)) / 4],
        "original_reported_static_ce": document["endpoints"]["static19"],
        "counts": dict(counts), "new_model_forward_reverse_training_calls": 0,
        "new_data": 0, "actual_original_gate_replay": 0}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    args.output.mkdir(mode=0o700, parents=False, exist_ok=False)
    started = time.monotonic()
    report = {"schema": "hepta-frozen-optional-ce-bound-v1", "status": "started"}
    try:
        raw = args.input.read_bytes()
        if len(raw) != INPUT_BYTES or hashlib.sha256(raw).hexdigest() != INPUT_SHA:
            raise ValueError("immutable independent saved-atom readback identity")
        write(args.output / "ADMISSION.json", {
            "input_sha256": INPUT_SHA, "input_bytes": len(raw),
            "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "python": sys.version, "executable": sys.executable,
            "CPU_limit_observed": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "AS_limit_observed": list(resource.getrlimit(resource.RLIMIT_AS)),
            "series_order": SERIES_ORDER, "dyadic_bits": DYADIC_BITS,
            "eta": rational(ETA), "price": rational(PRICE),
            "no_new_model_data_or_training": True})
        document = json.loads(raw, parse_constant=lambda x: (_ for _ in ()).throw(
            ValueError("nonfinite JSON")))
        report.update(analyze(document), status="completed")
    except BaseException as error:
        report.update(status="failed", error_type=type(error).__name__,
                      error=str(error), traceback=traceback.format_exc())
    finally:
        report["counts"] = dict(counts)
        report["elapsed_seconds"] = time.monotonic() - started
        write(args.output / "RESULT.json", report)
    print(json.dumps({k: report[k] for k in ("status", "counts", "elapsed_seconds")}))
    return 0 if report["status"] == "completed" else 1

if __name__ == "__main__":
    raise SystemExit(main())
