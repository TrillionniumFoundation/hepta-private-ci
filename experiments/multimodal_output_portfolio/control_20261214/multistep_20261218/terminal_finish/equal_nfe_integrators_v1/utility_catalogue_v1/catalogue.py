"""Post-observation empirical utility analysis of independently verified saved outputs."""
import argparse
import csv
from datetime import datetime, timezone
from decimal import Decimal, localcontext
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import time

METHODS = ("uniform7_euler", "uniform8_euler", "uniform4_heun", "prefix7_finish", "uniform25_euler")
COSTS = dict(zip(METHODS, (14, 16, 16, 16, 50), strict=True))
RISKS = (0.0, 2.0, 8.0)
PRICES = (0.0, 0.025, 0.1)
INPUT_SHA256 = "23c5abe38766b5ca2827a7f8c064941a5674cd247cc070bc55e391cca7dc9c14"


def ce(values, eta):
    center = math.fsum(values) / len(values)
    if eta == 0:
        return center
    adjustment = math.fsum(math.expm1(-eta * (x - center)) for x in values) / len(values)
    return center - math.log1p(adjustment) / eta


def decimal_ce(values, eta):
    with localcontext() as ctx:
        ctx.prec = 60
        x = [Decimal.from_float(v) for v in values]
        if eta == 0:
            return float(sum(x) / len(x))
        risk = Decimal.from_float(eta)
        return float(-(sum((-risk * v).exp() for v in x) / len(x)).ln() / risk)


def bundle_optimum(left, right, eta):
    delta = [a-b for a, b in zip(left, right, strict=True)]

    def derivative(weight):
        returns = [weight*a + (1-weight)*b for a, b in zip(left, right, strict=True)]
        center = max(returns)
        masses = [math.exp(-eta*(x-center)) for x in returns]
        return math.fsum(p*d for p, d in zip(masses, delta, strict=True)) / math.fsum(masses)

    d0, d1 = derivative(0.0), derivative(1.0)
    if d0 <= 0:
        weight = 0.0
    elif d1 >= 0:
        weight = 1.0
    else:
        low, high = 0.0, 1.0
        for _ in range(64):
            mid = (low+high)/2
            if derivative(mid) > 0:
                low = mid
            else:
                high = mid
        weight = (low+high)/2
    returns = [weight*a + (1-weight)*b for a, b in zip(left, right, strict=True)]
    return {"weight_euler": weight, "ce": ce(returns, eta), "derivative_zero": d0,
            "derivative_one": d1, "derivative_chosen": derivative(weight),
            "interior": 0 < weight < 1, "joint_path_cost": 32}


def components(row):
    mse, cosine = row["per_image_mse"], row["per_image_cosine"]
    if len(mse) != 8 or len(cosine) != 8 or row["quality"]["requests"] != 8:
        raise ValueError("Whole original batch8 required")
    if any(not math.isfinite(x) or x < 0 for x in mse):
        raise ValueError("Nonnegative finite original MSE required")
    if any(x is None or not math.isfinite(x) or not -1-1e-12 <= x <= 1+1e-12 for x in cosine):
        raise ValueError("All cosine values must be defined")
    return (math.fsum(1/(1+x) for x in mse)/8,
            math.fsum((1+max(-1, min(1, x)))/2 for x in cosine)/8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    sources = {name: hashlib.sha256((here/name).read_bytes()).hexdigest()
               for name in ("catalogue.py", "PROTOCOL.json", "DERIVATION_ZH.md")}
    protocol = json.loads((here/"PROTOCOL.json").read_text())
    if any(sources[name] != value for name, value in protocol["source_sha256"].items()):
        raise ValueError("Frozen analysis source differs")
    raw = args.input.read_bytes()
    if hashlib.sha256(raw).hexdigest() != INPUT_SHA256:
        raise ValueError("Exact actual independent-reader result required")
    data = json.loads(raw)
    if not data["complete"] or data["checks"] != 1759 or data["failures"] or data["fatal"]:
        raise ValueError("Complete independent reader required")
    args.output.mkdir(parents=True, exist_ok=False)
    wall, cpu = time.perf_counter(), time.process_time()
    attempt = {"started_utc": datetime.now(timezone.utc).isoformat(),
               "source_commit": args.source_commit, "source_sha256": sources,
               "input_sha256": INPUT_SHA256, "post_observation_exploration": True,
               "new_model_calls": 0, "model_imported": False,
               "independent_content_items": 8, "seed_repetitions_per_stratum": 3}
    (args.output/"ATTEMPT.json").write_text(json.dumps(attempt, indent=2)+"\n")
    all_rows = data["rows"] + data["historical_baselines"]
    if len(all_rows) != 60:
        raise ValueError("All five methods and all twelve cohorts required")
    strata, grid, max_decimal_error = [], [], 0.0
    categorical_checks, bundle_checks, monotonic_checks = 0, 0, 0
    for context in ("matched", "cyclic_shift_1"):
        for posterior in ("mean", "sampled"):
            grouped, detail = {}, []
            for method in METHODS:
                selected = sorted((r for r in all_rows if r["method"] == method
                                   and r["context"] == context and r["posterior"] == posterior),
                                  key=lambda r: r["key"])
                keys = [r["key"].split("_")[0] for r in selected]
                if keys != ["seed1011101", "seed1011102", "seed1011103"]:
                    raise ValueError("Same complete paired three-seed catalogue required")
                if any(r["actual_single_path_batch_nfe"] != COSTS[method] for r in selected):
                    raise ValueError("Physical candidate cost differs")
                grouped[method] = [components(r) for r in selected]
                detail.append({"method": method, "batch_nfe": COSTS[method],
                               "cohort_keys": [r["key"] for r in selected],
                               "batch_mean_quality_components": grouped[method]})
            left, right = grouped["uniform8_euler"], grouped["uniform4_heun"]
            dm = math.fsum(b[0]-a[0] for a, b in zip(left, right, strict=True))/3
            dc = math.fsum(b[1]-a[1] for a, b in zip(left, right, strict=True))/3
            cross = -dc/(dm-dc) if dm != dc else None
            cross = cross if cross is not None and 0 <= cross <= 1 else None
            alphas = sorted(set([i/100 for i in range(101)] + ([] if cross is None else [cross])))
            counts = {str(price): {} for price in PRICES}
            interiors, maximum_raw_gain = [], 0.0
            for alpha in alphas:
                returns = {m: [alpha*x+(1-alpha)*y for x, y in grouped[m]] for m in METHODS}
                previous = {m: math.inf for m in METHODS}
                for eta in RISKS:
                    scores = {m: ce(returns[m], eta) for m in METHODS}
                    for method in METHODS:
                        error = abs(scores[method]-decimal_ce(returns[method], eta))
                        max_decimal_error = max(max_decimal_error, error)
                        if scores[method] > previous[method]+2e-12:
                            raise ValueError("Entropic risk monotonicity failed")
                        if not min(returns[method])-2e-12 <= scores[method] <= max(returns[method])+2e-12:
                            raise ValueError("Certainty equivalent left the observed reward range")
                        previous[method] = scores[method]
                        monotonic_checks += 1
                    categorical = ce(returns["uniform8_euler"]+returns["uniform4_heun"], eta)
                    if categorical > max(scores["uniform8_euler"], scores["uniform4_heun"])+2e-12:
                        raise ValueError("Independent randomized choice exceeded best pure method")
                    categorical_checks += 1
                    bundle = bundle_optimum(returns["uniform8_euler"], returns["uniform4_heun"], eta)
                    half = ce([(a+b)/2 for a, b in zip(returns["uniform8_euler"],
                                                     returns["uniform4_heun"], strict=True)], eta)
                    if half+2e-12 < (scores["uniform8_euler"]+scores["uniform4_heun"])/2:
                        raise ValueError("Joint-payoff concavity check failed")
                    if bundle["ce"]+2e-12 < max(scores["uniform8_euler"], scores["uniform4_heun"]):
                        raise ValueError("Conditional score-portfolio optimum lost an endpoint")
                    bundle_checks += 1
                    gain = bundle["ce"]-max(scores["uniform8_euler"], scores["uniform4_heun"])
                    maximum_raw_gain = max(maximum_raw_gain, gain)
                    if bundle["interior"]:
                        interiors.append({"alpha": alpha, "eta": eta, "gain": gain, **bundle})
                    line = {"context": context, "posterior": posterior, "alpha": alpha, "eta": eta,
                            **{m: scores[m] for m in METHODS}, "categorical_half_ce": categorical,
                            "joint_half_ce": half, "joint_optimum_ce": bundle["ce"],
                            "joint_weight_euler": bundle["weight_euler"], "joint_batch_nfe": 32}
                    for price in PRICES:
                        candidates = [(scores[m]-price*COSTS[m]/50, -COSTS[m], m) for m in METHODS]
                        candidates.append((bundle["ce"]-price*32/50, -32, "joint_score_bundle"))
                        value, neg_cost, chosen = max(candidates)
                        suffix = str(price)
                        line["chosen_at_"+suffix] = chosen
                        line["value_at_"+suffix] = value
                        counts[suffix][chosen] = counts[suffix].get(chosen, 0)+1
                    with (args.output/"UTILITY_GRID.csv").open("a", newline="") as stream:
                        writer = csv.DictWriter(stream, fieldnames=list(line))
                        if not grid:
                            writer.writeheader()
                        writer.writerow(line)
                        stream.flush()
                        os.fsync(stream.fileno())
                    grid.append(line)
            strata.append({"context": context, "posterior": posterior, "components": detail,
                           "risk_neutral_heun_minus_euler_mse_component": dm,
                           "risk_neutral_heun_minus_euler_cosine_component": dc,
                           "analytic_risk_neutral_pair_switch": cross,
                           "alpha_count": len(alphas), "selection_counts": counts,
                           "interior_joint_score_solutions": interiors,
                           "maximum_joint_raw_gain_over_pair": maximum_raw_gain})
    if max_decimal_error > 2e-12:
        raise ValueError("Stable CE and independent Decimal differ")
    unchanged = all(hashlib.sha256((here/name).read_bytes()).hexdigest() == digest
                    for name, digest in sources.items())
    if not unchanged or hashlib.sha256(args.input.read_bytes()).hexdigest() != INPUT_SHA256:
        raise ValueError("Input or source changed")
    result = {**attempt, "completed_utc": datetime.now(timezone.utc).isoformat(),
              "complete": True, "strata": strata, "grid_rows": len(grid),
              "max_decimal_ce_error": max_decimal_error,
              "categorical_checks": categorical_checks, "joint_score_checks": bundle_checks,
              "risk_monotonicity_checks": monotonic_checks,
              "hypothetical_joint_score_is_not_media_interpolation": True,
              "empirical_seed_distribution_only": True, "controller_trained": False,
              "source_unchanged": unchanged,
              "wall_seconds": time.perf_counter()-wall, "cpu_seconds": time.process_time()-cpu,
              "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    (args.output/"RESULT.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    manifest = {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                for p in sorted(args.output.iterdir()) if p.is_file()}
    (args.output/"artifact-manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print(json.dumps({k: result[k] for k in ("complete", "grid_rows", "max_decimal_ce_error",
                      "categorical_checks", "joint_score_checks", "risk_monotonicity_checks",
                      "wall_seconds", "cpu_seconds", "peak_rss_kib")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

