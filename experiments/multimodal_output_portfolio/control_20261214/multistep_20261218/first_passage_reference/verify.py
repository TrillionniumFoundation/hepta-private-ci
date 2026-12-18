"""Bounded, create-only verification; run only after publication of these exact bytes."""
import argparse
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import sys
import time
import traceback
from dataclasses import replace

sys.dont_write_bytecode = True


def run(k, protocol, record):
    import mpmath as mp

    mp.mp.dps = protocol["numerics"]["oracle_decimal_digits"]
    order = protocol["numerics"]["series_order"]
    h = protocol["numerics"]["finite_difference_step"]
    base = k.Params(**protocol["base"])
    v, w = protocol["constant_values"]["hit"], protocol["constant_values"]["timeout"]
    vh, vn = k.Value(v), k.Value(w)
    phi = lambda z: mp.erfc(-z / mp.sqrt(2)) / 2

    def cap(p):
        return min(mp.mpf(p.H) - p.t, (mp.mpf(p.B) - p.e_B - p.k_B) / p.c_B)

    def masses(p, drift=None):
        if cap(p) == 0:
            return mp.mpf(0), mp.mpf(1)
        a, sig, T, mu = mp.mpf(p.b) - p.x, mp.mpf(p.sigma), mp.mpf(cap(p)), mp.mpf(p.mu if drift is None else drift)
        F = phi((mu * T - a) / (sig * mp.sqrt(T))) + mp.exp(2 * mu * a / sig**2) * phi((-mu * T - a) / (sig * mp.sqrt(T)))
        return F, 1 - F

    def root_transform(p, lam):
        a, sig, mu = mp.mpf(p.b) - p.x, mp.mpf(p.sigma), mp.mpf(p.mu)
        rad = mu**2 - 2 * sig**2 * lam
        if rad < 0:
            raise ValueError("real-root oracle is not defined above its threshold")
        drift = mp.sqrt(rad)
        return mp.exp(a * (mu - drift) / sig**2) * masses(p, drift)[0]

    def transform(p, lam, power=0):
        if cap(p) == 0:
            return mp.mpf(0), mp.mpf(0), "zero_cap"
        a, sig, mu, T = mp.mpf(p.b) - p.x, mp.mpf(p.sigma), mp.mpf(p.mu), mp.mpf(cap(p))
        zeta = lam - mu**2 / (2 * sig**2)
        if power == 0 and zeta <= 0:
            return root_transform(p, lam), mp.mpf(0), "real_root"
        if zeta < 0:
            raise ValueError("positive-term moment oracle requires nonnegative zeta")
        beta, C = a**2 / (2 * sig**2), a * mp.exp(a * mu / sig**2) / (sig * mp.sqrt(2 * mp.pi))
        moment = lambda n: beta**(n + power - mp.mpf("0.5")) * mp.gammainc(mp.mpf("0.5") - n - power, beta / T, mp.inf)
        terms = [zeta**n * moment(n) / mp.factorial(n) for n in range(order + 1)]
        if any(q < 0 for q in terms):
            raise ArithmeticError("positive series oracle lost positivity")
        tail = C * moment(0) * mp.exp(zeta * T) * (zeta * T)**(order + 1) / mp.factorial(order + 1)
        return C * mp.fsum(terms), tail, "positive_moment_series"

    def expected_time(p):
        if cap(p) == 0:
            return mp.mpf(0)
        a, sig, mu, T = mp.mpf(p.b) - p.x, mp.mpf(p.sigma), mp.mpf(p.mu), mp.mpf(cap(p))
        F, S = masses(p)
        if mu == 0:
            R = mp.sqrt(2 / mp.pi) * a * mp.sqrt(T) / sig * mp.exp(-a**2 / (2 * sig**2 * T)) - a**2 / sig**2 * F
        else:
            R = a / mu * (phi((mu * T - a) / (sig * mp.sqrt(T))) - mp.exp(2 * mu * a / sig**2) * phi((-mu * T - a) / (sig * mp.sqrt(T))))
        return R + T * S

    def constant(p, hit=v, timeout=w):
        F, S = masses(p)
        rho, lam = mp.mpf(p.rho), mp.mpf(p.rho) * p.c_U
        if rho == 0:
            return (mp.mpf(hit) - p.k_U) * F + mp.mpf(timeout) * S - p.c_U * expected_time(p), F, S, {"method": "zero_risk_closed_moment", "ce_tail_bound": "0"}
        I, tail, method = transform(p, lam)
        A, W = mp.exp(-rho * (mp.mpf(hit) - p.k_U)), mp.exp(-rho * timeout)
        M = A * I + W * mp.exp(lam * cap(p)) * S
        q = -mp.log(M) / rho
        ce_tail = mp.log1p(A * tail / M) / rho
        return q, A * I / M, W * mp.exp(lam * cap(p)) * S / M, {"method": method, "I_tail_bound": str(tail), "ce_tail_bound": str(ce_tail), "reference_ce_80digits": str(q)}

    def compare(name, actual, expected, details=None, gradient=False):
        tol = protocol["numerics"]["gradient_abs_tolerance" if gradient else "value_abs_tolerance"]
        error = abs(float(actual) - float(expected))
        record({"case": name, "actual": float(actual), "expected": float(expected), "absolute_error": error, "tolerance": tol, "passed": math.isfinite(error) and error <= tol, "details": details})

    def fd(p, field, hit=vh, timeout=vn):
        upper = k.evaluate(replace(p, **{field: getattr(p, field) + h}), hit, timeout)["ce"]
        lower = k.evaluate(replace(p, **{field: getattr(p, field) - h}), hit, timeout)["ce"]
        return (upper - lower) / (2 * h)

    for case in protocol["constant_cases"]:
        p = replace(base, **case["change"])
        result, ref = k.evaluate(p, vh, vn), constant(p)
        compare(case["id"], result["ce"], ref[0], {"operator": result, "oracle": ref[3]})
        F, S = masses(p)
        for name, expected in (("hit_mass", F), ("timeout_mass", S), ("hit_bias_gradient", ref[1]), ("timeout_bias_gradient", ref[2])):
            compare(case["id"] + "/" + name, result[name], expected)
        budget = result["budgets"]
        physical_ok = budget["hit_at_cap"] >= p.e_B and budget["timeout"] >= p.e_B + p.k_B and budget["timeout"] - budget["hit_at_cap"] == p.k_B
        compare(case["id"] + "/physical_support", int(physical_ok), 1, budget)

    p = replace(base, c_U=0.2)
    hit, timeout = k.Value(v, time_rate=0.7, budget_rate=0.15), k.Value(w, time_rate=-0.1, budget_rate=0.05)
    intercept = mp.mpf(hit.bias) + mp.mpf(hit.time_rate) * p.t + mp.mpf(hit.budget_rate) * (mp.mpf(p.B) - p.k_B) - p.k_U
    lam = mp.mpf(p.rho) * (mp.mpf(p.c_U) - hit.time_rate + mp.mpf(hit.budget_rate) * p.c_B)
    qn = -mp.mpf(p.c_U) * cap(p) + mp.mpf(timeout.bias) + mp.mpf(timeout.time_rate) * (mp.mpf(p.t) + cap(p)) + mp.mpf(timeout.budget_rate) * (mp.mpf(p.B) - p.c_B * cap(p))
    M = mp.exp(-p.rho * intercept) * transform(p, lam)[0] + mp.exp(-p.rho * qn) * masses(p)[1]
    compare("actual_time_and_budget_continuation", k.evaluate(p, hit, timeout)["ce"], -mp.log(M) / p.rho)

    p = replace(base, c_U=0, k_U=0, delta=0.7, rho=0.6)
    S, discount_value, coefficients = masses(p)[1], mp.mpf(v), [(-mp.mpf(p.rho) * v)**n / mp.factorial(n) for n in range(order + 1)]
    L = lambda n: transform(p, -mp.mpf(n) * p.delta)[0] + mp.exp(-mp.mpf(n) * p.delta * cap(p)) * S
    M = mp.fsum(coefficients[n] * L(n) for n in range(order + 1))
    gH = mp.fsum(coefficients[n] * transform(p, -mp.mpf(n + 1) * p.delta)[0] for n in range(order + 1)) / M
    gN = mp.fsum(coefficients[n] * mp.exp(-mp.mpf(n + 1) * p.delta * cap(p)) * S for n in range(order + 1)) / M
    tail = (p.rho * discount_value)**(order + 1) * L(order + 1) / mp.factorial(order + 1)
    result = k.evaluate(p, k.Value(v), k.Value(v))
    compare("random_duration_discount", result["ce"], -mp.log(M) / p.rho, {"moment_tail_bound": str(tail), "operator": result})
    for field, ref in (("hit_bias_gradient", gH), ("timeout_bias_gradient", gN)):
        compare("discounted/" + field, result[field], ref)
        hp = k.Value(v + h) if field.startswith("hit") else k.Value(v)
        hm = k.Value(v - h) if field.startswith("hit") else k.Value(v)
        npv = k.Value(v + h) if field.startswith("timeout") else k.Value(v)
        nmv = k.Value(v - h) if field.startswith("timeout") else k.Value(v)
        compare("discounted_fd/" + field, (k.evaluate(p, hp, npv)["ce"] - k.evaluate(p, hm, nmv)["ce"]) / (2 * h), ref, gradient=True)
    mean = discount_value * L(1)
    compare("discount_risk_inequalities", int(result["ce"] < float(mean) and mean > discount_value * mp.exp(-p.delta * expected_time(p))), 1)
    compare("cash_shift", k.evaluate(base, k.Value(v + 0.125), k.Value(w + 0.125))["ce"] - k.evaluate(base, vh, vn)["ce"], 0.125)

    for mu in (1, -1):
        p = replace(base, mu=mu)
        a, sig, T, rho, lam = mp.mpf(p.b - p.x), mp.mpf(p.sigma), mp.mpf(cap(p)), mp.mpf(p.rho), mp.mpf(p.rho) * p.c_U
        F, S = masses(p)
        I, I1 = transform(p, lam)[0], transform(p, lam, 1)[0]
        A, W = mp.exp(-rho * (v - p.k_U)), mp.exp(-rho * w)
        M = A * I + W * mp.exp(lam * T) * S
        density = a / (sig * mp.sqrt(2 * mp.pi * T**3)) * mp.exp(-(a - mu * T)**2 / (2 * sig**2 * T))
        dT = -mp.exp(lam * T) * ((A - W) * density + W * lam * S) / (rho * M)
        dF = 2 * a / sig**2 * mp.exp(2 * mu * a / sig**2) * phi((-mu * T - a) / (sig * mp.sqrt(T)))
        dmu = -(A * (a * I - mu * I1) / sig**2 - W * mp.exp(lam * T) * dF) / (rho * M)
        deadline, budget = replace(p, H=p.t + float(cap(p)), B=3.5), replace(p, c_B=1, B=2.25)
        for name, actual, expected in (("deadline", fd(deadline, "H"), dT), ("budget_cap", fd(budget, "B"), dT / budget.c_B), ("inactive_budget", fd(deadline, "B"), 0), ("drift", fd(p, "mu"), dmu)):
            compare(f"critical_{mu}/{name}", actual, expected, gradient=True)
    p = replace(base, mu=0, rho=0, c_U=0.3, H=1.5, B=3.5)
    density = mp.exp(-mp.mpf("0.5")) / mp.sqrt(2 * mp.pi)
    compare("zero_risk_cap_derivative", fd(p, "H"), (v - p.k_U - w) * density - p.c_U * masses(p)[1], gradient=True)
    p = replace(base, x=-1, b=0, mu=0, c_U=0, k_U=0, rho=0.7)
    state_value = k.Value(state_tanh=0.4)
    q = k.evaluate(p, k.Value(), state_value)["ce"]
    eq = k.evaluate(replace(p, rho=0), k.Value(), state_value)["ce"]
    lower = k.evaluate(p, k.Value(), k.Value(state_tanh=0.8))["ce"]
    compare("bounded_timeout_state_order", int(lower <= q <= eq < 0), 1, {"larger_cost_ce": lower, "ce": q, "expectation": eq})
    invalid = [("nonfinite_mu", {"mu": float("nan")}), ("infinite_deadline", {"H": float("inf")}), ("boolean_budget", {"B": True}), ("threshold", {"x": 1}), ("reset_boundary", {"r": 1}), ("diffusion_zero", {"sigma": 0}), ("work_zero", {"c_B": 0}), ("budget", {"B": 1}), ("past_deadline", {"H": 0}), ("numeric_distance", {"b": 100}), ("numeric_risk", {"rho": 100}), ("subnormal_risk", {"rho": 5e-324}), ("tiny_positive_risk", {"rho": 1e-13}), ("floating_reserve", {"B": 1, "c_B": 1, "e_B": 0.1, "k_B": 0.1})]
    invalid += [("negative_" + f, {f: -0.1}) for f in ("t", "c_U", "k_U", "c_B", "k_B", "e_B", "rho", "delta")]
    calls = [(name, lambda change=change: k.evaluate(replace(base, **change), vh, vn)) for name, change in invalid]
    calls += [("value_scale", lambda: k.Value(state_scale=0)), ("nonfinite_value", lambda: k.Value(bias=float("nan"))), ("arbitrary_callback", lambda: k.evaluate(base, lambda *a: 0, vn)), ("supercritical_real_root", lambda: root_transform(base, mp.mpf(1)))]
    for name, call in calls:
        try:
            call()
            record({"case": "reject/" + name, "passed": False, "error": "domain was accepted"})
        except (ValueError, ArithmeticError) as exc:
            record({"case": "reject/" + name, "passed": True, "rejection": str(exc)})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--published-commit", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.published_commit):
        parser.error("a full published commit SHA is required")
    started, cpu = time.perf_counter(), time.process_time()
    args.output.mkdir(parents=False, exist_ok=False)
    source = Path(__file__).resolve().parent
    attempt = {"published_commit": args.published_commit, "python": sys.version, "phase": "preflight_before_science"}
    rows, fatal = [], None
    with (args.output / "CASES.jsonl").open("x") as log:
        def record(row):
            row.update(wall_seconds=time.perf_counter() - started, cpu_seconds=time.process_time() - cpu)
            rows.append(row)
            log.write(json.dumps(row, allow_nan=False) + "\n")
            log.flush()
            os.fsync(log.fileno())
        try:
            protocol = json.loads((source / "PROTOCOL.json").read_text())
            hashes = {name: hashlib.sha256((source / name).read_bytes()).hexdigest() for name in ("kernel.py", "verify.py", "PROTOCOL.json")}
            attempt.update(source_sha256=hashes, packages={name: importlib.metadata.version(name) for name in protocol["packages"]}, resources=protocol["resources"])
            with (args.output / "ATTEMPT.json").open("x") as handle:
                handle.write(json.dumps(attempt, indent=2) + "\n")
            limits = protocol["resources"]
            for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
                os.environ[name] = "1"
            resource.setrlimit(resource.RLIMIT_AS, (limits["address_space_bytes"], limits["address_space_bytes"]))
            resource.setrlimit(resource.RLIMIT_CPU, (limits["cpu_seconds"], limits["cpu_seconds"] + 1))
            def expired(signum, frame):
                raise TimeoutError("registered execution time bound exceeded")
            signal.signal(signal.SIGALRM, expired)
            signal.signal(signal.SIGXCPU, expired)
            signal.alarm(limits["wall_seconds"])
            root = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=source, text=True, timeout=10).strip())
            for name in (*hashes, "../FIRST_PASSAGE_BUDGET_DERIVATION.md"):
                path = (source / name).resolve()
                published = subprocess.check_output(["git", "show", args.published_commit + ":" + path.relative_to(root).as_posix()], cwd=root, timeout=10)
                if published != path.read_bytes():
                    raise ValueError("published source mismatch: " + name)
            if attempt["packages"] != protocol["packages"] or any(hashes[name] != digest for name, digest in protocol["source_sha256"].items()):
                raise ValueError("package/source freeze mismatch")
            if hashlib.sha256((source / protocol["derivation"]["relative_path"]).read_bytes()).hexdigest() != protocol["derivation"]["sha256"]:
                raise ValueError("derivation freeze mismatch")
            import kernel
            run(kernel, protocol, record)
            if len(rows) != protocol["expected_checks"]:
                raise ValueError("pre-registered check count mismatch")
            if hashes != {name: hashlib.sha256((source / name).read_bytes()).hexdigest() for name in hashes}:
                raise ValueError("source changed during attempt")
        except Exception:
            fatal = traceback.format_exc()
        finally:
            signal.alarm(0)
            if not (args.output / "ATTEMPT.json").exists():
                with (args.output / "ATTEMPT.json").open("x") as handle:
                    handle.write(json.dumps(attempt, indent=2) + "\n")
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = {**attempt, "phase": "finished", "passed": fatal is None and bool(rows) and all(row["passed"] for row in rows), "fatal_error": fatal, "case_count": len(rows), "failures": [row["case"] for row in rows if not row["passed"]], "wall_seconds": time.perf_counter() - started, "cpu_seconds": time.process_time() - cpu, "child_cpu_seconds": child.ru_utime + child.ru_stime, "max_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, "cases_sha256": hashlib.sha256((args.output / "CASES.jsonl").read_bytes()).hexdigest()}
    with (args.output / "RESULT.json").open("x") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"passed": result["passed"], "cases": len(rows), "output": str(args.output)}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
