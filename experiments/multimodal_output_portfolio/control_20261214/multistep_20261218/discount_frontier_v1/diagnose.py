"""Post-observation diagnosis of a fixed finite generation catalogue."""
import argparse
from datetime import datetime, timezone
from decimal import Decimal, localcontext
import gzip
import hashlib
import json
import math
from pathlib import Path
import sys
import traceback

import thresholds

METHODS = {"finish0": 2, "finish1": 4, "finish7": 16, "uniform8_euler": 16, "uniform4_heun": 16}
KAPPA = math.log(2) / 32
PRICE = 1 / 256
TOL = 2e-12


def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(("blob " + str(len(raw)) + "\0").encode() + raw).hexdigest()}


def direct_return(q, cost, k, price):
    if not k:
        return q - price * cost
    discount = (-k * cost).exp()
    return discount * q - price * (1 - discount) / k


def exact_threshold(q0, delta, k, price):
    if not k:
        return q0 + price * delta
    exponent = (k * delta).exp()
    return exponent * q0 + price * (exponent - 1) / k


def exact_crossing(q0, qc, delta, price):
    if not q0 and not price:
        return {"kind": "all_finite_rates" if qc > 0 else "none"}
    if qc <= q0 + price * delta:
        return {"kind": "none"}
    lo = Decimal(0)
    hi = 2 * (qc / q0).ln() / delta if q0 > 0 else 4 * (2 * qc / (price * delta)).ln() / delta
    if exact_threshold(q0, delta, hi, price) <= qc:
        raise ValueError("Analytical reference bracket lost strictness")
    for _ in range(192):
        mid = (lo + hi) / 2
        if exact_threshold(q0, delta, mid, price) < qc:
            lo = mid
        else:
            hi = mid
    return {"kind": "unique_positive", "lower": str(lo), "upper": str(hi),
            "value": str((lo + hi) / 2)}


def ce(values, eta):
    if not eta:
        return sum(values) / len(values)
    return -(sum((-eta * x).exp() for x in values) / len(values)).ln() / eta


def pair_row(kind, name, method, q0, qc, errors):
    cost, delta = METHODS[method], Decimal(METHODS[method] - 2)
    k, price = Decimal.from_float(KAPPA), Decimal.from_float(PRICE)
    target = exact_threshold(q0, delta, k, price)
    direct = direct_return(qc, cost, k, price) - direct_return(q0, 2, k, price)
    factorized = (-k * cost).exp() * (qc - target)
    exponent = (k * delta).exp()
    lam = k * (qc - q0 * exponent) / (exponent - 1)
    fthreshold = thresholds.threshold(float(q0), float(delta), KAPPA, PRICE)
    flambda = thresholds.critical_price(float(q0), float(qc), float(delta), KAPPA)
    cross = exact_crossing(q0, qc, delta, price)
    fcross = thresholds.critical_discount(float(q0), float(qc), float(delta), PRICE)
    values = [abs(direct - factorized), abs(Decimal.from_float(fthreshold) - target),
              abs(Decimal.from_float(flambda) - lam),
              abs(Decimal.from_float(thresholds.returned(float(qc), cost, KAPPA, PRICE)
                                     - thresholds.returned(float(q0), 2, KAPPA, PRICE)) - direct)]
    if cross["kind"] != fcross["kind"]:
        raise ValueError("Critical-discount classification differs")
    if cross["kind"] == "unique_positive":
        values.append(abs(Decimal.from_float(fcross["value"]) - Decimal(cross["value"])))
    errors.extend(float(x) for x in values)
    return {"kind": kind, "id": name, "method": method, "q0": str(q0), "qc": str(qc),
            "total_batch_nfe": cost, "delta_batch_nfe": int(delta),
            "quality_gain": str(qc - q0), "required_quality": str(target),
            "quality_margin": str(qc - target), "return_margin": str(direct),
            "nonnegative_price_can_strictly_favor_continuation": lam > 0,
            "critical_price": str(lam), "critical_discount": cross,
            "float_critical_discount": fcross, "max_absolute_error": float(max(values)),
            "passed": max(values) <= Decimal(str(TOL))}


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    protocol = json.loads(Path(__file__).with_name("PROTOCOL.json").read_text())
    args.output.mkdir(exist_ok=False)
    write_new(args.output / "ATTEMPT.json", {"started_utc": datetime.now(timezone.utc).isoformat(),
              "post_observation": True, "new_model_calls": 0, "fit_calls": 0})
    rows, errors, inputs, fatal = [], [], {}, None
    try:
        data = {}
        for name, binding in protocol["input_files"].items():
            raw = (args.input_dir / name).read_bytes()
            if ident(raw) != binding["compressed"]:
                raise ValueError("Compressed original input differs: " + name)
            decoded = gzip.decompress(raw)
            if ident(decoded) != binding["decoded"]:
                raise ValueError("Original decoded input differs: " + name)
            inputs[name] = {"compressed": ident(raw), "decoded": ident(decoded)}
            data[name] = json.loads(decoded)
        metrics, evaluation = data["BATCH_METRICS.json.gz"], data["POLICY_EVALUATION.json.gz"]
        quality = {(r["path_id"], r["method"]): Decimal(r["exact_batch_quality"]) for r in metrics}
        cohorts = sorted({key[0] for key in quality})
        if len(metrics) != 60 or len(quality) != 60 or len(cohorts) != 12:
            raise ValueError("Expected the complete twelve-by-five catalogue")
        if set(quality) != {(p, m) for p in cohorts for m in METHODS}:
            raise ValueError("Quality catalogue is incomplete")
        if not all(0 <= x <= 1 for x in quality.values()):
            raise ValueError("Quality outside the proved interval")
        metadata = {}
        for row in evaluation["rows"]:
            meta = row["group"], row["seed"]
            if row["path_id"] in metadata and metadata[row["path_id"]] != meta:
                raise ValueError("Inconsistent cohort metadata")
            metadata[row["path_id"]] = meta
        groups = {g: sorted(p for p, v in metadata.items() if v[0] == g) for g in {v[0] for v in metadata.values()}}
        if set(metadata) != set(cohorts) or len(groups) != 4 or any(len(p) != 3 for p in groups.values()):
            raise ValueError("Expected four groups with three noise seeds")
        with localcontext() as ctx:
            ctx.prec = 70
            for p in cohorts:
                for method in list(METHODS)[1:]:
                    rows.append(pair_row("paired_candidate", p, method, quality[p, "finish0"], quality[p, method], errors))
            for group, paths in sorted(groups.items()):
                for method in list(METHODS)[1:]:
                    q0 = sum(quality[p, "finish0"] for p in paths) / 3
                    qc = sum(quality[p, method] for p in paths) / 3
                    rows.append(pair_row("risk_neutral_group", group, method, q0, qc, errors))
            k, price = Decimal.from_float(KAPPA), Decimal.from_float(PRICE)
            for cell in evaluation["cells"]:
                paths = cell["path_ids"]
                eta = Decimal.from_float(float(cell["eta0"]))
                allowed = {m for m, c in METHODS.items() if c <= cell["budget"]}
                if set(cell["constant_ce"]) != allowed or sorted(paths) != groups[cell["group"]]:
                    raise ValueError("Cell methods or group paths differ")
                candidates, cell_errors, scaling_errors = {}, [], []
                for method in sorted(allowed):
                    c = METHODS[method]
                    qs = [quality[p, method] for p in paths]
                    rs = [direct_return(q, c, k, price) for q in qs]
                    val = ce(rs, eta)
                    d = (-k * c).exp()
                    shifted = direct_return(Decimal(0), c, k, price) + d * ce(qs, eta * d)
                    candidates[method] = str(val)
                    cell_errors.append(abs(val - Decimal.from_float(cell["constant_ce"][method])))
                    scaling_errors.append(abs(val - shifted))
                zero = Decimal(candidates["finish0"])
                hindsights = [max(direct_return(quality[p, m], METHODS[m], k, price) for m in allowed) for p in paths]
                empirical_hindsight = ce(hindsights, eta)
                vals = cell_errors + scaling_errors + [abs(zero - Decimal.from_float(cell["policy_ce"])),
                    abs(empirical_hindsight - Decimal.from_float(cell["all_measured_hindsight_ce"]))]
                errors.extend(float(x) for x in vals)
                rows.append({"kind": "risk_clock_cell", "group": cell["group"], "budget": cell["budget"],
                    "eta0": cell["eta0"], "paths": paths, "constant_ce": candidates,
                    "frozen_policy_ce": str(zero), "finite_catalogue_hindsight_ce": str(empirical_hindsight),
                    "all_continuations_pointwise_dominated": all(
                        direct_return(quality[p, m], METHODS[m], k, price) <= direct_return(quality[p, "finish0"], 2, k, price)
                        for p in paths for m in allowed),
                    "max_absolute_error": float(max(vals)), "passed": max(vals) <= Decimal(str(TOL))})
            edges = [
                ("zero_discount", "0.5", "0.7", "0.01", "0", 14),
                ("free_positive_quality", "0", "0.2", "0", "0.1", 2),
                ("free_zero_quality", "0", "0", "0", "0.1", 2),
                ("free_negative_quality", "0", "-0.1", "0", "0.1", 2),
                ("zero_discount_tie", "0.5", "0.625", "0.0625", "0", 2),
                ("positive_quality_free_cost", "0.5", "0.75", "0", "0.1", 2),
                ("zero_initial_quality_positive_price", "0", "0.5", "0.0625", "0.1", 2),
                ("negative_critical_price", "0.5", "0.4", "0.0625", "0.1", 2)]
            for name, q0s, qcs, ps, ks, delta in edges:
                q0, qc, price0, k0 = map(Decimal, (q0s, qcs, ps, ks))
                ref = exact_threshold(q0, Decimal(delta), k0, price0)
                got = thresholds.threshold(float(q0), delta, float(k0), float(price0))
                cross = exact_crossing(q0, qc, Decimal(delta), price0)
                fcross = thresholds.critical_discount(float(q0), float(qc), delta, float(price0))
                err = abs(ref - Decimal.from_float(got))
                errors.append(float(err))
                rows.append({"kind": "edge", "id": name, "reference_threshold": str(ref),
                    "reference_crossing": cross, "float_crossing": fcross,
                    "max_absolute_error": float(err), "passed": err <= Decimal(str(TOL)) and cross["kind"] == fcross["kind"]})
        if len(rows) != protocol["expected_rows"] or len(evaluation["cells"]) != 48:
            raise ValueError("Unexpected diagnostic count")
    except BaseException:
        fatal = traceback.format_exc()
    with (args.output / "CASES.jsonl").open("x") as stream:
        for row in rows:
            stream.write(json.dumps(row, allow_nan=False) + "\n")
    kinds = {kind: sum(row["kind"] == kind for row in rows) for kind in sorted({r["kind"] for r in rows})}
    pairs = [r for r in rows if r["kind"] == "paired_candidate"]
    result = {"schema": "fixed-discount-frontier-diagnosis-v1", "complete": fatal is None and all(r["passed"] for r in rows),
        "fatal": fatal, "cases": len(rows), "counts": kinds, "failures": [r for r in rows if not r["passed"]],
        "maximum_absolute_error": max(errors, default=0), "tolerance": TOL,
        "paired_quality_improvements": sum(Decimal(r["quality_gain"]) > 0 for r in pairs),
        "paired_return_improvements": sum(Decimal(r["return_margin"]) > 0 for r in pairs),
        "paired_return_ties": sum(Decimal(r["return_margin"]) == 0 for r in pairs),
        "all_paired_candidates_dominated": len(pairs) == 48 and all(Decimal(r["return_margin"]) <= 0 for r in pairs),
        "inputs": inputs, "new_model_calls": 0, "fit_calls": 0, "new_metric_computations_from_images": 0,
        "post_observation_diagnostic": True, "hyperparameters_changed": False,
        "whole_source_acquisition_batch_nfe": 624, "sample_nfe": 4992, "acquisition_refund": False,
        "scope": "One new batch of eight images, three paired noise seeds, four posterior/context groups. Critical values explain the frozen objective and do not select a replacement preference or claim iid generalization."}
    write_new(args.output / "RESULT.json", result)
    print(json.dumps({k: result[k] for k in ("complete", "cases", "counts", "maximum_absolute_error", "paired_quality_improvements", "paired_return_improvements", "fatal")}), flush=True)
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    sys.exit(main())
