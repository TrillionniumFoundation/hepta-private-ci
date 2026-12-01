"""Post-hoc readback only: all integer thresholds over existing frozen predictions."""
import csv
import json
from pathlib import Path
import resource
import sys
import time

from readback import canonical, require, score, sha, verify_study
from threshold_intervals import arithmetic_controls, inside, oracle, summarize

def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")

def grid_frontier(rows):
    best = {}
    for row in rows:
        regression = row["old_regressions"]
        if regression not in best or row["new_correct"] > best[regression][0]["new_correct"]:
            best[regression] = [row]
        elif row["new_correct"] == best[regression][0]["new_correct"]:
            best[regression].append(row)
    previous = -1
    frontier = []
    for regression, options in sorted(best.items()):
        if options[0]["new_correct"] > previous:
            frontier.append(dict(old_regressions=regression, new_correct=options[0]["new_correct"],
                                 candidates=sorted(options, key=lambda row: row["name"])))
            previous = options[0]["new_correct"]
    zero = [row for row in rows if row["old_regressions"] == 0]
    reaches = [row for row in rows if row["new_correct"] >= 48]
    return dict(eligible_count=sum(row["eligible"] for row in rows),
        best_zero_regression_new_correct=max((row["new_correct"] for row in zero), default=None),
        minimum_old_regressions_reaching48=min((row["old_regressions"] for row in reaches), default=None),
        nondominated_points=frontier)

def main():
    tick = time.perf_counter()
    before = resource.getrusage(resource.RUSAGE_SELF)
    root = Path(__file__).resolve().parent
    plan = json.loads((root / "DIAGNOSTIC_PLAN.json").read_bytes())
    out = root / "analysis"
    out.mkdir(exist_ok=False)
    (out / "groups").mkdir()
    save(out / "ANALYSIS_SOURCE.json", dict(
        plan_sha256=sha((root / "DIAGNOSTIC_PLAN.json").read_bytes()),
        files={name: sha((root / name).read_bytes()) for name in ("diagnose.py", "readback.py", "threshold_intervals.py")},
        posthoc=True, models_executed=False, source_mutation=False))
    controls = arithmetic_controls()
    summaries, all_groups, all_rows, interval_rows = {}, {}, {}, []
    for name, config in plan["sources"].items():
        verified, groups, frozen, signatures, rows = verify_study(config["execution"], config["commit"], name == "kernel")
        full_groups = {}
        compact = {}
        for key, values in sorted(groups.items()):
            record, ranges = summarize(values)
            record.update(group=key, oracle=oracle(values),
                margin_min=min(row["margin"] for row in values),
                margin_max=max(row["margin"] for row in values))
            for threshold in (-16777216, -8388608, -4194304, 0, 4194304, 8388608, 16777216):
                logged = next(row for row in frozen if str(row["ridge"]) + "/" + row["variant"] == key and row["threshold_q24"] == threshold)
                matching = [interval for interval in ranges if inside(threshold, interval)]
                require(len(matching) == 1, "actual threshold interval coverage")
                require(all(logged[k] == matching[0][k] for k in ("new_correct", "old_correct", "old_regressions")), "all grid scores vs exact intervals")
            bad = record["harmful_old_rows"]
            small = {key: value for key, value in record.items() if key != "harmful_old_rows"}
            small["harmful_old_count"] = len(bad)
            small["retention_limiting_old_rows"] = [row for row in bad if row["margin"] == record["retention_threshold_lower_bound"]]
            small["interpretation"] = ("some scalar threshold is retrospectively feasible; not an original candidate or selected model"
                if record["any_integer_feasible"] else "no scalar integer threshold can meet the gate for these fixed logged margins and branches")
            compact[key] = small
            safe = name + "-" + key.replace("/", "-").replace(".", "p")
            save(out / "groups" / (safe + ".json"), dict(summary=record, intervals=ranges, logged_unique_rows=values))
            full_groups[key] = record
            for interval in ranges:
                interval_rows.append(dict(study=name, group=key, **interval))
        for ridge in ("0.01", "0.1", "1", "10"):
            require([row["margin"] for row in groups[ridge + "/full"]] ==
                    [row["margin"] for row in groups[ridge + "/new_only"]], "mask changed router margin")
        summary = dict(**verified, grid=grid_frontier(frozen), continuous_threshold_groups=compact,
                       arithmetic_controls=controls, posthoc_diagnostic=True, newly_selected_candidate=None)
        save(out / (name.upper() + "_SUMMARY.json"), summary)
        save(out / (name.upper() + "_GRID.json"), frozen)
        save(out / (name.upper() + "_PREDICTION_SIGNATURES.json"), signatures)
        summaries[name], all_groups[name], all_rows[name] = summary, groups, rows
        print(json.dumps(dict(study=name, grid=summary["grid"],
            groups={key:{k:value[k] for k in ("maximum_new_correct_at_zero_old_regressions", "any_integer_feasible", "feasible_intervals", "minimum_old_regressions_when_new_reaches_gate")}
                    for key,value in compact.items()})), flush=True)
    require(all_rows["kernel"] == all_rows["linear"], "same observed development inputs")
    for field in ("parent_sha256", "child_sha256"):
        require(summaries["kernel"][field] == summaries["linear"][field], "same fixed branch artifact")
    oracles = {}
    for variant in ("full", "new_only"):
        reference = None
        for study, groups in all_groups.items():
            for key, rows in groups.items():
                if key.endswith("/" + variant):
                    branches = [{k:row[k] for k in ("index", "actual", "parent", "child")} for row in rows]
                    if reference is None:
                        reference = branches
                        oracles[variant] = oracle(rows)
                    require(branches == reference, "same fixed branches across both representations/all fits")
    with (out / "ALL_INTEGER_INTERVALS.csv").open("x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=("study", "group", "lower", "upper", "old_regressions", "new_correct", "old_correct"))
        writer.writeheader()
        writer.writerows(interval_rows)
    after = resource.getrusage(resource.RUSAGE_SELF)
    result = dict(schema="hepta.router-threshold-posthoc-result.v1", status="passed",
        original_studies=["linear", "kernel"], source_commits={name:summary["source"] for name,summary in summaries.items()},
        all_manifest_entries_verified={name:summary["inventory"]["entries"] for name,summary in summaries.items()},
        original_prediction_rows_verified=71680, fixed_candidate_modes_verified=448,
        retrospective_fit_variant_groups=16, exact_interval_rows=len(interval_rows),
        shared_branch_oracles=oracles, exact_shared_development_inputs=True, all_receipt_relations_verified=True,
        arithmetic_controls=controls, fresh_models_executed=False, native_tests_rerun=False,
        final_source_read=False, original_grid_unchanged=True, newly_selected_candidate=None,
        analysis_wall_seconds=time.perf_counter()-tick, analysis_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
        inference_boundary="All interval and oracle claims use the already observed development labels. They are post-hoc diagnostics, not new independent evaluation or an added selected candidate.")
    save(out / "SUMMARY.json", result)
    save(out / "MANIFEST.json", {str(path.relative_to(out)):dict(bytes=path.stat().st_size,sha256=sha(path.read_bytes()))
                               for path in sorted(out.rglob("*")) if path.is_file()})
    print(json.dumps(result), flush=True)

if __name__ == "__main__":
    main()
