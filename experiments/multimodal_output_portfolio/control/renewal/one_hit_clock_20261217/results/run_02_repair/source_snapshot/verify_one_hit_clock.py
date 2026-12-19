"""Prospective bounded engineering checks; no RNG, model or scientific trial."""

import argparse
from decimal import Decimal as D, localcontext
from fractions import Fraction as F
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import platform
import sys
import time
import types


KERNEL_SHA = "67af785fcb5db7ac0dda5df231dbbe494183f52bef7f74d1924d7e427a0e7979"
BRIDGE_SHA = "09195505f4d9d40155e1a52a5fff8b3ab5002c0b17ba14411269dbd9df4228ac"
PROFILES = (
    ("zero_drift", 0.5, 0.0, 1.0, 0.5),
    ("positive_drift", 0.75, 0.5, 0.75, 1.0),
    ("negative_drift", 0.5, -0.5, 0.75, 1.0),
    ("small_gap", 0.0625, 0.0, 2.0, 0.0625),
    ("rare_hit", 2.0, -1.0, 0.5, 0.0625),
    ("near_certain", 0.0625, 1.0, 0.5, 2.0),
)
UNIFORMS = (0.125, 0.5, 0.875)
REPORT = {"status": "not_started", "groups": [], "partial": {}}
OUTPUT = None


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def save():
    if OUTPUT is not None:
        temporary = OUTPUT.with_suffix(OUTPUT.suffix + ".tmp")
        temporary.write_text(
            json.dumps(REPORT, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        )
        temporary.replace(OUTPUT)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_sources(kernel_path, bridge_path):
    raw = {
        "kernel": (kernel_path.read_bytes(), KERNEL_SHA),
        "bridge": (bridge_path.read_bytes(), BRIDGE_SHA),
    }
    for name, (body, expected) in raw.items():
        check(hashlib.sha256(body).hexdigest() == expected, name + " source mismatch")
    prefix = "_one_hit_gate"
    for package in (prefix, prefix + ".one_hit_clock", prefix + ".initial_gap_20261217"):
        module = types.ModuleType(package)
        module.__path__ = []
        sys.modules[package] = module
    loaded = {}
    names = {
        "bridge": prefix + ".initial_gap_20261217.initial_gap_kernel",
        "kernel": prefix + ".one_hit_clock.one_hit_clock",
    }
    for name, path in (("bridge", bridge_path), ("kernel", kernel_path)):
        module = types.ModuleType(names[name])
        module.__package__ = names[name].rsplit(".", 1)[0]
        module.__file__ = str(path)
        sys.modules[names[name]] = module
        exec(compile(raw[name][0], str(path), "exec"), module.__dict__)
        loaded[name] = module
    return loaded["kernel"], loaded["bridge"]


def decimal_pi(precision):
    with localcontext() as context:
        context.prec = precision + 40

        def arctangent_inverse(n):
            x = D(1) / n
            power, total = x, D(0)
            for k in range(256):
                total += power / (2 * k + 1)
                power *= -(x * x)
            return total

        return +(16 * arctangent_inverse(5) - 4 * arctangent_inverse(239))


def decimal_erfc(x, pi, precision):
    if x < 0:
        return D(2) - decimal_erfc(-x, pi, precision)
    term, total = x, x
    for n in range(1, 2049):
        term *= -(x * x) * (2 * n - 1) / (D(n) * (2 * n + 1))
        total += term
        if n > int(x * x) and abs(term) < D(10) ** -(precision + 15):
            value = 1 - 2 * total / pi.sqrt()
            check(0 <= value <= 2, "independent Decimal erfc range")
            return value
    raise ArithmeticError("independent Decimal series did not converge")


def decimal_cdf(time_value, gap, mu, sigma, precision):
    with localcontext() as context:
        context.prec = precision + 40
        t, g, m, s = (D.from_float(v) for v in (time_value, gap, mu, sigma))
        if t == 0:
            return D(0)
        pi = decimal_pi(precision)
        denominator = D(2).sqrt() * s * t.sqrt()
        left = decimal_erfc((g - m * t) / denominator, pi, precision) / 2
        right = (
            (2 * m * g / (s * s)).exp()
            * decimal_erfc((g + m * t) / denominator, pi, precision) / 2
        )
        return +(left + right)


def base(**changes):
    values = {
        "initial_gap": 0.5, "mu": 0.0, "sigma": 1.0, "barrier": 1.0,
        "hold": 0.5, "remaining_time": 2.0,
        "normal": 2.0, "bridge_exponential": 0.5, "time_uniform": 0.5,
        "available_resource": F(10), "emission_reserve": F(2),
        "running_resource_rate": F(1, 3), "hit_resource": F(3, 2),
        "running_utility_rate": F(-2, 5), "hit_utility": F(7, 4),
    }
    values.update(changes)
    return values


def ledger(result, inputs):
    elapsed = F.from_float(result["elapsed"])
    reset = result["reset_applied"]
    resource = inputs["running_resource_rate"] * elapsed
    utility = inputs["running_utility_rate"] * elapsed
    if reset:
        resource += inputs["hit_resource"]
        utility += inputs["hit_utility"]
    after = inputs["available_resource"] - resource
    check(F(result["resource"]["segment_spent"]) == resource, "segment cost")
    check(F(result["resource"]["available_after"]) == after, "available resource")
    check(after >= inputs["emission_reserve"], "emission reserve")
    check(F(result["utility"]["segment_increment"]) == utility, "segment utility")
    check(result["resource"]["entry_charged_here"] == "0", "entry charged twice")
    check(result["resource"]["emission_charged_here"] == "0", "emission charged early")
    remainder = F.from_float(inputs["remaining_time"]) - elapsed
    check(F(result["remaining_time_fraction"]) == remainder, "remaining exact time")
    check(result["remaining_time"] == float(remainder), "remaining F64 time")


def _quantiles(kernel):
    rows = []
    REPORT["partial"]["quantiles"] = rows
    for label, gap, mu, sigma, clock in PROFILES:
        progress = {"profile": label, "physical": [gap, mu, sigma, clock]}
        REPORT["partial"]["cdf_profile"] = progress
        save()
        h240 = decimal_cdf(clock, gap, mu, sigma, 240)
        h320 = decimal_cdf(clock, gap, mu, sigma, 320)
        progress.update(decimal_240=str(h240), decimal_320=str(h320))
        save()
        check(abs(h240 / h320 - 1) < D("1e-100"), "independent CDF precision")
        calculated = kernel.first_hit_cdf(clock, gap, mu, sigma)
        horizon_error = abs(D.from_float(calculated) / h320 - 1)
        progress.update(f64=calculated, relative_error=str(horizon_error))
        save()
        check(horizon_error < D("2e-12"), "F64 horizon relative CDF error")
        for uniform in UNIFORMS:
            result = kernel.truncated_hit_time(gap, mu, sigma, clock, uniform)
            t = result["time"]
            h_at_t = decimal_cdf(t, gap, mu, sigma, 320)
            residual = abs(h_at_t / h320 - D.from_float(uniform))
            row = {
                "profile": label, "physical": [gap, mu, sigma, clock],
                "uniform": uniform, "result": result,
                "decimal_cdf_clock": str(h320), "decimal_cdf_at_time": str(h_at_t),
                "independent_decimal_conditional_residual": str(residual),
                "horizon_relative_error": str(horizon_error),
            }
            rows.append(row)
            save()
            check(0 < t < clock, "interior quantile time")
            check(residual < D("2e-12"), "independent conditional CDF residual")
            check(result["iterations"] <= 64, "bisection cap")
            check(result["true_quantile_enclosure_verified"] is False, "false enclosure")
    check(kernel.first_hit_cdf(0.0, 0.5, 0.0, 1.0) == 0.0, "CDF at zero")
    return {"name": "independent_reflection_quantiles", "cases": len(rows), "rows": rows}


def group_quantiles(kernel, _bridge):
    with localcontext() as context:
        context.prec = 360
        return _quantiles(kernel)


def group_survival(kernel, bridge):
    cases = (
        (base(normal=0.0, bridge_exponential=0.25), F(1, 2)),
        (base(initial_gap=1.5, mu=-0.25, sigma=0.5, hold=1.0,
              normal=-0.5, bridge_exponential=0.125), F(2)),
        (base(initial_gap=0.25, mu=0.25, hold=0.25,
              normal=-1.0, bridge_exponential=0.1), F(11, 16)),
    )
    rows = []
    REPORT["partial"]["survival"] = rows
    for inputs, expected_gap in cases:
        result = kernel.one_hit_or_clock(**inputs)
        rows.append(result)
        save()
        original = bridge.sample_from_base(
            inputs["normal"], inputs["bridge_exponential"], inputs["initial_gap"],
            inputs["mu"], inputs["sigma"], inputs["barrier"], inputs["hold"]
        )
        check(int(original["count"]) == 0, "declared survival fixture crossed")
        check(result["post_gap"] == float(original["gap"]) == float(expected_gap), "killed gap")
        check(result["numeric"]["quantile"] is None, "survival used hit quantile")
        check(result["reason"] == "clock" and not result["reset_applied"], "clock mark")
        ledger(result, inputs)
    return {"name": "survival_endpoint_and_ledger", "cases": len(rows), "rows": rows}


def group_hit_discard(kernel, bridge):
    first = kernel.one_hit_or_clock(**base(normal=2.0, bridge_exponential=0.5))
    REPORT["partial"]["hit_discard"] = [first]
    save()
    second = kernel.one_hit_or_clock(**base(normal=6.0, bridge_exponential=2.0))
    REPORT["partial"]["hit_discard"].append(second)
    save()
    counts = [
        int(bridge.sample_from_base(z, e, 0.5, 0.0, 1.0, 1.0, 0.5)["count"])
        for z, e in ((2.0, 0.5), (6.0, 2.0))
    ]
    check(counts[0] != counts[1] and min(counts) > 0, "different auxiliary futures")
    check(first == second, "hit output leaked auxiliary future")
    check(first["post_gap"] == 1.0 and first["post_voltage"] == 0.0, "reset state")
    check(first["reason"] == "hit" and not first["terminal"], "hit mark")
    check(not {"count", "gap", "voltage", "endpoint_increment", "variance"} & first.keys(),
          "raw future outputs exposed")
    ledger(first, base())
    return {"name": "hit_future_discard", "cases": 2, "auxiliary_counts": counts, "result": first}


def group_priority(kernel, _bridge):
    inputs = [
        base(time_uniform=1.0),
        base(time_uniform=1.0, remaining_time=0.5),
        base(normal=0.0, bridge_exponential=0.125, remaining_time=0.5),
        base(normal=0.0, bridge_exponential=0.125, remaining_time=1e-12),
    ]
    rows = []
    REPORT["partial"]["priority"] = rows
    for item in inputs:
        rows.append(kernel.one_hit_or_clock(**item))
        save()
    check(rows[0]["reason"] == "hit" and rows[0]["reset_applied"], "ordinary clock tie")
    check(rows[1]["state_kind"] == "terminal_boundary" and not rows[1]["reset_applied"],
          "terminal-first tie")
    check(rows[1]["post_gap"] == 0.0 and rows[1]["post_voltage"] == 1.0, "terminal boundary")
    check(rows[2]["terminal"] and not rows[2]["hit_by_clock"], "terminal survival")
    check(rows[3]["terminal"] and rows[3]["elapsed"] == 1e-12, "small remaining time")
    for result, item in zip(rows, inputs, strict=True):
        ledger(result, item)
    return {"name": "terminal_and_clock_priority", "cases": len(rows), "rows": rows}


def group_new_mode(kernel, _bridge):
    first = kernel.one_hit_or_clock(**base())
    REPORT["partial"]["new_mode"] = [first]
    save()
    inputs = base(
        initial_gap=first["post_gap"], mu=-0.5, sigma=0.5, hold=0.25,
        remaining_time=first["remaining_time"], normal=0.0,
        bridge_exponential=0.125, time_uniform=0.75,
        available_resource=F(first["resource"]["available_after"]) - F(1, 8),
    )
    second = kernel.one_hit_or_clock(**inputs)
    REPORT["partial"]["new_mode"].append(second)
    save()
    check(second["post_gap"] == 1.125 and second["reason"] == "clock", "fresh changed mode")
    ledger(second, inputs)
    return {"name": "new_mode_new_bases", "cases": 1, "outer_entry_resource": "1/8",
            "first": first, "second": second}


def group_rejections(kernel, _bridge):
    cases = (
        ("gap_zero", {"initial_gap": 0.0}, "initial_gap"),
        ("gap_large", {"initial_gap": 3.0}, "initial_gap"),
        ("drift_large", {"mu": 2.0}, "mu"),
        ("sigma_small", {"sigma": 0.25}, "sigma"),
        ("barrier_small", {"barrier": 0.125}, "barrier"),
        ("hold_zero", {"hold": 0.0}, "hold"),
        ("hold_large", {"hold": 3.0}, "hold"),
        ("remaining_zero", {"remaining_time": 0.0}, "remaining_time"),
        ("remaining_large", {"remaining_time": 17.0}, "remaining_time"),
        ("normal_nan", {"normal": float("nan")}, "normal"),
        ("normal_bool", {"normal": True}, "normal"),
        ("exponential_zero", {"bridge_exponential": 0.0}, "positive exponential"),
        ("exponential_inf", {"bridge_exponential": float("inf")}, "bridge_exponential"),
        ("uniform_zero", {"time_uniform": 0.0}, "uniform"),
        ("uniform_large", {"time_uniform": 1.125}, "time_uniform"),
        ("resource_float", {"available_resource": 10.0}, "Fraction"),
        ("reserve_negative", {"emission_reserve": F(-1)}, "nonnegative"),
        ("reserve_unfunded", {"available_resource": F(1)}, "reserve"),
        ("segment_unfunded", {"available_resource": F(3)}, "reserve"),
        ("rate_negative", {"running_resource_rate": F(-1)}, "nonnegative"),
        ("event_cost_negative", {"hit_resource": F(-1)}, "nonnegative"),
        ("utility_float", {"hit_utility": 1.0}, "Fraction"),
        ("input_bit_cap", {"available_resource": F(2**257)}, "bit cap"),
        ("count_cap", {"normal": 1e100}, "count exceeds"),
        ("variance_underflow", {"sigma": 0.5, "remaining_time": 5e-324}, "variance"),
        ("hit_cdf_underflow", {"normal": 1e10, "remaining_time": 1e-20}, "CDF target"),
        ("uniform_target_underflow", {"time_uniform": 5e-324}, "CDF target"),
    )
    rows = []
    REPORT["partial"]["rejections"] = rows
    for label, changes, message in cases:
        REPORT["partial"]["current_rejection"] = {"label": label, "changes": repr(changes)}
        save()
        try:
            accepted = kernel.one_hit_or_clock(**base(**changes))
        except (ValueError, ArithmeticError) as error:
            check(message in str(error), label + " wrong rejection reason")
            rows.append({"label": label, "changes": repr(changes),
                         "error_type": type(error).__name__, "error": str(error)})
        else:
            rows.append({"label": label, "unexpected_acceptance": accepted})
            save()
            raise AssertionError(label + " was accepted")
    return {"name": "domain_and_numeric_rejections", "cases": len(rows), "rows": rows}


def main():
    global OUTPUT
    parser = argparse.ArgumentParser()
    parser.add_argument("--kernel", type=Path, required=True)
    parser.add_argument("--bridge", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    OUTPUT = args.output
    started = time.monotonic()
    REPORT.update(status="running", python=platform.python_version(),
                  numpy=importlib.metadata.version("numpy"),
                  python_optimization=sys.flags.optimize, scientific_trials=0,
                  random_draws=0, source_expected={"kernel": KERNEL_SHA, "bridge": BRIDGE_SHA})
    paths = {"kernel": args.kernel, "bridge": args.bridge, "verifier": Path(__file__)}
    try:
        check(sys.flags.optimize == 0, "Python optimization must be disabled")
        REPORT["source_before"] = {name: digest(path) for name, path in paths.items()}
        save()
        kernel, bridge = load_sources(args.kernel, args.bridge)
        for group in (group_quantiles, group_survival, group_hit_discard,
                      group_priority, group_new_mode, group_rejections):
            REPORT["groups"].append(group(kernel, bridge))
            save()
        REPORT["status"] = "passed"
    except Exception as error:
        REPORT.update(status="failed", error_type=type(error).__name__, error=str(error))
    finally:
        try:
            REPORT["source_after"] = {name: digest(path) for name, path in paths.items()}
            check(REPORT.get("source_before") == REPORT["source_after"], "source changed")
        except Exception as error:
            REPORT.update(status="failed", identity_error=str(error))
        REPORT["wall_seconds"] = time.monotonic() - started
        save()
    return 0 if REPORT["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
