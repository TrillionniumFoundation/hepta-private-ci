"""Frozen finite qualification of the continuous hold risk-ledger implementation."""

import argparse
from copy import deepcopy
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import time
import traceback

import mpmath as mp

from hold_budget import HoldBudget, gradient_integral
from outward_decimal import Outward


def f(value):
    return Fraction(value)


def m(value):
    value = f(value)
    return mp.mpf(value.numerator)/value.denominator


def problem(profile):
    names = ("beta", "diffusion", "reset", "refractory", "kind", "coordinate")
    cells = []
    for row in profile["cells"]:
        cells.append({name: (value if name == "kind" else f(value))
                      for name, value in zip(names, row)})
    return dict(cells=cells, duration=f(profile["duration"]),
                resource_weights=profile["weights"].copy(),
                resource_initial=profile["initial"], resource_budget=profile["budget"])


def construct(profile):
    return HoldBudget(problem(profile), [f(x) for x in profile["caps"]],
                      f(profile["epsilon"]), [f(x) for x in profile["grid"]],
                      f(profile["delta"]), precision=100)


def reference_integral(values, weight):
    eb, ed, ea, er, eu, et, esa, esb = map(f, values)
    if weight == 0 or esa == esb:
        return Fraction(0)
    ek = max(Fraction(0), eu-eb)/ed
    eh = 1/ea+max(Fraction(0), eb-eu)/(6*ed)
    if et > er and eh > ek and esb >= 1/(ed*(eh-ek)**2):
        return eh*(esa-esb)
    beta, diffusion, reset, wait, cap, duration, sa, sb = map(m, values)
    drift = beta-cap
    k = max(mp.mpf(0), -drift)/diffusion
    high = 1/reset+max(mp.mpf(0), drift)/(6*diffusion)
    lo, hi = mp.sqrt(sb), mp.sqrt(sa)
    if duration <= wait or high <= k:
        return mp.quad(lambda y: 2/mp.sqrt(diffusion)+2*k*y, [lo, hi])
    cut = 1/(mp.sqrt(diffusion)*(high-k))
    nodes = [lo]+([cut] if lo < cut < hi else [])+[hi]
    return mp.quad(lambda y: max(2/mp.sqrt(diffusion)+2*k*y, 2*high*y), nodes)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    protocol = json.loads((root/"HOLD_PROTOCOL.json").read_text())
    freeze = json.loads((root/"HOLD_SOURCE_FREEZE.json").read_text())
    mp.mp.dps = protocol["reference_digits"]
    assertions, failed = 0, False
    results, trace, guards = [], [], []

    def check(condition, label):
        nonlocal assertions
        if not condition:
            raise AssertionError(label)
        assertions += 1

    def verify_freeze():
        for name, digest in freeze["files"].items():
            check(hashlib.sha256((root/name).read_bytes()).hexdigest() == digest,
                  "source readback: "+name)

    def reject(name, action, obj=None):
        before = None if obj is None else obj.snapshot()
        try:
            action()
        except (ValueError, ArithmeticError, TypeError):
            check(True, name)
            if obj is not None:
                check(obj.snapshot() == before, "atomic rejection: "+name)
            guards.append(name)
        else:
            raise AssertionError("expected rejection: "+name)

    try:
        verify_freeze()
        for case in protocol["coefficient_cases"]:
            name, *rest = case
            values, weight = rest[:-1], rest[-1]
            result = gradient_integral(*[f(x) for x in values],
                                       resource_weight=weight, precision=100)
            lo, hi = map(mp.mpf, result["interval"])
            reference = reference_integral(values, weight)
            if isinstance(reference, Fraction):
                check(Fraction(Decimal(result["interval"][0])) <= reference <=
                      Fraction(Decimal(result["interval"][1])), "exact independent integral: "+name)
                result["reference_kind"] = "exact_rational_constant_or_zero"
            else:
                check(lo <= reference <= hi, "independent integral: "+name)
                result["reference_kind"] = "transformed_polynomial_quadrature"
            check(0 <= lo <= hi, "nonnegative integral: "+name)
            check(hi-lo < mp.mpf("1e-85"), "outward width: "+name)
            beta, diffusion, reset, wait, cap, duration, sa, sb = map(f, values)
            if weight and sa > sb and duration > wait:
                calc = Outward(100)
                difference = calc.sub(calc.sqrt(calc.point(sa)),
                                      calc.zero if sb == 0 else calc.sqrt(calc.point(sb)))
                old_first = calc.div(calc.mul(calc.point(2), difference),
                                     calc.sqrt(calc.point(diffusion)))
                drift = beta-cap
                old_constant = 5/(2*reset)+max(0, drift)/(2*diffusion)+max(0, -drift)/diffusion
                old = calc.add(old_first, calc.point(old_constant*(sa-sb)))
                check(Decimal(result["interval"][1]) <= old[0],
                      "strict outward inclusion against unrun sum design: "+name)
                result["unrun_sum_comparison_lower"] = str(old[0])
            result.update(case=name, independent_integral=(str(reference) if isinstance(reference, Fraction)
                                                          else mp.nstr(reference, 160)))
            results.append(result)

        for profile in protocol["profiles"]:
            controller = construct(profile)
            initial = controller.snapshot()
            charges = Fraction(0)
            for index, nominal in enumerate(profile["nominals"]):
                before = controller.snapshot()
                balance = f(before["balance_exact"])
                allowance = balance/(len(profile["nominals"])-index+1)
                record = controller.advance(f(profile["grid"][index]),
                                            [f(x) for x in nominal], allowance)
                charge = f(record["charge_exact"])
                check(0 <= charge <= allowance <= balance, "exact debit")
                check(f(record["balance_after_exact"]) == balance-charge, "no replenishment")
                check(controller.snapshot()["step"] == index+1, "single advance")
                for cap, actual, exact, coefficient, weight in zip(
                        profile["caps"], record["action"], record["projection"]["action"],
                        record["coefficient_upper_exact"], profile["weights"]):
                    actual_exact = Fraction.from_float(actual)
                    check(-f(cap) <= f(exact) <= actual_exact <= f(cap), "upward actual rounding")
                    if weight == 0:
                        check(f(coefficient) == 0, "zero resource coefficient")
                check(record["root_delta_exact"] == str(f(profile["delta"])), "fixed root delta")
                check(record["epsilon_exact"] == str(f(profile["epsilon"])), "fixed epsilon")
                check(record["absolute_end_exact"] == str(f(profile["grid"][index+1])),
                      "fixed absolute clock")
                charges += charge
                snapshot = controller.snapshot()
                check(f(Decimal(snapshot["minimum_risk_interval"][1]))+charges
                      <= f(profile["epsilon"]), "continuous root-risk theorem premise")
                record["profile"] = profile["name"]
                trace.append(record)
                reject(profile["name"]+":repeated_time:"+str(index),
                       lambda c=controller, t=f(profile["grid"][index]):
                           c.advance(t, [0]*len(profile["caps"]), 0), controller)
            check(controller.snapshot()["completed"], "complete finite grid")
            check(charges <= f(initial["initial_balance_exact"]), "total root balance")
            if profile["name"] == "zero_balance":
                check(charges == 0 and controller.snapshot()["balance_exact"] == "0",
                      "zero balance remains zero")

        base = protocol["profiles"][0]
        guard_controller = construct(base)
        now = f(base["grid"][0])
        balance = f(guard_controller.snapshot()["balance_exact"])
        for name, action in [
            ("stale_time", lambda: guard_controller.advance(now-1, [0, 0], 0)),
            ("future_time", lambda: guard_controller.advance(now+1, [0, 0], 0)),
            ("negative_allowance", lambda: guard_controller.advance(now, [0, 0], -1)),
            ("overspend", lambda: guard_controller.advance(now, [0, 0], balance+1)),
            ("nominal_nan", lambda: guard_controller.advance(now, [float("nan"), 0], 0)),
            ("nominal_shape", lambda: guard_controller.advance(now, [0], 0)),
            ("boolean_allowance", lambda: guard_controller.advance(now, [0, 0], True)),
        ]:
            reject(name, action, guard_controller)
        completed = construct(protocol["profiles"][-1])
        reject("completed", lambda: completed.advance(42, [0], 0), completed)
        bad = problem(base)
        args0 = ([f(x) for x in base["caps"]], f(base["epsilon"]),
                 [f(x) for x in base["grid"]], f(base["delta"]))
        reject("nonrepresentable_cap", lambda: HoldBudget(bad, [f("1/10"), 1], *args0[1:]))
        reject("grid_span", lambda: HoldBudget(bad, args0[0], args0[1], [10, 11], args0[3]))
        reject("grid_order", lambda: HoldBudget(bad, args0[0], args0[1], [10, 10], args0[3]))
        reject("negative_delta", lambda: HoldBudget(bad, *args0[:-1], -1))
        reject("negative_epsilon", lambda: HoldBudget(bad, args0[0], -1, args0[2], args0[3]))
        bad_physical = deepcopy(bad)
        bad_physical["cells"][0]["diffusion"] = 0
        reject("invalid_diffusion", lambda: HoldBudget(bad_physical, *args0))
        check(set(protocol["guard_names"]) <= set(guards), "all frozen guards reached")
        verify_freeze()
    except Exception:
        failed = True
        (out/"FAILURE.txt").write_text(traceback.format_exc())
        raise
    finally:
        result = dict(status="failed" if failed else "passed", assertions=assertions,
                      coefficient_cases=len(results), profiles=len(protocol["profiles"]),
                      held_actions=len(trace), rejection_cases=len(guards),
                      coefficient_results=results, traces=trace, rejections=guards,
                      source_freeze=freeze, python=platform.python_version(),
                      mpmath=mp.__version__, elapsed_seconds=time.monotonic()-started,
                      sampled_paths=0, time_stepped_sde_runs=0, owner_writes=0,
                      new_task_samples=0, scope=protocol["scope"])
        (out/"RESULT.json").write_text(json.dumps(result, indent=2)+"\n")
        print(json.dumps({k:result[k] for k in ("status","assertions","coefficient_cases",
                                               "held_actions","rejection_cases","elapsed_seconds")}))


if __name__ == "__main__":
    main()
