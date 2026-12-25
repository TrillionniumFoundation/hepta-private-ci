import argparse
from fractions import Fraction
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import sys
import time
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
from reference import finite_tests, functional, moments, require, scalar

ROOT = Path(__file__).resolve().parent
LABELS = ("teacher_occupancy_direct__budget_bias", "teacher_occupancy_adam__budget_bias")
LAWS, PARENTS, COHORTS = ("learned", "independent"), ("e6", "zero159"), ("pooled", "iid", "ood")

def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def pin(body):
    return dict(bytes=len(body), sha256=hashlib.sha256(body).hexdigest())

def read(path, expected):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 2 ** 23, "INPUT_FILE")
    body = path.read_bytes()
    require(pin(body) == {key: expected[key] for key in ("bytes", "sha256")}, "INPUT_IDENTITY")
    return json.loads(gzip.decompress(body) if path.suffix == ".gz" else body)

def save(path, value):
    with path.open("xb") as stream:
        stream.write(wire(value) + b"\n")

def quantile(pmfs):
    scale, atoms, rounded = 2 ** 80, {}, 0
    for pmf in pmfs:
        for loss, mass in pmf:
            lower, remainder = divmod(mass.numerator * scale, mass.denominator)
            interval = atoms.setdefault(loss, [0, 0])
            interval[0] += lower
            interval[1] += lower + bool(remainder)
            rounded += bool(remainder)
    cumulative_lower, cumulative_upper, fallbacks = 0, 0, 0
    for loss in sorted(atoms):
        cumulative_lower += atoms[loss][0]
        cumulative_upper += atoms[loss][1]
        if cumulative_upper * 20 < 19 * len(pmfs) * scale:
            continue
        if cumulative_lower * 20 >= 19 * len(pmfs) * scale:
            return loss, dict(exact_quantile_certified=True, exact_CDF_fallbacks=fallbacks, rounded_probability_terms=rounded)
        fallbacks += 1
        cumulative = sum((mass for pmf in pmfs for value, mass in pmf if value <= loss), Fraction()) / len(pmfs)
        if cumulative >= Fraction(19, 20):
            return loss, dict(exact_quantile_certified=True, exact_CDF_fallbacks=fallbacks, rounded_probability_terms=rounded)
    raise ValueError("QUANTILE_NOT_FOUND")

def vector_functional(pmf, thresholds):
    losses = np.asarray([float(loss) for loss, mass in pmf])
    masses = np.asarray([float(mass) for loss, mass in pmf])
    return thresholds + 20 * (np.maximum(losses[:, None] - thresholds, 0) * masses[:, None]).sum(axis=0)

def sufficient(total, cohort, margin, variance, width, logarithm):
    count = total if cohort == "pooled" else total // 2
    remaining = margin - 7 * width * logarithm / (3 * (count - 1))
    return bool(np.all(remaining > 0) and np.all(remaining * remaining > 2 * variance * logarithm / count))

def planning_count(cohort, margin, variance, width, logarithm, cap):
    if np.any(margin <= 0):
        return None, "grid_penalty_meets_or_exceeds_pilot_margin"
    lower, upper = 1, 2
    while not sufficient(2 * upper, cohort, margin, variance, width, logarithm):
        lower, upper = upper, upper * 2
        if 2 * upper > cap:
            return None, "predeclared_search_cap"
    while upper - lower > 1:
        middle = (lower + upper) // 2
        if sufficient(2 * middle, cohort, margin, variance, width, logarithm):
            upper = middle
        else:
            lower = middle
    result = 2 * upper
    require(sufficient(result, cohort, margin, variance, width, logarithm), "PLANNING_SEARCH")
    require(result == 4 or not sufficient(result - 2, cohort, margin, variance, width, logarithm), "PLANNING_PREDECESSOR")
    return result, None

def run(options, protocol, output):
    phases, checkpoint = {}, time.process_time()
    tests = finite_tests()
    require(list(LABELS) == protocol["candidate_labels"] and list(LAWS) == protocol["laws"] and list(PARENTS) == protocol["parents"] and list(COHORTS) == protocol["cohorts"], "FIXED_SCOPE")
    require(protocol["future_family_size"] == 3 * 2 * 2 * 2 * (4097 + 2) and Fraction(protocol["family_alpha"]) / protocol["future_family_size"] == Fraction(protocol["per_coordinate_failure"]), "UNION_ACCOUNTING")
    coarse, reason = planning_count("pooled", np.asarray([-1 / 512]), np.asarray([0.0]), np.asarray([120.0]), 15.2, 2 ** 40)
    fine, fine_reason = planning_count("pooled", np.asarray([1 / 1024]), np.asarray([0.0]), np.asarray([120.0]), 15.2, 2 ** 40)
    require(coarse is None and reason == "grid_penalty_meets_or_exceeds_pilot_margin" and fine is not None and fine_reason is None, "FINITE_GRID_IMPOSSIBILITY")
    tests["synthetic_coarse_impossible_fine_predeclared_feasible"] = True
    phases["finite_synthetic_tests"] = time.process_time() - checkpoint
    checkpoint = time.process_time()
    saved = options.saved_evaluation.resolve()
    manifest = read(saved / "ALL_PMFS.json", protocol["saved_manifest"])
    execution = read(saved / "RESULT.json", protocol["saved_execution"])
    family = read(saved / "FAMILY_BEFORE_ENTROPY.json", protocol["saved_family"])
    statistics = read(saved / "STATISTICS_RESULT.json", protocol["saved_statistics"])
    support = read(saved / "GENERATOR_SUPPORT_BOUND.json", protocol["saved_support"])
    require(execution["completed"] and statistics["completed"] and manifest["complete"] and len(manifest["records"]) == 512, "PILOT_COMPLETENESS")
    for domain in ("iid", "ood"):
        require(support["domains"][domain]["payoff_range"] == [-3, 1] and support["domains"][domain]["calls_range"] == [1, 7], "GLOBAL_SUPPORT")
    for label, expected in zip(LABELS, protocol["candidate_sha256"], strict=True):
        entry = family["parameters"][label]
        require(entry["sha256"] == expected and pin((saved / entry["file"]).read_bytes()) == {key: entry[key] for key in ("bytes", "sha256")}, "CANDIDATE_PIN")
    review_body = options.review.read_bytes()
    require(pin(review_body)["sha256"] == protocol["independent_review_sha256"], "REVIEW_PIN")
    review = json.loads(review_body)
    parsed = {(law, label): [] for law in LAWS for label in (*LABELS, *PARENTS)}
    splits, atom_count = [], 0
    for entry in manifest["records"]:
        member = (saved / entry["file"]).resolve()
        require(member.is_relative_to(saved), "MEMBER_SCOPE")
        record = read(member, entry)
        splits.append(record["split"])
        for key in parsed:
            law, label = key
            source = record["laws"][law][label]
            pmf = tuple(sorted((-Fraction(payoff), Fraction(mass)) for payoff, mass in source["payoff"]))
            require(all(-1 <= loss <= 3 and mass >= 0 for loss, mass in pmf) and sum((mass for loss, mass in pmf), Fraction()) == 1, "PMF_SUPPORT_MASS")
            average, calls = Fraction(source["mean"]), Fraction(source["calls"])
            require(average == -sum((loss * mass for loss, mass in pmf), Fraction()) and 1 <= calls <= 7, "SAVED_MOMENT")
            parsed[key].append(dict(pmf=pmf, mean=average, calls=calls))
            atom_count += len(pmf)
    require(splits.count("iid") == splits.count("ood") == 256, "BALANCED_PILOT")
    indices = {cohort: [index for index, split in enumerate(splits) if cohort == "pooled" or split == cohort] for cohort in COHORTS}
    phases["input_pins_and_PMF_parsing"] = time.process_time() - checkpoint
    checkpoint = time.process_time()
    grid = np.arange(-1024, 3073, dtype=np.float64) / 1024
    parent_values = {(law, parent): np.asarray([vector_functional(record["pmf"], grid) for record in parsed[law, parent]]) for law in LAWS for parent in PARENTS}
    thresholds, threshold_report, groups, candidate_values = {}, [], [], {}
    for cohort in COHORTS:
        members = indices[cohort]
        for law in LAWS:
            source_metrics = statistics["metrics"][law] if cohort == "pooled" else statistics["domain_metrics"][cohort][law]
            for label in LABELS:
                threshold, certificate = quantile([parsed[law, label][index]["pmf"] for index in members])
                thresholds[cohort, law, label] = threshold
                values = np.asarray([vector_functional(parsed[law, label][index]["pmf"], np.asarray([float(threshold)]))[0] for index in members])
                candidate_values[cohort, law, label] = values
                require(abs(float(values.mean()) - source_metrics[label]["pooled_CVaR95"]["display"]) < 2e-10, "CANDIDATE_QUANTILE_CVAR")
                threshold_report.append(dict(cohort=cohort, law=law, label=label, eta=str(threshold), eta_display=float(threshold), **certificate))
                for parent in PARENTS:
                    for policy in (label, parent):
                        require(source_metrics[policy]["pooled_CVaR95"]["exact_rational_identity_sha256"] == review["metrics"][cohort][law][policy]["pooled_CVaR95"]["exact_rational_identity_sha256"], "INDEPENDENT_REVIEW_SCALAR")
                    differences = parent_values[law, parent][members] - values[:, None]
                    mean_values = np.asarray([float(parsed[law, label][index]["mean"] - parsed[law, parent][index]["mean"]) for index in members])
                    call_values = np.asarray([float(parsed[law, parent][index]["calls"] - parsed[law, label][index]["calls"]) for index in members])
                    groups.append(dict(cohort=cohort, law=law, label=label, parent=parent, threshold=threshold,
                        risk_mean=differences.mean(axis=0), risk_variance=differences.var(axis=0, ddof=1), width=20 * (6 - grid - float(threshold)),
                        mean_mean=float(mean_values.mean()), mean_variance=float(mean_values.var(ddof=1)), calls_mean=float(call_values.mean()), calls_variance=float(call_values.var(ddof=1)),
                        pilot_CVaR_difference=source_metrics[parent]["pooled_CVaR95"]["display"] - source_metrics[label]["pooled_CVaR95"]["display"]))
    phases["pilot_thresholds_and_vectorized_moments"] = time.process_time() - checkpoint
    np.savez_compressed(output / "PILOT_MOMENTS.public.npz", eta_grid=grid, risk_mean=np.asarray([group["risk_mean"] for group in groups]), risk_variance=np.asarray([group["risk_variance"] for group in groups]), width=np.asarray([group["width"] for group in groups]), mean_calls=np.asarray([[group[name] for name in ("mean_mean", "mean_variance", "calls_mean", "calls_variance")] for group in groups]))
    save(output / "PILOT_FIXED_ETAS.public.json", dict(future_only=True, thresholds=threshold_report))
    checkpoint = time.process_time()
    logarithm, plans = float(Fraction(protocol["log_upper"])), []
    for group_index, group in enumerate(groups):
        for denominator in protocol["parent_grid_denominators"]:
            positions = np.arange(0, len(grid), 1024 // denominator)
            spacing = 1 / denominator
            for effect in (1.0, 0.5, 0.25):
                margin = group["risk_mean"][positions] - (1 - effect) * group["pilot_CVaR_difference"] - spacing
                variance, width = group["risk_variance"][positions], group["width"][positions]
                risk_count, reason = planning_count(group["cohort"], margin, variance, width, logarithm, protocol["sample_count_search_cap"])
                counts = {metric: planning_count(group["cohort"], np.asarray([effect * group[metric + "_mean"]]), np.asarray([group[metric + "_variance"]]), np.asarray([width_value]), logarithm, protocol["sample_count_search_cap"])[0] for metric, width_value in (("mean", 8), ("calls", 12))}
                bottleneck = int(positions[np.argmin(margin)])
                if risk_count is not None:
                    count = risk_count if group["cohort"] == "pooled" else risk_count // 2
                    residual = margin - np.sqrt(2 * variance * logarithm / count) - 7 * width * logarithm / (3 * (count - 1))
                    bottleneck = int(positions[np.argmin(residual)])
                total = max(risk_count, *counts.values()) if risk_count is not None and all(value is not None for value in counts.values()) else None
                plans.append(dict(group_index=group_index, **{key: group[key] for key in ("cohort", "law", "label", "parent")}, grid_denominator=denominator, effect_fraction=effect,
                    pilot_CVaR_difference=group["pilot_CVaR_difference"], pilot_coordinate_margin=float(np.min(group["risk_mean"][positions])), remaining_scenario_grid_margin=float(np.min(margin)),
                    risk_total_N=risk_count, mean_total_N=counts["mean"], calls_total_N=counts["calls"], joint_total_N=total, cannot_qualify_reason=reason,
                    risk_bottleneck_grid_index=bottleneck, risk_bottleneck_eta=float(grid[bottleneck]), grid_penalty=spacing))
    scenarios = []
    for effect in (1.0, 0.5, 0.25):
        for selection in (256, 1024, "either_predeclared_grid"):
            selected = [row for row in plans if row["effect_fraction"] == effect and (selection == "either_predeclared_grid" or row["grid_denominator"] == selection)]
            feasible = [min((row["joint_total_N"] for row in selected if row["group_index"] == group_index and row["joint_total_N"] is not None), default=None) for group_index in range(len(groups))]
            total = max(feasible) if all(value is not None for value in feasible) else None
            mean_calls = [row[metric] for row in selected for metric in ("mean_total_N", "calls_total_N")]
            scenarios.append(dict(effect_fraction=effect, grid_selection=selection, future_total_N=total, future_per_stratum_N=None if total is None else total // 2,
                cannot_qualify_groups=sum(value is None for value in feasible), full_family_mean_calls_only_N=max(mean_calls) if all(value is not None for value in mean_calls) else None,
                limiting_group_indices=[index for index, value in enumerate(feasible) if total is not None and value == total],
                old_15_label_pipeline_linear_CPU_hours=None if total is None else execution["CPU_seconds"] * total / 512 / 3600))
    phases["prospective_integer_search"] = time.process_time() - checkpoint
    checkpoint = time.process_time()
    exact_checks = []
    specifications = []
    for cohort_index, cohort in enumerate(COHORTS):
        for law_index, law in enumerate(LAWS):
            group_index = next(index for index, group in enumerate(groups) if (group["cohort"], group["law"], group["label"], group["parent"]) == (cohort, law, LABELS[law_index], PARENTS[cohort_index % 2]))
            specifications.append((group_index, (2048, 0, 4096)[cohort_index]))
    for denominator in (256, 1024):
        selected = max((row for row in plans if row["effect_fraction"] == 1.0 and row["grid_denominator"] == denominator and row["risk_total_N"] is not None), key=lambda row: row["risk_total_N"], default=None)
        if selected is not None:
            specifications.append((selected["group_index"], selected["risk_bottleneck_grid_index"]))
    for group_index, position in specifications:
        group = groups[group_index]
        threshold = Fraction(position - 1024, 1024)
        values = [functional(parsed[group["law"], group["parent"]][index]["pmf"], threshold) - functional(parsed[group["law"], group["label"]][index]["pmf"], group["threshold"]) for index in indices[group["cohort"]]]
        exact_mean, exact_variance = moments(values)
        mean_error, variance_error = abs(float(exact_mean) - group["risk_mean"][position]), abs(float(exact_variance) - group["risk_variance"][position])
        require(mean_error <= 2e-10 and variance_error <= 2e-10, "EXACT_RISK_MOMENTS")
        exact_checks.append(dict(group_index=group_index, metric="risk", eta=str(threshold), sample_size=len(values), mean=scalar(exact_mean), variance=scalar(exact_variance), mean_absolute_error=mean_error, variance_absolute_error=variance_error))
    group = groups[0]
    for metric in ("mean", "calls"):
        values = [(parsed[group["law"], group["label"]][index][metric] - parsed[group["law"], group["parent"]][index][metric]) * (1 if metric == "mean" else -1) for index in indices[group["cohort"]]]
        exact_mean, exact_variance = moments(values)
        mean_error, variance_error = abs(float(exact_mean) - group[metric + "_mean"]), abs(float(exact_variance) - group[metric + "_variance"])
        require(mean_error <= 2e-10 and variance_error <= 2e-10, "EXACT_MEAN_CALL_MOMENTS")
        exact_checks.append(dict(group_index=0, metric=metric, sample_size=len(values), mean=scalar(exact_mean), variance=scalar(exact_variance), mean_absolute_error=mean_error, variance_absolute_error=variance_error))
    phases["selected_exact_Fraction_checks"] = time.process_time() - checkpoint
    allowlist = dict(schema="tail-gate-planning-allowlist.v1", role="prospective planning only; no parameter admission", candidates={label: {key: family["parameters"][label][key] for key in ("bytes", "sha256")} for label in LABELS}, parents=list(PARENTS), base_model=family["base_model"], source_family=protocol["saved_family"], source_PMF_manifest=protocol["saved_manifest"], independent_review_sha256=protocol["independent_review_sha256"], grids=protocol["parent_grid_denominators"], family_size=protocol["future_family_size"], current_population_qualification=False, future_samples_authorized_or_launched=False)
    save(output / "ALLOWLIST.public.json", allowlist)
    return dict(completed=True, planning_only=True, family_size=protocol["future_family_size"], family_alpha=protocol["family_alpha"], per_coordinate_failure=protocol["per_coordinate_failure"], log_upper=protocol["log_upper"],
        parsed_saved_PMFs=4096, parsed_saved_atoms=atom_count, pilot_worlds=512, pilot_cohort_sizes={key: len(value) for key, value in indices.items()}, thresholds=threshold_report,
        group_order=[{key: group[key] for key in ("cohort", "law", "label", "parent")} for group in groups], plans=plans, scenarios=scenarios,
        exact_moment_checks=exact_checks, finite_tests=tests, phase_CPU_seconds=phases, numpy_version=np.__version__,
        aggregate_moments=pin((output / "PILOT_MOMENTS.public.npz").read_bytes()), fixed_thresholds=pin((output / "PILOT_FIXED_ETAS.public.json").read_bytes()),
        old_pipeline_CPU_seconds=execution["CPU_seconds"], cost_projection_scope=protocol["cost_projection"],
        new_worlds=0, new_Actor_calls=0, new_PMFS=0, new_entropy=0, new_training_steps=0, primary_family_96_unchanged=True,
        current_population_qualification=False, future_samples_authorized_or_launched=False, future_success_probability_claim=False)

def main(options):
    started = time.monotonic()
    output = options.output.resolve()
    require(output.is_relative_to(ROOT), "OUTPUT_SCOPE")
    output.mkdir(exist_ok=False)
    ledger = ROOT / "ATTEMPTS.public.jsonl"
    prior = [json.loads(line) for line in ledger.read_bytes().splitlines()] if ledger.exists() else []
    prior_cpu, prior_wall = sum(row["CPU_seconds"] for row in prior), sum(row["wall_seconds"] for row in prior)
    def limit_reached(signum, frame):
        raise RuntimeError("RESOURCE_LIMIT")
    signal.signal(signal.SIGALRM, limit_reached)
    signal.signal(signal.SIGXCPU, limit_reached)
    resource.setrlimit(resource.RLIMIT_CPU, (max(1, int(58 - prior_cpu)), max(2, math.ceil(60 - prior_cpu))))
    signal.alarm(max(1, math.ceil(120 - prior_wall)))
    protocol = json.loads((ROOT / "PROTOCOL.json").read_bytes())
    source_names = ["PROTOCOL.json", "DESIGN.md", "reference.py", "plan.py"]
    sources = {name: (ROOT / name).read_bytes() for name in source_names}
    freeze = dict(schema="tail-gate-source-freeze.v1", source_pins={name: pin(body) for name, body in sources.items()}, before_saved_PMF_access=True, primary_source="https://arxiv.org/html/0907.3740v1", theorem=11, input_manifest=protocol["saved_manifest"], current_population_qualification=False)
    save(output / "SOURCE_FREEZE.json", freeze)
    with (output / "SOURCE_SNAPSHOT.json.gz").open("xb") as stream:
        stream.write(gzip.compress(wire({name: body.decode() for name, body in sources.items()}), mtime=0))
    result = dict(completed=False)
    try:
        result = run(options, protocol, output)
        for name, body in sources.items():
            require((ROOT / name).read_bytes() == body, "SOURCE_CHANGED")
    except Exception as error:
        result.update(completed=False, error_type=type(error).__name__, error_code=str(error) if isinstance(error, ValueError) else "EXECUTION_FAILURE")
    finally:
        signal.alarm(0)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        cpu = usage.ru_utime + usage.ru_stime
        wall = time.monotonic() - started
        result.update(CPU_seconds=cpu, wall_seconds=wall, cumulative_CPU_seconds=cpu + prior_cpu, cumulative_wall_seconds=wall + prior_wall, source_freeze=pin((output / "SOURCE_FREEZE.json").read_bytes()))
        result["completed"] = result["completed"] and cpu + prior_cpu <= 60 and wall + prior_wall <= 120
        result["command_exit"] = 0 if result["completed"] else 1
        save(output / "RESULT.public.json", result)
        with ledger.open("ab") as stream:
            stream.write(wire(dict(run=output.name, exit=result["command_exit"], CPU_seconds=cpu, wall_seconds=wall, source_freeze=result["source_freeze"], error=result.get("error_code"))) + b"\n")
        print(json.dumps({key: result.get(key) for key in ("completed", "command_exit", "CPU_seconds", "wall_seconds", "error_code", "scenarios")}, sort_keys=True))
    return result["command_exit"]

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--saved-evaluation", type=Path, required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    sys.exit(main(options))
