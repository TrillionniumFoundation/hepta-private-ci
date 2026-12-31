"""Independent analytic checks for the frozen R14 error-kernel module."""
import os
import resource
import signal
import time

STARTED = time.monotonic()
signal.signal(signal.SIGALRM, signal.SIG_DFL)
signal.setitimer(signal.ITIMER_REAL, 25.0)
resource.setrlimit(resource.RLIMIT_AS, (128 * 1024**2, 128 * 1024**2))
resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2, 1024**2))
if 2 not in os.sched_getaffinity(0):
    raise RuntimeError("frozen validation CPU2 is unavailable")
os.sched_setaffinity(0, {2})
if os.sched_getaffinity(0) != {2}:
    raise RuntimeError("CPU affinity readback failed")

import hashlib
import importlib.util
import json
import math
import struct
import sys
import uuid
from fractions import Fraction as F
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "error_kernels.py"
EXPECTED_SOURCE = "9f26cb3e4ecf446ec659d0c9f395745f29f3733dc883d1c1cd7afa6591d4eed8"
EXPECTED_BYTES = 11168
OUTPUT = ROOT / "kernel_validation_v1"
LIMITS = {
    "kernel_calls": 1000, "kernel_terms": 50000, "kernel_roundings": 600000,
    "error_bound_calls": 100, "readout_error_calls": 100,
    "moment_query_calls": 100, "horner_steps": 2000,
    "field_error_terms": 2000, "query_roundings": 20000,
}
REFERENCE_TERMS = 0


def exact_text(x):
    if isinstance(x, F):
        return str(x)
    raise TypeError(type(x).__name__)


def write_json(name, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, default=exact_text)
           + "\n").encode()
    if len(raw) > 512 * 1024:
        raise RuntimeError("fixed JSON output cap")
    target = OUTPUT / name
    temporary = OUTPUT / (name + ".tmp")
    with temporary.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(target)
    return {"name": name, "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}


class Budget:
    def __init__(self):
        self.counts = {key: 0 for key in LIMITS}

    def tick(self, key, amount=1):
        if type(amount) is not int or amount < 1 or key not in LIMITS:
            raise ValueError("invalid counter")
        self.counts[key] += amount
        if self.counts[key] > LIMITS[key]:
            raise RuntimeError("fixed arithmetic cap: " + key)
        if time.monotonic() - STARTED > 20:
            raise RuntimeError("fixed internal validation wall cap")


def add(x, y):
    return (x[0] + y[0], x[1] + y[1])


def sub(x, y):
    return (x[0] - y[1], x[1] - y[0])


def scale(x, a):
    return (x[0] * a, x[1] * a) if a >= 0 else (x[1] * a, x[0] * a)


def point(x):
    return (F(x), F(x))


def exp_negative(x):
    global REFERENCE_TERMS
    if x < 0:
        raise ValueError("reference exponent domain")
    term = F(1)
    total = term
    upper = None
    for n in range(82):
        REFERENCE_TERMS += 1
        if n:
            term *= -x / n
            total += term
        if n == 80:
            upper = total
        if n % 16 == 0 and time.monotonic() - STARTED > 20:
            raise RuntimeError("reference arithmetic wall cap")
    return (total, upper)

def exact_kernels(lam, t):
    # Independent exact exponential and closed forms, not Q192 integrated series.
    e = exp_negative(lam * t)
    phi = scale(sub(point(1), e), 1 / lam)
    psi = scale(sub(point(1), scale(e, 1 + lam * t)), 1 / lam**2)
    chi = scale(sub(point(t), phi), 1 / lam)
    zeta = scale(add(sub(point(t), scale(phi, 2)), scale(e, t)),
                 1 / lam**2)
    return {key: (max(F(0), value[0]), value[1])
            for key, value in
            (("e", e), ("phi", phi), ("psi", psi),
             ("chi", chi), ("zeta", zeta))}


def saved_reference(interval):
    scale256 = 1 << 256
    lo, hi = interval
    return (F((lo.numerator * scale256) // lo.denominator, scale256),
            F(-((-hi.numerator * scale256) // hi.denominator), scale256))


def abs_upper(interval):
    return max(abs(interval[0]), abs(interval[1]))


def true_nonlinear(r0, w0, t):
    # Exact solution of R'=1-R, W'=-W+2R^2, with fixed initial values.
    ks = exact_kernels(F(1), t)
    e, phi, psi = ks["e"], ks["phi"], ks["psi"]
    e2 = exp_negative(2 * t)
    u = r0 - 1
    r = add(point(1), scale(e, u))
    w = add(add(point(2), scale(e, w0 - 2)),
            add(scale(e, 4 * u * t), scale(sub(e, e2), 2 * u * u)))
    mr = add(point(t), scale(phi, u))
    mw = add(add(point(2 * t), scale(phi, w0 - 2)),
             add(scale(psi, 4 * u),
                 scale(sub(phi, scale(sub(point(1), e2), F(1, 2))),
                       2 * u * u)))
    return (r, w), (mr, mw)


def run():
    if len(sys.argv) != 2 or len(sys.argv[1]) != 64:
        raise ValueError("expected frozen checker SHA256")
    self_raw = Path(__file__).read_bytes()
    self_sha = hashlib.sha256(self_raw).hexdigest()
    if self_sha != sys.argv[1]:
        raise RuntimeError("checker identity mismatch")
    raw = SOURCE.read_bytes()
    if len(raw) != EXPECTED_BYTES or hashlib.sha256(raw).hexdigest() != EXPECTED_SOURCE:
        raise RuntimeError("module identity mismatch")
    OUTPUT.mkdir()
    record = {
        "schema": "hepta.hcsn.r14.error-kernel-analytic-validation.v1",
        "execution_id": str(uuid.uuid4()), "status": "started",
        "accepted": False, "source_sha256": EXPECTED_SOURCE,
        "checker_sha256": self_sha, "rows": [],
        "new_ODE_solves": 0, "new_coefficient_tables": 0,
        "new_parameter_fields": 0, "new_financial_calls": 0,
        "scope": "Independent exact analytic validation of kernel/readout/query module; not the full R14 field or model qualification.",
        "runtime": {"python": sys.version, "affinity": sorted(os.sched_getaffinity(0)),
                    "as": resource.getrlimit(resource.RLIMIT_AS),
                    "cpu": resource.getrlimit(resource.RLIMIT_CPU),
                    "fsize": resource.getrlimit(resource.RLIMIT_FSIZE)},
    }
    write_json("STARTED.json", record)
    budget = Budget()

    def row(name, checks, **details):
        item = {"name": name, "checks": checks, **details}
        record["rows"].append(item)
        write_json("PROGRESS.json", record)
        if not all(checks.values()):
            raise AssertionError(name)

    try:
        spec = importlib.util.spec_from_file_location("r14_frozen_error_kernels", SOURCE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if set(module.COUNTER_NAMES) != set(LIMITS):
            raise RuntimeError("counter registration mismatch")
        if module.Q192 != 1 << 192:
            raise RuntimeError("arithmetic grid mismatch")
        cases = [
            (F(1), F(0)), (F(1), F(1, 2)), (F(1), F(999, 1000)),
            (F(3, 2), F(1, 4)), (F(1, 1024), F(512)),
            (F(512), F(1, 1024)), (F(1, 2**20), F(1, 2**20)),
            (F(1), F(1, 2**160)), (F(17, 13), F(7, 11)),
        ]
        for index, (lam, t) in enumerate(cases):
            actual = module.kernels(lam, t, budget)
            reference = exact_kernels(lam, t)
            checks = {
                key: actual[key][0] <= reference[key][0] <= reference[key][1] <= actual[key][1]
                for key in actual
            }
            checks["Q192_endpoints"] = all(
                (q * module.Q192).denominator == 1
                for interval in actual.values() for q in interval)
            row("kernels_" + str(index), checks, lambda_=lam, t=t,
                actual=actual, reference={k: saved_reference(v)
                                          for k, v in reference.items()})

        nonlinear_cases = [
            (F(1, 2), F(1), F(0), F(0), F(3, 4), F(0), F(3, 4)),
            (F(3, 2), F(1, 4), F(1, 100), F(1, 50), F(1, 2), F(1, 10), F(2, 5)),
            (F(3, 4), F(2), F(-1, 50), F(3, 100), F(9, 10), F(1, 5), F(9, 10)),
            (F(1), F(2), F(0), F(0), F(1, 2), F(1, 10), F(3, 10)),
        ]
        for index, (pr, pw, dr, dw, width, alpha, beta) in enumerate(nonlinear_cases):
            r0, w0 = pr + dr, pw + dw
            bound = module.error_bounds(
                F(1), width, incoming=(abs(dr), abs(dw)),
                residual=(abs(1 - pr), abs(-pw + 2 * pr * pr)),
                true_R_bound=max(F(1), r0), readout=(alpha, beta),
                budget=budget)
            end, _ = true_nonlinear(r0, w0, width)
            _, left = true_nonlinear(r0, w0, alpha)
            _, right = true_nonlinear(r0, w0, beta)
            errors = tuple(sub(end[j], point((pr, pw)[j])) for j in range(2))
            integrals = tuple(
                sub(sub(right[j], left[j]), point((pr, pw)[j] * (beta - alpha)))
                for j in range(2))
            row("nonlinear_" + str(index), {
                "R_endpoint": abs_upper(errors[0]) <= bound["endpoint_upper"][0],
                "W_endpoint": abs_upper(errors[1]) <= bound["endpoint_upper"][1],
                "R_partial_readout": abs_upper(integrals[0]) <= bound["integral_upper"][0],
                "W_partial_readout": abs_upper(integrals[1]) <= bound["integral_upper"][1],
            }, polynomial=(pr, pw), exact_initial=(r0, w0),
                width=width, readout=(alpha, beta),
                endpoint_error_reference=tuple(map(saved_reference, errors)),
                integral_error_reference=tuple(map(saved_reference, integrals)),
                endpoint_upper=bound["endpoint_upper"],
                integral_upper=bound["integral_upper"],
                K=bound["K"], whole_R_error_upper=bound["whole_R_error_upper"])
        none = module.error_bounds(
            1, F(1, 2), incoming=(0, 0), residual=(0, 0),
            true_R_bound=1, budget=budget)
        empty = module.error_bounds(
            1, F(1, 2), incoming=(1, 2), residual=(3, 4),
            true_R_bound=1, readout=(F(1, 4), F(1, 4)), budget=budget)
        row("readout_contract", {
            "unrequested_is_None": none["integral_upper"] is None,
            "empty_is_exact_zero": empty["integral_upper"] == (F(0), F(0)),
        })

        c0, rho, beta, a, diffusion = F(-1, 2), F(1, 200), F(99, 200), F(17, 20), F(8, 25)
        u = -c0
        mc = tuple(a * rho**k / u**(k + 1) for k in range(7))
        vc = tuple((k + 1) * (k + 2) * diffusion * a * rho**k / u**(k + 3)
                   for k in range(7))
        queries = [(d, False, None) for d in (-rho, -rho/2, F(0), rho/2, rho)]
        queries.append((rho / 3, True, None))
        for fmt, target in (("<f", F(-251, 500)), ("<d", F(-249, 500))):
            encoded = struct.pack(fmt, float(target))
            value = struct.unpack(fmt, encoded)[0]
            queries.append((F.from_float(value) - c0, False,
                            {"format": fmt, "hex": encoded.hex(),
                             "actual_c": F.from_float(value)}))
        for index, (d, perturbed, encoding) in enumerate(queries):
            em, ev = (F(1, 10**20), F(1, 10**18)) if perturbed else (F(0), F(0))
            fm = tuple(F(k + 1, 10**22) if perturbed else F(0) for k in range(7))
            fv = tuple(F(k + 1, 10**20) if perturbed else F(0) for k in range(7))
            mn = tuple(mc[k] + (-1)**k * (em/7 + fm[k]) for k in range(7))
            vn = tuple(vc[k] - (-1)**k * (ev/7 + fv[k]) for k in range(7))
            q = module.query_moments(
                mn, vn, numeric_l1=(em, ev), field_coeff_error=(fm, fv),
                d=d, rho=rho, beta=beta, a=a, D=diffusion, budget=budget)
            truth = {"m": a/(u-d), "v": 2*diffusion*a/(u-d)**3,
                     "C": 2*diffusion/(a*(u-d))}
            direction = all(
                (iv[1] == 0 if d < 0 else iv[0] == 0)
                for iv in q["signed_remainder"].values())
            if d == 0:
                direction = all(iv == (F(0), F(0))
                                for iv in q["signed_remainder"].values())
            once = q["numeric_l1"] == (
                F(math.ceil(em * module.Q192), module.Q192),
                F(math.ceil(ev * module.Q192), module.Q192))
            checks = {key: q[key][0] <= value <= q[key][1]
                      for key, value in truth.items()}
            checks.update({"signed_remainder": direction, "joint_L1_once": once})
            row("constant_drift_query_" + str(index), checks,
                d=d, perturbed=perturbed, encoding=encoding,
                m_nominal=mn, v_nominal=vn, truth=truth, result=q)

        zero_errors = ((F(0),) * 7, (F(0),) * 7)
        query_args = dict(numeric_l1=(0, 0), field_coeff_error=zero_errors,
                          d=F(0), rho=rho, beta=beta, a=a, D=diffusion,
                          budget=budget)
        rejects = [
            ("zero_lambda", lambda: module.kernels(0, F(1, 2), budget)),
            ("negative_time", lambda: module.kernels(1, -1, budget)),
            ("lambda_width_boundary", lambda: module.kernels(1, 1, budget)),
            ("boolean_scalar", lambda: module.kernels(True, 0, budget)),
            ("float_scalar", lambda: module.kernels(1.0, F(1, 2), budget)),
            ("negative_error", lambda: module.error_bounds(
                1, F(1, 2), incoming=(-1, 0), residual=(0, 0),
                true_R_bound=1, budget=budget)),
            ("outside_readout", lambda: module.error_bounds(
                1, F(1, 2), incoming=(0, 0), residual=(0, 0),
                true_R_bound=1, readout=(0, 1), budget=budget)),
            ("outside_parameter_domain", lambda: module.query_moments(
                mc, vc, **{**query_args, "d": 2 * rho})),
            ("boolean_coefficient", lambda: module.query_moments(
                (True,) + mc[1:], vc, **query_args)),
            ("float_displacement", lambda: module.query_moments(
                mc, vc, **{**query_args, "d": 0.001})),
            ("negative_variance", lambda: module.query_moments(
                mc, tuple(-x for x in vc), **query_args)),
        ]
        for name, operation in rejects:
            caught = None
            try:
                operation()
            except (TypeError, ValueError) as exc:
                caught = type(exc).__name__
            row("reject_" + name, {"explicit_domain_rejection": caught is not None},
                exception_type=caught)

        blocked = []

        class RejectBudget:
            def tick(self, key, amount=1):
                blocked.append(key)
                raise RuntimeError("budget-stop")

        stop = RejectBudget()
        attempts = (
            lambda: module.kernels(object(), object(), stop),
            lambda: module.error_bounds(
                object(), object(), incoming=None, residual=None,
                true_R_bound=None, budget=stop),
            lambda: module.query_moments(
                None, None, numeric_l1=None, field_coeff_error=None,
                d=None, rho=None, beta=None, a=None, D=None, budget=stop),
        )
        for operation in attempts:
            try:
                operation()
            except RuntimeError as exc:
                if str(exc) != "budget-stop":
                    raise
            else:
                raise AssertionError("entry budget was not enforced")
        row("entry_budget_first", {
            "before_scalar_conversion": blocked == [
                "kernel_calls", "error_bound_calls", "moment_query_calls"],
        }, actual_attempts=blocked)
        row("source_postflight", {
            "module_exact": hashlib.sha256(SOURCE.read_bytes()).hexdigest() == EXPECTED_SOURCE,
            "checker_exact": hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == self_sha,
        })
        if len(record["rows"]) != 35:
            raise AssertionError("frozen validation group count")
        record["accepted"] = True
        record["status"] = "completed"
    except BaseException as exc:
        record["status"] = "failed"
        record["error"] = repr(exc)
    record["budget_counts"] = budget.counts
    record["reference_exponential_terms"] = REFERENCE_TERMS
    record["groups_completed"] = len(record["rows"])
    record["checks_passed"] = sum(sum(bool(v) for v in r["checks"].values())
                                  for r in record["rows"])
    record["checks_total"] = sum(len(r["checks"]) for r in record["rows"])
    record["seconds_before_result_write"] = time.monotonic() - STARTED
    record["peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    receipt = write_json("RESULTS.json", record)
    receipt["status"] = record["status"]
    receipt["accepted"] = record["accepted"]
    receipt["execution_id"] = record["execution_id"]
    receipt["seconds_through_result_write"] = time.monotonic() - STARTED
    write_json("RESULT_RECEIPT.json", receipt)
    print(json.dumps(receipt), flush=True)
    return 0 if record["accepted"] else 2


if __name__ == "__main__":
    raise SystemExit(run())

