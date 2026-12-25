"""Extract saved terminal counters. No model/compiler/native imports or rerun."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--execution", type=Path, required=True)
    parser.add_argument("--run-manifest-sha256", required=True)
    parser.add_argument("--execution-manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run_manifest = (args.run / "MANIFEST.json").read_bytes()
    execution_manifest = (args.execution / "MANIFEST.json").read_bytes()
    assert identity(run_manifest)["sha256"] == args.run_manifest_sha256
    assert identity(execution_manifest)["sha256"] == args.execution_manifest_sha256
    members = json.loads(run_manifest)
    assert members["output_complete"] is True and "MANIFEST.json" not in members["files"]
    def read(name):
        raw = (args.run / name).read_bytes()
        assert identity(raw) == members["files"][name]
        return json.loads(raw)
    outer, all_stages = read("RESULT.json"), read("qualification/RESULT.json")
    assert outer["passed"] and outer["exit_code"] == outer["driver_exit_code"] == 0
    assert outer["descendant_cleanup"]["complete"] and outer["descendant_cleanup"]["final_waitid"] == "ECHILD"
    assert outer["descendant_cleanup"]["observed"] == [] and outer["timed_out"] is False
    execution_raw = (args.execution / "OUTER_TERMINAL.json").read_bytes()
    assert identity(execution_raw) == json.loads(execution_manifest)["OUTER_TERMINAL.json"]
    execution = json.loads(execution_raw)
    assert execution["passed"] and execution["outer_process_exit_code"] == 0
    totals, routes, profiles, libraries, stage_rows = Counter(), Counter(), {}, {}, {}
    for name in all_stages["plan"]["profile_ids"]:
        row = read(f"qualification/artifacts/paths/{name}/RESULT.json")
        assert row["passed"] and row["closed_catalog_unchanged"]
        totals.update(row["counts"])
        routes.update(row["route_counts"])
        profiles[name] = {key: row[key] for key in ("counts", "route_counts", "input_headers", "elapsed_seconds")}
        profiles[name]["loaded_checkpoint_arrays"] = len(row["loaded_arrays"])
        built = read(f"qualification/artifacts/build/{name}/RESULT.json")
        libraries[name] = built["artifacts"]["shared"]
    for phase, actor in all_stages["completed"]:
        terminal = read(f"qualification/owned/{phase}/{actor}/RESULT.json")
        dispatched = read(f"qualification/dispatch/{phase}/{actor}/COMPLETION.json")
        assert terminal["passed"] and terminal["driver_exit_code"] == terminal["exit_code"] == 0
        assert terminal["descendant_cleanup"]["complete"] and terminal["descendant_cleanup"]["observed"] == []
        assert terminal["descendant_cleanup"]["final_waitid"] == "ECHILD" and dispatched["wrapper_exit_code"] == 0
        stage_rows.setdefault(phase, []).append(terminal["elapsed_seconds"])
    assert len(profiles) == 18 and sum(map(len, stage_rows.values())) == 55
    assert totals["requests"] == 1080 and totals["admission_refusals"] == 288 and totals["actual_paths"] == 792
    assert sum(routes.values()) == 792 and totals["native_policy_calls"] == totals["strict_action_decisions"] == 1318
    assert outer["identity_before"] == outer["identity_after"] and len(outer["identity_before"]["identity"]) == 129
    summary = dict(schema="hepta.quantized-native.public-summary.v1", passed=True,
        summary_scope="saved JSON counter extraction; not an independent arithmetic re-audit",
        summary_source_sha256=identity(Path(__file__).read_bytes())["sha256"],
        source_publication=outer["publication"], source_freeze_sha256=outer["identity_before"]["source_freeze_sha256"],
        native_source_freeze_sha256=outer["identity_before"]["identity"]["native/SOURCE_FREEZE.json"]["sha256"],
        source_identity_count=129, source_identity_unchanged=True, raw_result=members["files"]["RESULT.json"],
        raw_run_manifest=identity(run_manifest), raw_execution_manifest=identity(execution_manifest),
        raw_execution_terminal=identity(execution_raw), raw_member_count=len(members["files"]),
        raw_member_bytes=sum(v["bytes"] for v in members["files"].values()),
        scientific_counts=outer["scientific_counts"], path_totals=dict(totals),
        routes={name or "STOP": routes[name] for name in ("", "T", "I", "TI", "IT")},
        budgets=all_stages["plan"]["budgets"], coordinates=all_stages["plan"]["coordinates"],
        reused_training_input_ids=[1059, 205], path_profiles=profiles, native_shared_artifacts=libraries,
        timing=dict(outer_wall_seconds=outer["elapsed_seconds"], collected_process_seconds=execution["elapsed_seconds"],
            owned_stage_seconds={name: dict(count=len(v), total_seconds=sum(v)) for name, v in stage_rows.items()},
            deployment_benchmark=False, includes_qualification_diagnostics=True),
        coverage=dict(path_ambiguous_f64_fallbacks=0, path_outside_fast_domain_fallbacks=0,
            visited_routes=["STOP", "T", "TI"], unvisited_routes=["I", "IT"],
            old_f64_comparison_scope="same visited feature vector and same 576-responsibility menu",
            universal_old_f64_equivalence=False, softmax_probability_equivalence=False,
            full_generator_native=False, generator_arithmetic="F64", training=False,
            targets_read=False, validation_or_test_or_external_read=False,
            quality_evaluation=False, new_generalization_evidence=False))
    args.output.mkdir(parents=True, exist_ok=True)
    for name, data in (("RAW_RUN_MANIFEST.json", run_manifest), ("RAW_EXECUTION_MANIFEST.json", execution_manifest),
                       ("RESULTS.json", (json.dumps(summary, indent=2, sort_keys=True) + "\n").encode())):
        with (args.output / name).open("xb") as handle:
            handle.write(data)
    print(json.dumps(dict(passed=True, saved_counter_extraction=True, model_or_native_rerun=False,
                         results=identity((args.output / "RESULTS.json").read_bytes())), sort_keys=True))


if __name__ == "__main__":
    main()
