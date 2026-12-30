"""Independent numerical checks for the frozen reward/JVP research kernel.

Run: python validate.py --output results.json
Reference routes: SciPy block expm, expm_frechet, two FD step sizes, direct
augmented polynomial, and 70-decimal mpmath computations of exact rational
problems. No checkpoint, model training, network access, or credentials needed.
"""

import argparse
from dataclasses import asdict
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
import time

import mpmath as mp
import numpy as np
import scipy
from scipy.linalg import expm, expm_frechet
from scipy.stats import poisson

from reward_uniformization import FrozenPlan, flow_reward_jvp


ROOT = Path(__file__).resolve().parent


def blocks(q, r, e, dr):
    n, s = r.shape
    a = np.zeros((n + s, n + s))
    da = np.zeros_like(a)
    a[:n, :n], a[:n, n:] = q, r
    da[:n, :n], da[:n, n:] = e, dr
    return a, da


def block_reference(q, r, p, e, dr, dp, t):
    a, da = blocks(q, r, e, dr)
    n, s = r.shape
    m = n + s
    doubled = np.block([[t * a, t * da], [np.zeros_like(a), t * a]])
    whole = expm(doubled)
    ea, la = whole[:m, :m], whole[:m, m:]
    initial = np.r_[p, np.zeros(s)]
    dinitial = np.r_[dp, np.zeros(s)]
    value = initial @ ea
    derivative = dinitial @ ea + initial @ la
    return value, derivative


def frechet_reference(q, r, p, e, dr, dp, t):
    a, da = blocks(q, r, e, dr)
    ea, la = expm_frechet(t * a, t * da)
    s = r.shape[1]
    initial, dinitial = np.r_[p, np.zeros(s)], np.r_[dp, np.zeros(s)]
    return initial @ ea, dinitial @ ea + initial @ la


def direct_polynomial(q, r, p, e, dr, dp, plan):
    """An augmented-matrix power recurrence, independent of split recurrence.

    Repeated full-augmentation actions attenuate old cumulative rewards by
    retained mass at each substep. The optional preserve variant intentionally
    changes this operation and is compared to the polynomial only at one step.
    """
    a, da = blocks(q, r, e, dr)
    s = r.shape[1]
    trans, dtrans = np.eye(len(a)) + a / plan.rate, da / plan.rate
    x, dx = np.r_[p, np.zeros(s)], np.r_[dp, np.zeros(s)]
    mean = plan.rate * plan.duration / plan.substeps
    for _ in range(plan.substeps):
        w = math.exp(-mean)
        total, dtotal = w * x, w * dx
        for k in range(1, plan.order + 1):
            dx, x = dx @ trans + x @ dtrans, x @ trans
            w *= mean / k
            total += w * x
            dtotal += w * dx
        x, dx = total, dtotal
    return x, dx


def hcsn_case(drift, boundary, direction, signed=False):
    """NumPy transcription of the pinned capsule's frozen-generator formulas.

    It is NOT a native/PyTorch replay and does not differentiate QVI or remap.
    Default source profile: bins=6, stages=3, extent=2, sigma=.55,
    refractory=.2, reset absolute=1.2. Drift stays strictly negative and the
    reset point stays strictly between grid knots in the validation cases.
    """
    bins, stages, width = 6, 3, 2.0 / 6
    sigma, reset, phase_rate = 0.55, 1.2, 15.0
    centers = (np.arange(bins) + 0.5) * width
    margin = reset - boundary
    distance = margin - centers
    if drift >= 0 or not centers[0] < margin < centers[-1]:
        raise ValueError("case leaves fixed negative-drift/interior-reset region")
    if np.min(np.abs(np.abs(distance) - width)) < 1e-7 or np.min(np.abs(distance)) < 1e-7:
        raise ValueError("case is too close to a deposition knot")
    diffusion = sigma * sigma / (2 * width * width)
    left = np.full(bins, -drift / width + diffusion)
    right = np.full(bins, diffusion)
    left[0] += diffusion
    right[-1] += diffusion
    size = bins + stages + 1
    q, e = np.zeros((size, size)), np.zeros((size, size))
    dmu, db = direction
    for i in range(bins):
        q[i, i] -= left[i] + right[i]
        e[i, i] += dmu / width
        if i > 0:
            q[i, i - 1] += left[i]
            e[i, i - 1] -= dmu / width
        else:
            q[i, bins] += left[i]
            e[i, bins] -= dmu / width
        if i + 1 < bins:
            q[i, i + 1] += right[i]
        else:
            q[i, i] += right[i]  # reflecting upper finite-volume boundary
    deposit = np.maximum(0.0, 1.0 - np.abs(distance) / width)
    ddeposit = db * np.sign(distance) / width * (np.abs(distance) < width)
    for j in range(stages):
        q[bins + j, bins + j] = -phase_rate
        if j + 1 < stages:
            q[bins + j, bins + j + 1] = phase_rate
        else:
            q[bins + j, :bins] = phase_rate * deposit
            e[bins + j, :bins] = phase_rate * ddeposit
    event = np.zeros(size)
    event[0] = left[0]
    devent = np.zeros(size)
    devent[0] = -dmu / width
    occupancy = np.r_[np.ones(bins), np.zeros(stages + 1)]
    rewards = np.stack([event, occupancy], axis=1)
    drewards = np.stack([devent, np.zeros(size)], axis=1)
    initial = np.r_[deposit, np.zeros(stages + 1)]
    dinitial = np.r_[ddeposit, np.zeros(stages + 1)]
    if signed:
        sign = np.linspace(-1.2, 0.8, size)
        initial *= sign
        dinitial *= sign
    return q, rewards, initial, e, drewards, dinitial


def errors(observed, reference):
    n = len(observed["state"])
    value, derivative = reference
    return {
        "state_l1": float(np.linalg.norm(observed["state"] - value[:n], 1)),
        "state_direction_l1": float(np.linalg.norm(observed["state_direction"] - derivative[:n], 1)),
        "reward_linf": float(np.max(np.abs(observed["reward"] - value[n:]))),
        "reward_direction_linf": float(np.max(np.abs(observed["reward_direction"] - derivative[n:]))),
    }


def case_check(name, q, r, p, e, dr, dp, plan, do_fd=True, preserve=False):
    out = flow_reward_jvp(q, r, p, e, dr, dp, plan, preserve)
    ref = block_reference(q, r, p, e, dr, dp, plan.duration)
    other = frechet_reference(q, r, p, e, dr, dp, plan.duration)
    result = {"name": name, "dimension": len(q), "channels": r.shape[1],
              "plan": asdict(plan), "errors": errors(out, ref), "bounds": out["bounds"],
              "reference_agreement": float(max(np.max(np.abs(ref[0] - other[0])),
                                                np.max(np.abs(ref[1] - other[1])))),
              "transition_norm": out["diagnostics"]["transition_row_norm"],
              "accumulation_mode": out["diagnostics"]["accumulation_mode"]}
    scale = max(1.0, float(np.max(np.abs(ref[0]))), float(np.max(np.abs(ref[1]))))
    # This margin is reported explicitly, not folded into the mathematical
    # truncation bound. High precision checks report their own much smaller
    # arithmetic comparison margin; neither is a formal rounding bound.
    slack = 5e-11 * scale
    result["floating_reference_margin"] = slack
    result["bound_plus_roundoff_margin_pass"] = all(
        value <= out["bounds"][key] + slack for key, value in result["errors"].items())
    if not preserve or plan.substeps == 1:
        poly = direct_polynomial(q, r, p, e, dr, dp, plan)
        result["direct_polynomial_errors"] = errors(out, poly)
    if do_fd:
        fd_rows = []
        for step in (2e-5, 1e-5):
            plus = block_reference(q + step * e, r + step * dr, p + step * dp,
                                   e, dr, dp, plan.duration)[0]
            minus = block_reference(q - step * e, r - step * dr, p - step * dp,
                                    e, dr, dp, plan.duration)[0]
            fd = (plus - minus) / (2 * step)
            fd_rows.append({"step": step, "linf_error": float(np.max(np.abs(fd - ref[1])))})
        result["finite_difference"] = fd_rows
    return result


def random_cases():
    rng = np.random.default_rng(20261214)
    records = []
    for k in range(24):
        n, s = 2 + k % 5, 1 + k % 3
        off = rng.uniform(0.03, 1.0, size=(n, n))
        np.fill_diagonal(off, 0.0)
        q = off - np.diag(np.sum(off, axis=1))
        # Cover conservative, killed, and finite-growth matrices.
        family = k % 3
        if family == 1:
            q -= np.diag(rng.uniform(0.05, 0.2, size=n))
        elif family == 2:
            q += np.eye(n) * 0.12
        e = rng.normal(0, 0.2, size=(n, n))
        if k % 2:
            np.fill_diagonal(e, 0.0)
            e -= np.diag(np.sum(e, axis=1))
        r, dr = rng.normal(size=(n, s)), rng.normal(0, 0.1, size=(n, s))
        p = rng.uniform(size=n)
        p /= np.sum(p)
        if k % 4 == 0:
            p *= rng.choice([-1, 1], size=n)
        dp = rng.normal(0, 0.1, size=n)
        rate = max(1.0, float(np.max(-np.diag(q))) * 1.1)
        t = (0.0, 0.2, 1.0, 3.0)[k % 4]
        substeps = max(1, math.ceil(rate * t / 4))
        order = (0, 3, 9, 32)[k % 4]
        records.append(case_check(f"random_{k:02d}", q, r, p, e, dr, dp,
                                  FrozenPlan(rate, t, order, substeps), do_fd=k < 12))
    return records


def physical_cases():
    records = []
    for i, drift in enumerate((-0.34, -0.2, -0.06)):
        for j, boundary in enumerate((0.11, 0.19, 0.27)):
            for signed in (False, True):
                q, r, p, e, dr, dp = hcsn_case(drift, boundary, (0.07, -0.04), signed)
                for order in (2, 12, 40):
                    records.append(case_check(
                        f"hcsn_mu{i}_b{j}_signed{int(signed)}_n{order}", q, r, p, e, dr, dp,
                        FrozenPlan(15.0, 0.25, order, 1), do_fd=order == 40))
    # One large-mean duration needs segmentation. This is an operator check,
    # not a valid full-network macro-step in the capsule's config contract.
    q, r, p, e, dr, dp = hcsn_case(-0.2, 0.19, (0.07, -0.04), False)
    for preserve in (False, True):
        for order in (2, 8, 16, 48):
            records.append(case_check(f"hcsn_segmented_operator_only_preserve{int(preserve)}_n{order}", q, r, p, e, dr, dp,
                                      FrozenPlan(15.0, 8.0, order, 8), do_fd=order==48, preserve=preserve))
    return records


def high_precision_checks():
    mp.mp.dps = 70
    cases = [
        (mp.matrix([[-2, 2], [1, -1]]), mp.matrix([[1, -2], [3, 1]]),
         mp.matrix([[-1, 1], [0, 0]]), mp.matrix([[mp.mpf(1)/5, 0], [0, -mp.mpf(1)/7]])),
        (mp.matrix([[-3, 2], [1, -2]]), mp.matrix([[1], [-3]]),
         mp.matrix([[0, mp.mpf(1)/3], [-mp.mpf(1)/5, 0]]), mp.matrix([[mp.mpf(1)/5], [0]])),
        (mp.matrix([[-1, 2], [1, -mp.mpf(1)/2]]), mp.matrix([[1], [-2]]),
         mp.matrix([[mp.mpf(1)/4, -mp.mpf(1)/3], [mp.mpf(1)/7, 0]]), mp.matrix([[0], [mp.mpf(1)/9]])),
    ]
    records = []
    for case_id, (q, r, e, dr) in enumerate(cases):
        n, s, rate, t = q.rows, r.cols, mp.mpf(4), mp.mpf(3)/5
        p, dp = mp.matrix([[mp.mpf(2)/3, mp.mpf(1)/3]]), mp.matrix([[mp.mpf(1)/7, -mp.mpf(1)/5]])
        a, da = mp.zeros(n+s), mp.zeros(n+s)
        for i in range(n):
            for j in range(n):
                a[i,j], da[i,j] = q[i,j], e[i,j]
            for j in range(s):
                a[i,n+j], da[i,n+j] = r[i,j], dr[i,j]
        doubled = mp.zeros(2*(n+s))
        for i in range(n+s):
            for j in range(n+s):
                doubled[i,j] = t*a[i,j]
                doubled[i,n+s+j] = t*da[i,j]
                doubled[n+s+i,n+s+j] = t*a[i,j]
        ee = mp.expm(doubled)
        x0, dx0 = mp.matrix([[*list(p), *([0]*s)]]), mp.matrix([[*list(dp), *([0]*s)]])
        real = x0*ee[:n+s,:n+s]
        dreal = dx0*ee[:n+s,:n+s]+x0*ee[:n+s,n+s:]
        P = mp.eye(n)+q/rate
        c = max(mp.mpf(1), max(sum(abs(P[i,j]) for j in range(n)) for i in range(n)))
        enorm = max(sum(abs(e[i,j]) for j in range(n)) for i in range(n))
        rnorm, drnorm = max(abs(x) for x in r), max(abs(x) for x in dr)
        pn, vn = sum(abs(x) for x in p), sum(abs(x) for x in dp)
        z, tilted = rate*t, c*rate*t
        growth = mp.exp((c-1)*z)
        def tail(first):
            if first <= 0:
                return mp.mpf(1)
            return mp.gammainc(first, 0, tilted)/mp.factorial(first-1)
        trans, dtrans = mp.eye(n+s)+a/rate, da/rate
        for order in (0, 1, 2, 4, 8, 16):
            x, dx = x0.copy(), dx0.copy()
            w = mp.exp(-z)
            total, dtotal = w*x, w*dx
            for k in range(1, order+1):
                dx, x = dx*trans+x*dtrans, x*trans
                w *= z/k
                total, dtotal = total+w*x, dtotal+w*dx
            errs = [sum(abs(total[j]-real[j]) for j in range(n)),
                    sum(abs(dtotal[j]-dreal[j]) for j in range(n)),
                    max(abs(total[n+j]-real[n+j]) for j in range(s)),
                    max(abs(dtotal[n+j]-dreal[n+j]) for j in range(s))]
            bs = [pn*growth*tail(order+1),
                  growth*(vn*tail(order+1)+pn*t*enorm*tail(order)),
                  pn*growth*t*rnorm*tail(order),
                  growth*(t*(vn*rnorm+pn*drnorm)*tail(order)
                          +pn*t*t*enorm*rnorm*tail(order-1)/2)]
            # The conservative-state inequality is an exact equality here.
            # Independent 70-digit expm and incomplete-gamma evaluation can
            # differ in the last bit. Preserve the raw excess and use a
            # declared comparison margin, separate from the analytic bound.
            margin = mp.mpf('1e-60') * max(mp.mpf(1), *errs, *bs)
            records.append({"case": case_id, "order": order,
                            "errors": [mp.nstr(x,30) for x in errs],
                            "bounds": [mp.nstr(x,30) for x in bs],
                            "comparison_margin": mp.nstr(margin,30),
                            "raw_largest_positive_excess": mp.nstr(max(mp.mpf(0), *(x-b for x,b in zip(errs,bs))),30),
                            "bounds_with_comparison_margin_pass": all(x <= b+margin for x,b in zip(errs,bs))})
    return records


def sharpness_and_rejection_checks():
    # For Q=0, p=r=dQ=1, dr=dp=0, these tail indices are exact.
    records=[]
    for order in (0,1,2,5):
        result=flow_reward_jvp([[0]], [[1]], [1], [[1]], [[0]], [0], FrozenPlan(1,1,order))
        reward_error = 1-float(result["reward"][0])
        derivative_error = 0.5-float(result["reward_direction"][0])
        correct_reward = float(poisson.sf(order-1,1))
        correct_derivative = 0.5*float(poisson.sf(order-2,1)) if order>=1 else 0.5
        wrong_state_tail = float(poisson.sf(order,1))
        records.append({"order":order,"reward_error":reward_error,
                        "reward_tail":correct_reward,"reward_direction_error":derivative_error,
                        "reward_direction_tail":correct_derivative,
                        "incorrect_state_tail":wrong_state_tail,
                        "state_tail_is_invalid_for_reward":reward_error>wrong_state_tail,
                        "sharp_equalities_pass":abs(reward_error-correct_reward)<2e-15
                            and abs(derivative_error-correct_derivative)<2e-15})
    invalid=0
    for kwargs in ({"rate":0,"duration":1,"order":2},
                   {"rate":1,"duration":-1,"order":2},
                   {"rate":1,"duration":1,"order":-1},
                   {"rate":1,"duration":1,"order":2,"substeps":0},
                   {"rate":100,"duration":1,"order":2}):
        try:
            FrozenPlan(**kwargs)
        except ValueError:
            invalid+=1
        else:
            raise AssertionError("invalid plan accepted")
    return {"sharpness":records,"invalid_plans_rejected":invalid}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args=parser.parse_args()
    started=time.perf_counter()
    numeric=random_cases()+physical_cases()
    high=high_precision_checks()
    edge=sharpness_and_rejection_checks()
    fine=[r for r in numeric if r["plan"]["order"]>=32]
    fd=[d["linf_error"] for r in numeric for d in r.get("finite_difference",[])]
    poly=[v for r in numeric for v in r.get("direct_polynomial_errors",{}).values()]
    max_fine={key:max(r["errors"][key] for r in fine) for key in fine[0]["errors"]}
    criteria={
        "all_numeric_bounds_with_reported_margin":all(r["bound_plus_roundoff_margin_pass"] for r in numeric),
        "all_high_precision_bounds_with_reported_margin":all(r["bounds_with_comparison_margin_pass"] for r in high),
        "sharp_tail_indices":all(r["sharp_equalities_pass"] for r in edge["sharpness"]),
        "wrong_state_tail_counterexample":all(r["state_tail_is_invalid_for_reward"] for r in edge["sharpness"]),
        "direct_augmented_polynomial_agreement":max(poly)<2e-12,
        "two_reference_routes_agree":max(r["reference_agreement"] for r in numeric)<2e-10,
        "fine_action_accuracy":max(max_fine.values())<5e-9,
        "finite_difference_derivatives":max(fd)<5e-7,
        "invalid_plans_rejected":edge["invalid_plans_rejected"]==5,
    }
    report={
        "schema":"hepta-reward-uniformization-jvp-v1",
        "study":"isolated frozen-generator and cumulative-reward operator; no model training",
        "execution":{"python":sys.version,"platform":platform.platform(),
                     "numpy":np.__version__,"scipy":scipy.__version__,"mpmath":mp.__version__,
                     "elapsed_seconds":time.perf_counter()-started},
        "source_sha256":{p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in (ROOT/'reward_uniformization.py',Path(__file__).resolve())},
        "case_counts":{"binary64":len(numeric),"high_precision":len(high),
                       "sharpness":len(edge["sharpness"]),"rejected_plans":edge["invalid_plans_rejected"]},
        "criteria":criteria,"passed":all(criteria.values()),
        "summary":{"fine_case_max_errors":max_fine,"largest_fd_error":max(fd),
                   "largest_polynomial_error":max(poly)},
        "binary64_cases":numeric,"high_precision_cases":high,"edge_cases":edge,
        "limitations":["Analytic truncation bounds exclude floating-point roundoff.",
                       "High precision checks are finite numerical checks, not a substitute for the proof.",
                       "HCSN cases transcribe pinned generator formulas in NumPy; no native/PyTorch runtime is used.",
                       "No QVI root, remap derivative, network training, full-parameter inverse, or speedup is validated."]}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:report[k] for k in ('passed','case_counts','criteria','summary','source_sha256','execution')},indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__=='__main__':
    main()

