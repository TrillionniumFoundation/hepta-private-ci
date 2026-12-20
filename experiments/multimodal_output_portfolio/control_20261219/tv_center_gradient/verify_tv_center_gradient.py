"""Frozen exact/LP/finite-difference checks; execute only after publication."""

import argparse
from datetime import datetime, timezone
from decimal import Decimal, localcontext
from fractions import Fraction
import gzip
import hashlib
import importlib.metadata
import itertools
import json
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback


ROOT = Path(__file__).resolve().parent
SOURCES = ["tv_center_gradient.py", "verify_tv_center_gradient.py", "PROTOCOL.json", "THEORY_ZH.md"]


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(data):
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str) + "\n").encode()


def persist_index(path, attempts):
    temporary = path.with_suffix(".json.tmp")
    temporary.write_bytes(encoded({"schema": "hepta.research.tv-center-gradient.attempts.v1", "attempts": attempts}))
    temporary.replace(path)


def softmax(z, precision):
    with localcontext() as context:
        context.prec = precision
        weights = tuple(Fraction((Decimal(x.numerator) / Decimal(x.denominator)).exp()) for x in z)
    total = sum(weights)
    return tuple(x / total for x in weights)


def lp_pair(row, values, expected, spec):
    """Construct primal and explicit dual independently of the threshold code."""
    import numpy as np
    from scipy.optimize import linprog

    ids = row.allowed
    p, v = np.array([float(row.nominal[i]) for i in ids]), np.array([float(values[i]) for i in ids])
    n, delta = len(ids), float(row.radius)
    identity, zeros = np.eye(n), np.zeros(n)
    primal_a = np.vstack([np.hstack([identity, -identity]), np.hstack([-identity, -identity]),
                          np.r_[zeros, np.ones(n)]])
    primal_b = np.r_[p, -p, 2 * delta]
    dual_a = np.vstack([np.c_[-np.ones(n), -identity, zeros],
                        np.c_[zeros, identity, -np.ones(n)], np.c_[zeros, -identity, -np.ones(n)]])
    dual_b = np.r_[-v, np.zeros(2 * n)]
    options = {"primal_feasibility_tolerance": spec["feasibility_tolerance"],
               "dual_feasibility_tolerance": spec["feasibility_tolerance"], "time_limit": spec["per_solve_seconds"]}
    primal = linprog(np.r_[-v, zeros], A_ub=primal_a, b_ub=primal_b,
                     A_eq=[np.r_[np.ones(n), zeros]], b_eq=[1], bounds=(0, None), method=spec["method"], options=options)
    dual = linprog(np.r_[1, p, 2 * delta], A_ub=dual_a, b_ub=dual_b,
                   bounds=[(None, None)] * (n + 1) + [(0, None)], method=spec["method"], options=options)
    record = {"primal_status": int(primal.status), "dual_status": int(dual.status),
              "primal_message": primal.message, "dual_message": dual.message, "allowed": ids}
    if primal.status == dual.status == 0:
        q = [0.0] * len(values)
        r = [0.0] * len(values)
        for k, i in enumerate(ids):
            q[i], r[i] = float(primal.x[k]), float(dual.x[k + 1])
        errors = {"primal_objective": abs(float(-primal.fun) - float(expected)),
                  "dual_objective": abs(float(dual.fun) - float(expected)),
                  "duality_gap": abs(float(primal.fun + dual.fun)),
                  "primal_feasibility": max(0.0, float(max(primal_a @ primal.x - primal_b)),
                                            abs(float(sum(primal.x[:n]) - 1)), float(-min(primal.x))),
                  "dual_feasibility": max(0.0, float(max(dual_a @ dual.x - dual_b)), float(-dual.x[-1]))}
        record.update(q=q, r=r, nu=float(dual.x[0]), lam=float(dual.x[-1]), errors=errors,
                      primal_vector=primal.x.tolist(), dual_vector=dual.x.tolist(), maximum_error=max(errors.values()))
    return record


def run_smooth(protocol, output, modules, started):
    TVRow, extreme, upper_certificate, strict_gradient = modules
    spec, lp_spec = protocol["cases"], protocol["lp"]
    h, dimension = Fraction(spec["central_step"]), spec["dimension"]
    cases = output["smooth_cases"] = []
    for permutation_index, permutation in enumerate(itertools.permutations(map(Fraction, spec["values"]))):
        for objective_index, objective in enumerate(spec["objectives"]):
            if time.perf_counter() - started > protocol["work_limit_seconds"]:
                raise TimeoutError("Frozen wall-time budget exhausted at a case boundary")
            case_id, u = 2 * permutation_index + objective_index, tuple(permutation)
            z = tuple(Fraction((7 * case_id + 5 * i) % 13 - 6, 8) for i in range(dimension))
            p, sign = softmax(z, spec["softmax_decimal_precision"]), 1 if objective == "max" else -1
            v = tuple(sign * x for x in u)
            order = sorted(range(dimension), key=lambda i: v[i])
            k = 1 + case_id % 2
            delta = sum(p[i] for i in order[:k]) + Fraction(case_id % 3 + 1, 4) * p[order[k]]
            row = TVRow(p, tuple(range(dimension)), delta)
            record = {"case_id": case_id, "objective": objective, "z": z, "p": p, "u": u, "delta": delta,
                      "finite_differences": [], "supporting_inequalities": []}
            cases.append(record)
            gradient = strict_gradient(row, u, objective)
            certificate = gradient["certificate"]
            reference, reference_q = extreme(row, u, objective)
            record.update(value=gradient["value"], q=certificate.q, r=certificate.r, nu=certificate.nu,
                          lam=certificate.lam, threshold=certificate.threshold, reference_value=reference, reference_q=reference_q)
            assert gradient["value"] == reference and certificate.q == reference_q
            assert sum(gradient["logits"]) == 0
            assert certificate.value == certificate.nu + sum(a * b for a, b in zip(p, certificate.r)) + 2 * delta * certificate.lam
            analytic = (*gradient["logits"], *gradient["values"], gradient["radius"])
            for axis in range(2 * dimension + 1):
                values = []
                for direction in (-1, 1):
                    next_z, next_u, next_delta = list(z), list(u), delta
                    if axis < dimension:
                        next_z[axis] += direction * h
                    elif axis < 2 * dimension:
                        next_u[axis - dimension] += direction * h
                    else:
                        next_delta += direction * h
                    next_p = softmax(next_z, spec["softmax_decimal_precision"])
                    next_row = TVRow(next_p, row.allowed, next_delta)
                    assert upper_certificate(next_row, tuple(sign * x for x in next_u)).strict_transfer_face
                    values.append(extreme(next_row, next_u, objective)[0])
                difference = (values[1] - values[0]) / (2 * h)
                error = float(abs(difference - analytic[axis]))
                record["finite_differences"].append({"axis": axis, "minus_value": values[0], "plus_value": values[1],
                                                     "analytic": analytic[axis], "difference": difference, "error": error})
                assert error <= spec["central_difference_tolerance"]
            nominal_mean = sum(a * b for a, b in zip(p, u))
            wrong_nominal = tuple(a * (b - nominal_mean) for a, b in zip(p, u))
            record["negative_controls"] = {"omit_center_max_error": float(max(map(abs, gradient["logits"]))),
                "nominal_expectation_max_error": float(max(abs(a - b) for a, b in zip(wrong_nominal, gradient["logits"]))),
                "omit_radius_error": float(abs(gradient["radius"]))}
            assert min(record["negative_controls"].values()) >= spec["negative_control_minimum_error"]
            record["lp"] = lp_pair(row, v, certificate.value, lp_spec)
            lp = record["lp"]
            assert lp["primal_status"] == lp["dual_status"] == 0 and lp["maximum_error"] <= lp_spec["comparison_tolerance"]
            lp_gradient = (*[sign * p[i] * (lp["r"][i] - sum(float(p[j]) * lp["r"][j] for j in row.allowed))
                             for i in row.allowed], *lp["q"], sign * 2 * lp["lam"])
            record["lp_gradient_max_error"] = max(abs(float(a) - float(b)) for a, b in zip(analytic, lp_gradient))
            assert record["lp_gradient_max_error"] <= lp_spec["comparison_tolerance"]
            for vertex in row.allowed:
                vertex_p = tuple(Fraction(int(i == vertex)) for i in row.allowed)
                for radius in map(Fraction, spec["supergradient_radii"]):
                    truth = extreme(TVRow(vertex_p, row.allowed, radius), v, "max")[0]
                    bound = certificate.value + sum(r * (a - b) for r, a, b in zip(certificate.r, vertex_p, p))
                    bound += 2 * certificate.lam * (radius - delta)
                    record["supporting_inequalities"].append({"vertex": vertex, "radius": radius, "truth": truth, "bound": bound})
                    assert truth <= bound


def run_kinks(protocol, output, modules):
    TVRow, extreme, upper_certificate, strict_gradient = modules
    spec, data = protocol["degenerate_cases"], {}
    output["degenerate"] = data
    h, theta, delta = map(Fraction, (spec["step"], spec["center_kink_theta"], spec["radius"]))
    v, allowed = (Fraction(0), Fraction(1)), (0, 1)
    for name in ("center", "radius"):
        points = []
        for direction in (-1, 0, 1):
            t = theta + direction * h if name == "center" else theta
            d = delta + direction * h if name == "radius" else delta
            value = extreme(TVRow((1 - t, t), allowed, d), v, "max")[0]
            assert value == min(t + d, 1)
            points.append(value)
        slopes = ((points[1] - points[0]) / h, (points[2] - points[1]) / h, (points[2] - points[0]) / (2 * h))
        data[name] = {"values": points, "left_right_central": slopes}
        assert slopes == (1, 0, Fraction(1, 2))
    row = TVRow(tuple(map(Fraction, spec["value_tie_nominal"])), allowed, delta)
    points = [extreme(row, (t, 0), "max")[0] for t in (-h, Fraction(0), h)]
    slopes = ((points[1] - points[0]) / h, (points[2] - points[1]) / h, (points[2] - points[0]) / (2 * h))
    data["value_tie"] = {"values": points, "left_right_central": slopes}
    assert slopes == (Fraction(1, 4), Fraction(3, 4), Fraction(1, 2))
    zero_row = TVRow((1, 0), allowed, delta)
    zero_value, zero_q = extreme(zero_row, v, "max")
    right = (extreme(TVRow((1 - h, h), allowed, delta), v, "max")[0] - zero_value) / h
    data["zero_nominal"] = {"value": zero_value, "q": zero_q, "right_derivative": right}
    assert right == 1 and zero_q == (Fraction(3, 4), Fraction(1, 4))
    data["ordinary_gradient_rejections"] = []
    for name, test_row, test_values in (("center_kink", TVRow((1 - theta, theta), allowed, delta), v),
                                        ("value_tie", row, (0, 0)), ("simplex_boundary", zero_row, v)):
        try:
            strict_gradient(test_row, test_values, "max")
        except ValueError as error:
            data["ordinary_gradient_rejections"].append({"case": name, "reason": str(error)})
        else:
            raise AssertionError("Ordinary-gradient API accepted an uncertified point")
    data["kink_dual_inequalities"] = []
    for lam in map(Fraction, spec["dual_lambdas"]):
        r, nu = (-lam, lam), 1 - lam
        assert nu + (1 - theta) * r[0] + theta * r[1] + 2 * delta * lam == 1
        for t, d in itertools.product(map(Fraction, ("0", "1/2", "3/4", "1")), map(Fraction, ("0", "1/4", "1/2", "1"))):
            truth = extreme(TVRow((1 - t, t), allowed, d), v, "max")[0]
            bound = 1 + 2 * lam * (t - theta + d - delta)
            data["kink_dual_inequalities"].append({"lambda": lam, "theta": t, "radius": d, "truth": truth, "bound": bound})
            assert truth == min(t + d, 1) and truth <= bound
    mask_row, mask_values = TVRow((Fraction(1, 2), 0, Fraction(1, 2)), (0, 2), delta), (0, 100, 1)
    mask_gradient = strict_gradient(mask_row, mask_values, "max")
    data["fixed_mask"] = {"value": mask_gradient["value"], "logits": mask_gradient["logits"], "values_gradient": mask_gradient["values"],
                          "lp": lp_pair(mask_row, mask_values, mask_gradient["value"], protocol["lp"])}
    assert mask_gradient["value"] == Fraction(3, 4) and mask_gradient["logits"][1] == mask_gradient["values"][1] == 0
    assert data["fixed_mask"]["lp"]["primal_status"] == data["fixed_mask"]["lp"]["dual_status"] == 0
    assert data["fixed_mask"]["lp"]["maximum_error"] <= protocol["lp"]["comparison_tolerance"]


def main():
    if not __debug__:
        raise RuntimeError("Run without -O so all frozen assertions execute")
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze-commit", required=True)
    freeze = parser.parse_args().freeze_commit
    if len(freeze) != 40 or any(c not in "0123456789abcdef" for c in freeze):
        raise ValueError("Use the complete published freeze commit")
    repo = Path(subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "--show-toplevel"], text=True).strip())
    protocol = json.loads((ROOT / "PROTOCOL.json").read_text())
    assert protocol["source_files"] == SOURCES
    paths = [ROOT / name for name in SOURCES] + [repo / protocol["dependency"]["path"]]
    hashes = {}
    for path in paths:
        relative, raw = path.relative_to(repo).as_posix(), path.read_bytes()
        assert raw == subprocess.check_output(["git", "-C", str(repo), "show", freeze + ":" + relative])
        hashes[relative] = digest(raw)
    assert hashes[protocol["dependency"]["path"]] == protocol["dependency"]["sha256"]
    index = ROOT / "ATTEMPTS.json"
    attempts = json.loads(index.read_text())["attempts"] if index.exists() else []
    if any(a["status"] == "running" for a in attempts):
        raise ValueError("Recover the previous running attempt before another execution")
    attempt = {"number": len(attempts) + 1, "status": "running", "freeze_commit": freeze, "source_sha256": hashes,
               "started_utc": datetime.now(timezone.utc).isoformat(), "runtime": {"python": platform.python_version(), "platform": platform.platform()}}
    attempts.append(attempt)
    persist_index(index, attempts)
    output, wall, cpu = {"schema": "hepta.research.tv-center-gradient.results.v1"}, time.perf_counter(), time.process_time()
    try:
        sys.path[:0] = [str(ROOT), str((repo / protocol["dependency"]["path"]).parent)]
        from full_alphabet_tv import TVRow, extreme
        from tv_center_gradient import upper_certificate, strict_gradient
        modules = (TVRow, extreme, upper_certificate, strict_gradient)
        attempt["runtime"].update(numpy=importlib.metadata.version("numpy"), scipy=importlib.metadata.version("scipy"))
        run_smooth(protocol, output, modules, wall)
        run_kinks(protocol, output, modules)
        cases = output["smooth_cases"]
        summary = {"smooth_cases": len(cases), "finite_difference_pairs": sum(len(c["finite_differences"]) for c in cases),
                   "strict_supergradient_checks": sum(len(c["supporting_inequalities"]) for c in cases), "lp_solves": 2 * (len(cases) + 1),
                   "kink_supergradient_checks": len(output["degenerate"]["kink_dual_inequalities"]),
                   "maximum_fd_error": max(f["error"] for c in cases for f in c["finite_differences"]),
                   "maximum_lp_error": max([c["lp"]["maximum_error"] for c in cases] + [output["degenerate"]["fixed_mask"]["lp"]["maximum_error"]]),
                   "maximum_lp_gradient_error": max(c["lp_gradient_max_error"] for c in cases),
                   "minimum_negative_control_error": min(e for c in cases for e in c["negative_controls"].values())}
        output["summary"] = summary
        assert (summary["smooth_cases"], summary["finite_difference_pairs"], summary["strict_supergradient_checks"], summary["lp_solves"]) == (
            protocol["cases"]["expected_cases"], protocol["cases"]["expected_finite_difference_pairs"],
            protocol["cases"]["expected_supergradient_checks"], protocol["lp"]["expected_solves"])
        assert hashes == {path.relative_to(repo).as_posix(): digest(path.read_bytes()) for path in paths}
        attempt["status"] = "complete"
    except Exception:
        attempt["status"], output["error"] = "failed", traceback.format_exc()
    attempt.update(wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu)
    output["attempt"] = dict(attempt)
    raw = encoded(output)
    compressed = gzip.compress(raw, compresslevel=9, mtime=0)
    filename = f"attempt_{attempt['number']:03d}.json.gz"
    with (ROOT / filename).open("xb") as stream:
        stream.write(compressed)
    attempt.update(raw_bytes=len(raw), raw_sha256=digest(raw), artifact=filename, artifact_bytes=len(compressed), artifact_sha256=digest(compressed))
    persist_index(index, attempts)
    print(json.dumps({"attempt": attempt, "summary": output.get("summary"), "error": output.get("error")}, ensure_ascii=False))
    if attempt["status"] != "complete":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
