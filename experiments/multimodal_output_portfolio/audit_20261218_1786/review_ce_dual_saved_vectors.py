"""Read immutable CE outputs and independently evaluate saved vectors; never fit."""
import argparse
from collections import Counter
from decimal import Decimal, localcontext
import hashlib
import json
import math
from pathlib import Path
import struct
import time


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_bound(root, manifest, name):
    raw = (root / name).read_bytes()
    expected = manifest["files"][name]
    assert len(raw) == expected["bytes"], name
    assert digest(raw) == expected["sha256"], name
    return json.loads(raw)


def vector(record, width):
    values = record["values"]
    assert len(values) == width
    assert all(isinstance(x, (int, float)) and math.isfinite(x) for x in values)
    values = [float(x) for x in values]
    assert [x.hex() for x in values] == record["hex"]
    assert b"".join(struct.pack(">d", x) for x in values).hex() == record["ieee754_binary64_big_endian_hex"]
    return values


def close_decimal(actual, reference):
    expected = Decimal(reference)
    difference = abs(actual - expected)
    assert difference <= Decimal("1e-70") * max(Decimal(1), abs(expected))
    return difference


def evaluate_saved(case, fit, reference):
    """Independent Decimal arithmetic on exact stored binary64 inputs."""
    with localcontext() as ctx:
        ctx.prec = 100
        dec = Decimal.from_float
        n, d = case["n"], case["d"]
        x = [[dec(v) for v in row] for row in case["X"]]
        y, p = [dec(v) for v in case["y"]], [dec(v) for v in case["p"]]
        theta = [dec(v) for v in vector(fit["theta"], d)]
        dual_v = [dec(v) for v in vector(fit["v"], n)]
        eta, lam = dec(float(case["eta"])), dec(float(case["lambda"]))
        residual = [sum(row[j] * theta[j] for j in range(d)) - y[i]
                    for i, row in enumerate(x)]
        exponential = [(eta * r).exp() for r in residual]
        primal = sum((e - 1 - eta * r) / eta**2
                     for e, r in zip(exponential, residual)) / n
        primal += lam * sum((theta[j] - p[j])**2 for j in range(d)) / 2
        gradient = [sum(x[i][j] * (exponential[i] - 1) / eta for i in range(n)) / n
                    + lam * (theta[j] - p[j]) for j in range(d)]
        gradient_norm = sum(v * v for v in gradient).sqrt()
        assert gradient_norm <= Decimal("2e-7")
        conjugate = []
        for v in dual_v:
            u = 1 + eta * v
            assert u >= 0
            conjugate.append((u * u.ln() - eta * v) / eta**2 if u else 1 / eta**2)
        prior_residual = [sum(row[j] * p[j] for j in range(d)) - y[i]
                          for i, row in enumerate(x)]
        xtv = [sum(x[i][j] * dual_v[i] for i in range(n)) for j in range(d)]
        dual = sum(dual_v[i] * prior_residual[i] - conjugate[i] for i in range(n)) / n
        dual -= sum(v * v for v in xtv) / (2 * lam * n**2)
        gap = primal - dual
        assert gap >= 0
        scalars = {
            "primal_objective": primal, "dual_objective": dual,
            "primal_minus_dual_gap": gap, "gradient_l2": gradient_norm,
            "conditional_distance_from_gradient": gradient_norm / lam,
            "conditional_distance_from_gap": (2 * gap / lam).sqrt(),
        }
        # An 80-digit gap subtracts two objectives. Taking its square root
        # amplifies that absolute gap error near a stationary point; preserve
        # the primary tolerance and propagate this existing discrepancy.
        discrepancies = [close_decimal(v, reference[k]) for k, v in scalars.items()
                         if k != "conditional_distance_from_gap"]
        reference_gap = Decimal(reference["primal_minus_dual_gap"])
        assert reference_gap >= 0
        reference_gap_distance = (2 * reference_gap / lam).sqrt()
        close_decimal(reference_gap_distance, reference["conditional_distance_from_gap"])
        actual_gap_distance = scalars["conditional_distance_from_gap"]
        denominator = actual_gap_distance + reference_gap_distance
        propagated = ((2 * abs(gap - reference_gap) / lam) / denominator
                      if denominator else Decimal(0))
        distance_difference = abs(actual_gap_distance - Decimal(reference["conditional_distance_from_gap"]))
        assert distance_difference <= propagated + Decimal("1e-70")
        discrepancies.append(distance_difference)
        assert len(reference["primal_gradient"]) == d
        discrepancies += [close_decimal(v, s) for v, s in zip(gradient, reference["primal_gradient"])]
        assert reference["valid"] and reference["finite"] and reference["dual_feasible"]
        assert reference["gap_nonnegative"] and reference["residual_check"]
        assert reference["precision_decimal_digits"] == 80
        assert reference["optimization_performed"] is False
        assert reference["outward_rounded_interval"] is False
        assert reference["reference_gradient_absolute_error_bound"] is None
        assert abs(Decimal.from_float(fit["objective"]) - primal) < Decimal("1e-12")
        return {**{k: str(v) for k, v in scalars.items()},
                "largest_reference_discrepancy": str(max(discrepancies)),
                "gradient_entries_checked": d,
                "dual_strictly_feasible": all(1 + eta * v > 0 for v in dual_v)}


def inspect(root):
    manifest = json.loads((root / "ARTIFACT_MANIFEST.json").read_text())
    status = read_bound(root, manifest, "RUN_STATUS.json")
    inputs = read_bound(root, manifest, "science/results_v1/inputs.json")
    result = read_bound(root, manifest, "science/results_v1/results.json")
    assert status["source_commit"] == "cbbf94e6bba3c47519a57044092e7d4fee0e388a"
    assert status["result_sha256"] == manifest["files"]["science/results_v1/results.json"]["sha256"]
    assert result["inputs_sha256"] == manifest["files"]["science/results_v1/inputs.json"]["sha256"]
    assert status["scientific_dispatches"] == 1 and status["scientific_retries"] == 0
    assert status["child_exit_code"] == 0 and status["abort"] is None and status["fatal"] is None
    assert result["abort"] is None
    cases = {}
    for raw in inputs:
        n, d, eta = raw["n"], raw["d"], raw["eta"]
        assert n in (1, 8, 64) and d == 65 and eta in (0.5, 1.0) and raw["lambda"] == 0.25
        assert raw["id"] == f"n{n}_eta{eta:g}"
        assert raw["id"] not in cases and len(raw["X"]) == n
        x = [vector(row, d) for row in raw["X"]]
        y, p = vector(raw["y"], n), vector(raw["p"], d)
        assert x == [[(((i + 1) * (j + 3) + i * i + 3 * j * j) % 127 - 63) / 128
                      for j in range(64)] + [1.0] for i in range(n)]
        assert y == [((7 * i + 2) % 19 - 9) / 8 for i in range(n)]
        assert p == [((5 * j + 3) % 17 - 8) / 256 for j in range(65)]
        cases[raw["id"]] = {**raw, "X": x, "y": y, "p": p}
    assert len(cases) == 6
    fits = result["fits"]
    methods = ("gradient", "primal_dense", "primal_woodbury", "dual")
    expected = {(case, method, repeat) for case in cases for method in methods for repeat in range(11)}
    identities = [(f["case"], f["method"], f["repeat"]) for f in fits]
    assert len(fits) == len(expected) == 264 and set(identities) == expected
    assert all(v == 1 for v in Counter(identities).values())
    starts = [(f["case"], f["method"], f["repeat"]) for f in result["attempt_starts"]]
    assert starts == identities
    representatives, repeats = {}, Counter()
    for f in fits:
        c = cases[f["case"]]
        vector(f["theta"], c["d"])
        vector(f["v"], c["n"])
        assert f["status"] == "converged" and f["validated"] and f["error"] is None
        assert 0 <= f["gradient_l2"] <= 1e-8
        assert f["gram_prepared_inside_fit"] == (f["method"] in ("dual", "primal_woodbury"))
        bits = [f[k]["ieee754_binary64_big_endian_hex"] for k in ("theta", "v")]
        reference_id = digest(json.dumps([f["case"], bits]).encode())
        assert reference_id == f["reference_id"]
        representatives.setdefault(reference_id, f)
        repeats[reference_id] += 1
    assert set(representatives) == set(result["references"])
    assert len(representatives) == 24 and set(repeats.values()) == {11}
    evaluations = {}
    for key, f in representatives.items():
        evaluations[key] = {"case": f["case"], "method": f["method"],
                            "identical_parameter_repetitions": repeats[key],
                            **evaluate_saved(cases[f["case"]], f, result["references"][key])}
    return {
        "schema": "hepta.ce-saved-vector-independent-evaluation.v1",
        "source_commit": status["source_commit"],
        "read_files": {name: manifest["files"][name] for name in
                       ("RUN_STATUS.json", "science/results_v1/inputs.json", "science/results_v1/results.json")},
        "fit_identities_verified": 264, "unique_saved_vector_pairs": 24,
        "decimal_precision": 100, "reference_precision": 80,
        "primary_reference_comparison_tolerance": "1e-70 * max(1,abs(reference))",
        "sqrt_gap_distance_comparison": "Verify the reference square root at primary tolerance, then propagate the observed gap discrepancy by the difference-of-squares identity.",
        "evaluations": evaluations,
        "maximum_saved_gradient_l2": str(max(Decimal(e["gradient_l2"]) for e in evaluations.values())),
        "minimum_saved_primal_dual_gap": str(min(Decimal(e["primal_minus_dual_gap"]) for e in evaluations.values())),
        "maximum_reference_discrepancy": str(max(Decimal(e["largest_reference_discrepancy"]) for e in evaluations.values())),
        "full_archive_transport_verified_by_this_reader": False,
        "attempts_jsonl_read_by_this_reader": False,
        "scientific_fit_or_sampling_performed": False,
        "candidate_vectors_modified": False,
        "project_optimizer_imported": False,
        "strict_interval_proof": False,
        "scope": "Numerical consistency of exact saved binary64 points; separate archive/trace review is required.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    assert not args.output.exists(), "create-only review output"
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    try:
        result = inspect(args.input)
        result["passed"] = True
    except Exception as exc:
        result = {"passed": False, "error": f"{type(exc).__name__}: {exc}",
                  "scientific_fit_or_sampling_performed": False}
    result["reader_sha256"] = digest(Path(__file__).read_bytes())
    result["reader_wall_seconds"] = time.perf_counter() - started_wall
    result["reader_process_cpu_seconds"] = time.process_time() - started_cpu
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({k: v for k, v in result.items() if k not in ("evaluations", "read_files")}))
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
