import argparse
import ast
from fractions import Fraction
import gzip
import hashlib
import io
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
from numerics import finite_tests, planning_count, require, risk_interval, upper_float

ROOT = Path(__file__).resolve().parent


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def pin(body):
    return dict(bytes=len(body), sha256=hashlib.sha256(body).hexdigest())


def read(path, expected):
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 2 ** 23, "INPUT_FILE")
    body = path.read_bytes()
    require(pin(body) == expected, "INPUT_IDENTITY")
    return body


def save(path, value):
    with path.open("xb") as stream:
        stream.write(wire(value) + b"\n")


def verify_inputs(options, protocol):
    seal = json.loads(read(options.v1 / "V1_SEAL.public.json", protocol["v1_seal"]))
    files = {name: read(options.v1 / name, expected) for name, expected in seal["files"].items()}
    baseline = json.loads(files["run1/RESULT.public.json"])
    original_protocol = json.loads(files["PROTOCOL.json"])
    require(seal["completed"] and baseline["completed"] and baseline["family_size"] == protocol["family_size"] == 98376, "V1_COMPLETE_FAMILY")
    for name in ("family_alpha", "per_coordinate_failure", "log_upper", "parent_grid_denominators", "sample_count_search_cap"):
        require(original_protocol[name] == protocol[name], "UNCHANGED_INFERENCE_CONTRACT")
    support_body = read(options.support_audit / "run1/RESULT.public.json", protocol["support_result"])
    support = json.loads(support_body)
    audit_freeze = json.loads(read(options.support_audit / "run1/SOURCE_FREEZE.json", support["source_freeze"]))
    read(options.support_audit / "qualify.py", audit_freeze["executable"])
    read(options.support_audit / "DERIVATION.zh.md", audit_freeze["proof_document"])
    require(support["completed"] and support["original_task_definitions_executed_unchanged"] and support["actual_charge_words_part_of_key"], "COMPLETED_SOURCE_AUDIT")
    require(support["total_abstract_control_fixtures"] == 128 and support["source_files"] == audit_freeze["source_files"], "AUDIT_COUNTS_SOURCE")
    require(all(support[name] == 0 for name in ("new_scientific_worlds", "Actor_calls", "policy_PMFS", "rng_calls", "parameter_changes")), "AUDIT_NO_SCIENCE")
    closure = json.loads(read(options.source_closure / "SOURCE_IDENTITY.json", protocol["original_source_identity"]))
    fresh_protocol = json.loads(read(options.fresh_source / "PROTOCOL.json", protocol["fresh_source_protocol"]))
    read(options.fresh_source / "inputs.py", protocol["fresh_source_reader"])
    require(fresh_protocol["original_source_identity"] == protocol["original_source_identity"], "FRESH_SOURCE_BINDING")
    source = {}
    for name, expected in support["source_files"].items():
        matches = [relative for relative, value in closure["files"].items() if Path(relative).name == name and value == expected]
        require(len(matches) == 1, "AUDIT_SOURCE_CLOSURE_BINDING")
        member = (options.source_closure / matches[0]).resolve()
        require(member.is_relative_to(options.source_closure.resolve()), "SOURCE_MEMBER_SCOPE")
        source[name] = read(member, expected)
    names = {"validate_public", "initial", "legal", "due_request", "successor"}
    functions = [node for node in ast.parse(source["joint_task.py"]).body if isinstance(node, ast.FunctionDef) and node.name in names]
    require(len(functions) == 5 and pin(ast.dump(ast.Module(body=functions, type_ignores=[]), include_attributes=False).encode()) == audit_freeze["function_ast"], "UNCHANGED_FIVE_FUNCTIONS_AST")
    original = json.loads(source["joint_protocol.json"])
    uppers, bounds = {}, {}
    for domain, field in (("iid", "train_domain"), ("ood", "ood_domain")):
        declared, audited = original[field], support["domains"][domain]
        fee = 3 * Fraction(max(declared["prices"])) + 3 * Fraction(declared["repair_price"]) + 6 * Fraction(declared["latency_price"]) * Fraction(max(declared["durations"]))
        rounding = Fraction(1, 2 ** 40)
        upper = 1 + fee + rounding
        require(fee == Fraction(audited["exact_fee_bound_before_rounding"]) and rounding == Fraction(audited["rounding_allowance"]), "EXACT_FEE_ARITHMETIC")
        require(upper == Fraction(audited["loss_upper"]) < 3 and audited["loss_lower"] == "-1", "EXACT_LOSS_SUPPORT")
        require(2 * (upper + 1) == Fraction(audited["paired_mean_width"]), "EXACT_MEAN_WIDTH")
        require(audited["maximum_reads"] == audited["maximum_repairs"] == 3 and audited["maximum_continuation_actions"] == 6, "SOURCE_ACTION_BOUNDS")
        require(24 * Fraction(1, 2 ** 52) < rounding and fee + 18 * Fraction(1, 2 ** 52) < 2 and Fraction(audited["maximum_actual_float_charge_error"]) < rounding, "ROUNDING_ALLOWANCE")
        uppers[domain] = upper
        bounds[domain] = dict(loss_lower="-1", exact_fee=str(fee), rounding_allowance=str(rounding), loss_upper=str(upper), loss_upper_display=float(upper), paired_mean_width=str(2 * (upper + 1)))
    require(sum(row["abstract_states"] for row in support["domains"].values()) == 9646 and sum(row["legal_completion_edges"] for row in support["domains"].values()) == 16332, "AUDIT_COVERAGE_COUNTS")
    uppers["pooled"] = max(uppers.values())
    bounds["pooled"] = dict(loss_lower="-1", loss_upper=str(uppers["pooled"]), loss_upper_display=float(uppers["pooled"]), paired_mean_width=str(2 * (uppers["pooled"] + 1)), rule="maximum of domain upper bounds")
    bindings = dict(v1_seal=protocol["v1_seal"], v1_aggregate_moments=pin(files["run1/PILOT_MOMENTS.public.npz"]), v1_fixed_thresholds=pin(files["run1/PILOT_FIXED_ETAS.public.json"]), v1_result=pin(files["run1/RESULT.public.json"]), support_result=pin(support_body), support_source_freeze=support["source_freeze"], support_qualifier=audit_freeze["executable"], support_proof=audit_freeze["proof_document"], original_sources=support["source_files"], original_source_identity=protocol["original_source_identity"], fresh_source_protocol=protocol["fresh_source_protocol"], fresh_source_reader=protocol["fresh_source_reader"], unchanged_function_AST=audit_freeze["function_ast"])
    return seal, files, baseline, support, uppers, bounds, bindings


def plans_for(baseline, arrays, widths, mean_widths, logarithm, cap, compare_v1=False):
    plans = []
    grid = arrays["eta_grid"]
    for previous in baseline["plans"]:
        group_index, cohort = previous["group_index"], previous["cohort"]
        positions = np.arange(0, len(grid), 1024 // previous["grid_denominator"])
        effect, spacing = previous["effect_fraction"], previous["grid_penalty"]
        margin = arrays["risk_mean"][group_index, positions] - (1 - effect) * previous["pilot_CVaR_difference"] - spacing
        variance, width = arrays["risk_variance"][group_index, positions], widths[group_index, positions]
        risk_count, reason = planning_count(cohort, margin, variance, width, logarithm, cap)
        mean_count = planning_count(cohort, effect * arrays["mean_calls"][group_index, 0], arrays["mean_calls"][group_index, 1], mean_widths[group_index], logarithm, cap)[0]
        calls_count = planning_count(cohort, effect * arrays["mean_calls"][group_index, 2], arrays["mean_calls"][group_index, 3], 12.0, logarithm, cap)[0]
        total = max(risk_count, mean_count, calls_count) if all(value is not None for value in (risk_count, mean_count, calls_count)) else None
        if compare_v1:
            require((risk_count, mean_count, calls_count, total) == tuple(previous[name] for name in ("risk_total_N", "mean_total_N", "calls_total_N", "joint_total_N")), "V1_NUMBERS_UNCHANGED")
        residual = margin
        if risk_count is not None:
            count = risk_count if cohort == "pooled" else risk_count // 2
            residual = margin - np.sqrt(2 * variance * logarithm / count) - 7 * width * logarithm / (3 * (count - 1))
        bottleneck = int(positions[np.argmin(residual)])
        plans.append(dict(previous, risk_total_N=risk_count, mean_total_N=mean_count, calls_total_N=calls_count, joint_total_N=total, cannot_qualify_reason="grid_penalty_meets_or_exceeds_pilot_margin" if reason == "nonpositive_planning_margin" else reason, risk_bottleneck_grid_index=bottleneck, risk_bottleneck_eta=float(grid[bottleneck]), risk_width_at_bottleneck=float(widths[group_index, bottleneck]), paired_mean_width=float(mean_widths[group_index]), v1_joint_total_N=previous["joint_total_N"]))
    return plans


def scenarios_for(plans, baseline):
    scenarios = []
    for previous in baseline["scenarios"]:
        selected = [row for row in plans if row["effect_fraction"] == previous["effect_fraction"] and (previous["grid_selection"] == "either_predeclared_grid" or row["grid_denominator"] == previous["grid_selection"])]
        feasible = [min((row["joint_total_N"] for row in selected if row["group_index"] == group_index and row["joint_total_N"] is not None), default=None) for group_index in range(24)]
        total = max(feasible) if all(value is not None for value in feasible) else None
        mean_calls = [row[name] for row in selected for name in ("mean_total_N", "calls_total_N")]
        scenarios.append(dict(previous, future_total_N=total, future_per_stratum_N=None if total is None else total // 2, cannot_qualify_groups=sum(value is None for value in feasible), full_family_mean_calls_only_N=max(mean_calls) if all(value is not None for value in mean_calls) else None, limiting_group_indices=[index for index, value in enumerate(feasible) if total is not None and value == total], old_15_label_pipeline_linear_CPU_hours=None if total is None else baseline["old_pipeline_CPU_seconds"] * total / 512 / 3600, v1_future_total_N=previous["future_total_N"], v1_linear_CPU_hours=previous["old_15_label_pipeline_linear_CPU_hours"], sample_reduction_fraction=None if total is None else 1 - total / previous["future_total_N"]))
    return scenarios


def run(options, protocol, output):
    checkpoint, phases = time.process_time(), {}
    seal, files, baseline, support, uppers, bounds, bindings = verify_inputs(options, protocol)
    phases["source_identity_and_exact_fee_checks"] = time.process_time() - checkpoint
    checkpoint = time.process_time()
    tests = finite_tests(files["plan.py"], (uppers["iid"], uppers["ood"]))
    phases["finite_exact_width_and_cap_tests"] = time.process_time() - checkpoint
    checkpoint = time.process_time()
    with np.load(io.BytesIO(files["run1/PILOT_MOMENTS.public.npz"]), allow_pickle=False) as archive:
        arrays = {name: archive[name] for name in archive.files}
    require(np.array_equal(arrays["eta_grid"], np.arange(-1024, 3073) / 1024) and arrays["risk_mean"].shape == arrays["risk_variance"].shape == arrays["width"].shape == (24, 4097) and arrays["mean_calls"].shape == (24, 4), "AGGREGATE_SHAPES")
    require(all(np.isfinite(value).all() for value in arrays.values()), "AGGREGATE_FINITE")
    thresholds = {(row["cohort"], row["law"], row["label"]): Fraction(row["eta"]) for row in json.loads(files["run1/PILOT_FIXED_ETAS.public.json"])["thresholds"]}
    require(len(thresholds) == 12 and len(baseline["plans"]) == 144 and len(baseline["group_order"]) == 24, "FROZEN_PILOT_SCOPE")
    widths, mean_widths, cache = [], [], {}
    for group in baseline["group_order"]:
        key = tuple(group[name] for name in ("cohort", "law", "label"))
        upper, candidate_eta = uppers[group["cohort"]], thresholds[key]
        if key not in cache:
            values = [risk_interval(upper, Fraction(position - 1024, 1024), candidate_eta) for position in range(4097)]
            cache[key] = np.asarray([upper_float(higher - lower) for lower, higher in values])
        widths.append(cache[key])
        mean_widths.append(upper_float(2 * (upper + 1)))
    widths, mean_widths = np.asarray(widths), np.asarray(mean_widths)
    require(np.all(widths <= arrays["width"] + 1e-12) and np.all(mean_widths <= 8), "SUPPORT_ONLY_TIGHTENS")
    np.savez_compressed(output / "RANGE_WIDTHS.public.npz", risk_width=widths, paired_mean_width=mean_widths)
    phases["reuse_aggregate_moments_and_exact_width_conversion"] = time.process_time() - checkpoint
    checkpoint = time.process_time()
    logarithm, cap = float(Fraction(protocol["log_upper"])), protocol["sample_count_search_cap"]
    old_plans = plans_for(baseline, arrays, arrays["width"], np.full(24, 8.0), logarithm, cap, compare_v1=True)
    tests["all_v1_plans_unchanged_at_original_cap"] = len(old_plans)
    tests["old_cap_bug_affects_original_reported_counts"] = False
    plans = plans_for(baseline, arrays, widths, mean_widths, logarithm, cap)
    scenarios = scenarios_for(plans, baseline)
    phases["historical_count_check_and_new_planning"] = time.process_time() - checkpoint
    for name, body in files.items():
        require((options.v1 / name).read_bytes() == body, "V1_CHANGED")
    read(options.v1 / "V1_SEAL.public.json", protocol["v1_seal"])
    previous_allowlist = json.loads(files["run1/ALLOWLIST.public.json"])
    allowlist = {name: previous_allowlist[name] for name in ("base_model", "candidates", "parents", "source_family", "source_PMF_manifest", "independent_review_sha256", "grids", "family_size")}
    allowlist.update(schema="tail-gate-planning-allowlist.v2", role="prospective planning only; no parameter admission", input_pins=bindings, current_population_qualification=False, new_samples_allocated=0, new_samples_launched=0, continuing_user_research_authorization_in_effect=True)
    save(output / "ALLOWLIST.public.json", allowlist)
    return dict(completed=True, planning_only=True, family_size=98376, family_alpha=protocol["family_alpha"], per_coordinate_failure=protocol["per_coordinate_failure"], log_upper=protocol["log_upper"], pilot_worlds=512, pilot_cohort_sizes=baseline["pilot_cohort_sizes"], thresholds=baseline["thresholds"], group_order=baseline["group_order"], bounds=bounds, plans=plans, scenarios=scenarios, finite_tests=tests, input_pins=bindings, range_widths=pin((output / "RANGE_WIDTHS.public.npz").read_bytes()), exact_pilot_moment_checks_reused=len(baseline["exact_moment_checks"]), new_exact_PMF_moment_recomputations=0, raw_PMFs_read=0, zero_width_actual_coordinates=int(np.sum(widths == 0)), distinct_widths_computed_exactly=len(cache) * 4097, inherited_source_audit_CPU_seconds=support["CPU_seconds"], inherited_source_audit_reexecuted=False, old_pipeline_CPU_seconds=baseline["old_pipeline_CPU_seconds"], cost_projection_scope=baseline["cost_projection_scope"], phase_CPU_seconds=phases, numpy_version=np.__version__, v1_files_unchanged=True, primary_family_96_unchanged=True, current_population_qualification=False, future_success_probability_claim=False, new_samples_allocated=0, new_samples_launched=0, continuing_user_research_authorization_in_effect=True, execution_boundary=protocol["execution_boundary"], new_worlds=0, new_Actor_calls=0, new_PMFS=0, new_entropy=0, new_training_steps=0)


def main(options):
    started = time.monotonic()
    output = options.output.resolve()
    require(output.is_relative_to(ROOT), "OUTPUT_SCOPE")
    output.mkdir(exist_ok=False)
    protocol = json.loads((ROOT / "PROTOCOL.json").read_bytes())
    seal = json.loads(read(options.v1 / "V1_SEAL.public.json", protocol["v1_seal"]))
    ledger = ROOT / "ATTEMPTS.public.jsonl"
    prior = [json.loads(line) for line in ledger.read_bytes().splitlines()] if ledger.exists() else []
    prior_cpu = seal["cumulative_measured_CPU_seconds"] + sum(row["CPU_seconds"] for row in prior)
    baseline = json.loads(read(options.v1 / "run1/RESULT.public.json", seal["files"]["run1/RESULT.public.json"]))
    prior_wall = baseline["cumulative_wall_seconds"] + seal["static_seal_wall_seconds"] + sum(row["wall_seconds"] for row in prior)
    def limit_reached(signum, frame):
        raise RuntimeError("RESOURCE_LIMIT")
    signal.signal(signal.SIGALRM, limit_reached)
    signal.signal(signal.SIGXCPU, limit_reached)
    available_cpu = min(protocol["incremental_CPU_limit_seconds"], math.floor(60 - prior_cpu))
    require(available_cpu >= 2 and prior_wall < 120, "CUMULATIVE_BUDGET")
    resource.setrlimit(resource.RLIMIT_CPU, (available_cpu - 1, available_cpu))
    signal.alarm(min(protocol["incremental_wall_limit_seconds"], math.ceil(120 - prior_wall)))
    sources = {name: (ROOT / name).read_bytes() for name in ("PROTOCOL.json", "DESIGN.md", "numerics.py", "plan.py")}
    freeze = dict(schema="tail-gate-source-freeze.v2", source_pins={name: pin(body) for name, body in sources.items()}, before_aggregate_moment_access=True, v1_seal=protocol["v1_seal"], support_result=protocol["support_result"], raw_PMF_access=False, current_population_qualification=False)
    save(output / "SOURCE_FREEZE.json", freeze)
    with (output / "SOURCE_SNAPSHOT.json.gz").open("xb") as stream:
        stream.write(gzip.compress(wire({name: body.decode() for name, body in sources.items()}), mtime=0))
    result = dict(completed=False)
    try:
        result = run(options, protocol, output)
        require(all((ROOT / name).read_bytes() == body for name, body in sources.items()), "SOURCE_CHANGED")
    except Exception as error:
        code = str(error)
        result.update(completed=False, error_type=type(error).__name__, error_code=code if code.replace("_", "").isupper() and len(code) <= 80 else "EXECUTION_FAILURE")
    finally:
        signal.alarm(0)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        cpu, wall = usage.ru_utime + usage.ru_stime, time.monotonic() - started
        result.update(CPU_seconds=cpu, wall_seconds=wall, prior_measured_CPU_seconds=prior_cpu, cumulative_measured_CPU_seconds=prior_cpu + cpu, cumulative_execution_wall_seconds=prior_wall + wall, source_freeze=pin((output / "SOURCE_FREEZE.json").read_bytes()))
        result["completed"] = result["completed"] and prior_cpu + cpu <= 60 and prior_wall + wall <= 120
        result["command_exit"] = 0 if result["completed"] else 1
        save(output / "RESULT.public.json", result)
        with ledger.open("ab") as stream:
            stream.write(wire(dict(run=output.name, exit=result["command_exit"], CPU_seconds=cpu, wall_seconds=wall, source_freeze=result["source_freeze"], error_type=result.get("error_type"), error_code=result.get("error_code"))) + b"\n")
        print(json.dumps({name: result.get(name) for name in ("completed", "command_exit", "CPU_seconds", "wall_seconds", "cumulative_measured_CPU_seconds", "error_type", "error_code", "finite_tests", "scenarios")}, sort_keys=True))
    return result["command_exit"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("v1", "support-audit", "source-closure", "fresh-source", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    sys.exit(main(parser.parse_args()))
