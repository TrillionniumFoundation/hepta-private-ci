"""Arithmetic and identity review of saved profile v2; no model or scientific replay."""
import hashlib
import json
from pathlib import Path
import sys


def identity(path):
    data = path.read_bytes()
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def read(path):
    return json.loads(path.read_text())


def main():
    family = Path(sys.argv[1])
    own = Path(__file__).resolve().parent
    profile_dir = family/"native/operator_profile_v2"
    run = profile_dir/"run_v1"
    worker = read(run/"WORKER_RESULTS.json")
    profile = read(run/"PROFILE.json")
    supervisor = read(run/"RESULTS.json")
    actual = read(run/"actual_results/RESULTS.json")
    reference_dir = family/"audit/actual_review_v1/view"
    original = read(reference_dir/"RESULTS.json")
    stats = profile["stats"]
    checks = {
        "supervisor_success": supervisor["all_checks_passed"] is True,
        "one_launch_no_retry": supervisor["child_launches"] == 1 and supervisor["automatic_retries"] == 0,
        "science_success": actual["completed"] and actual["all_scientific_checks"],
        "science_equivalence": worker["equivalence"]["all_equal"],
        "array_count_130": len(worker["equivalence"]["saved_array_equalities"]) == 130,
        "summary_count_28": len(worker["equivalence"]["checks"]) == 28,
        "profile_complete": profile["complete"] and not profile["errors"],
        "boundary_complete": profile["load_boundary"]["complete"],
        "no_load_profile_events": profile["load_boundary"]["observer_events_before_activation"] == 0,
        "all_expected_counts": all(worker["profile_count_checks"].values()),
        "closed_frames": profile["open_observed_calls"] == 0 and profile["open_c_calls"] == 0,
        "no_hooks_or_replacement": profile["model_hooks_installed"] == 0 and profile["scientific_functions_replaced"] == 0,
    }
    for name, item in stats.items():
        checks["partition/"+name] = (item["inclusive_wall_ns"] ==
            item["self_wall_ns"]+item["measured_child_wall_ns"] and item["self_wall_ns"] >= 0)
        checks["return_count/"+name] = item["calls_started"] == item["return_events"]
    observation_names = ["backbone_forward", "head_forward", "f32_tensor_numpy_view",
                         "f32_numpy_output_copy", "observation"]
    observation_parts = {n: stats[n]["self_wall_ns"] for n in observation_names}
    checks["observation_partition_exact_ns"] = (
        sum(observation_parts.values()) == stats["observation"]["inclusive_wall_ns"])
    field_names = ["field_timer_envelope", "field_apply", "field_coordinates"]
    field_parts = {n: stats[n]["self_wall_ns"] for n in field_names}
    checks["field_partition_exact_ns"] = (
        sum(field_parts.values()) == stats["field_timer_envelope"]["inclusive_wall_ns"])
    groups = {
        "model_observation_total": sum(observation_parts.values()),
        "field_timer_envelope_total": sum(field_parts.values()),
        "statistics_and_metrics": sum(stats[n]["self_wall_ns"] for n in
            ["parent_statistics", "panel_metrics", "path_metrics", "compact_actual"]),
        "npz_save_after_load": stats["save_npz"]["self_wall_ns"],
        "save_observation_other": stats["save_observation"]["self_wall_ns"],
        "result_json_write": stats["write_result_json"]["self_wall_ns"],
    }
    measured_ns = sum(s["self_wall_ns"] for s in stats.values())
    checks["disjoint_group_sum_exact_ns"] = sum(groups.values()) == measured_ns
    load_ns = profile["load_boundary"]["load_wall_ns"]
    uncovered_seconds = worker["wall_seconds"] - (load_ns+measured_ns)/1e9
    checks["worker_uncovered_nonnegative"] = uncovered_seconds >= 0
    retained = supervisor["retained_files"]
    for name, item in retained.items():
        checks["retained_identity/"+name] = identity(run/name) == item
    scientific_files = {p.name: identity(p) for p in sorted((run/"actual_results").iterdir())
                        if p.is_file()}
    reference_byte_equalities = {name: identity(reference_dir/name) == item
        for name, item in scientific_files.items() if name != "RESULTS.json"}
    checks["all_twelve_unchanged_archive_files"] = (
        len(reference_byte_equalities) == 12 and all(reference_byte_equalities.values()))
    assert all(checks.values()), [k for k,v in checks.items() if not v]
    inputs = {str(p.relative_to(family)): identity(p) for p in [
        run/"PROFILE.json",run/"WORKER_RESULTS.json",run/"RESULTS.json",
        run/"actual_results/RESULTS.json",reference_dir/"RESULTS.json",
        profile_dir/"SOURCE_MANIFEST.json"]}
    result = {
        "schema":"pft.operator-profile.saved-analysis.v1",
        "completed":True,"all_checks_passed":True,"checks":checks,
        "inputs":inputs,"analysis_source":identity(Path(__file__)),
        "scientific_replays_by_this_analysis":0,
        "all_times_are_observed_not_uninstrumented":True,
        "observation_parts_ns":observation_parts,
        "observation_parts_percent":{n:100*x/stats["observation"]["inclusive_wall_ns"]
                                     for n,x in observation_parts.items()},
        "field_parts_ns":field_parts,
        "nonoverlapping_measured_groups_ns":groups,
        "nonoverlapping_measured_total_ns":measured_ns,
        "load_boundary_ns":load_ns,
        "worker_uncovered_seconds":uncovered_seconds,
        "worker_uncovered_meaning":"All worker time outside measured intervals and loader boundary; includes setup, unmeasured Python, observer, equivalence checks and bookkeeping, not pure model compute.",
        "worker_wall_seconds":worker["wall_seconds"],
        "worker_cpu_seconds":worker["cpu_seconds"],
        "worker_maximum_rss_kib":worker["maximum_rss_kib"],
        "supervisor_wall_seconds":supervisor["wall_seconds"],
        "scientific_driver_wall_seconds":actual["wall_seconds"],
        "scientific_driver_cpu_seconds":actual["cpu_seconds"],
        "scientific_driver_wall_excludes_late_result_json_writes":True,
        "model_counts":actual["model_counts"],"field_cost":actual["field_cost"],
        "events":profile["events"],"callback_self_wall_ns":profile["callback_self_wall_ns"],
        "callback_time_may_not_be_subtracted_to_estimate_unobserved_runtime":True,
        "actual_phases":actual["phases"],
        "scientific_files":scientific_files,
        "reference_file_byte_equalities":reference_byte_equalities,
        "original_unprofiled_run":{
            "result_identity":identity(reference_dir/"RESULTS.json"),
            "wall_seconds":original["wall_seconds"],
            "field_seconds":original["field_cost"]["wall_seconds"],
            "field_fraction":original["field_cost"]["wall_seconds"]/original["wall_seconds"],
            "perfect_field_elimination_upper_speed_factor":original["wall_seconds"]/
                (original["wall_seconds"]-original["field_cost"]["wall_seconds"]),
            "bound_scope":"Same old trace with all other costs fixed; not a measured speedup.",
        },
    }
    (own/"ANALYSIS.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    (own/"ACTUAL_PUBLIC_ARTIFACTS.json").write_text(json.dumps({
        "schema":"pft.operator-profile-v2.actual-public-artifacts.v1",
        "base_directory":"../run_v1/actual_results",
        "files":scientific_files},indent=2,sort_keys=True)+"\n")
    print(json.dumps({"completed":True,"check_count":len(checks),
        "measured_ns":measured_ns,"load_ns":load_ns,
        "worker_uncovered_seconds":uncovered_seconds,
        "outputs":{n:identity(own/n) for n in ["ANALYSIS.json","ACTUAL_PUBLIC_ARTIFACTS.json"]}}))


if __name__ == "__main__":
    main()
