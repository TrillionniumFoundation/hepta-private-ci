"""One controlled coalesced clean_d2 trajectory; baseline and graph bytes remain frozen."""
import argparse
from fractions import Fraction as F
import os
from pathlib import Path
import resource
import sys
import time

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import hcsn_io as io
import exact_async_core as core
from actual_bindings import PINS, CENTERED_PATH, metadata_contract, load_centered
from observed_point import ObservedPoint
from whole_observation_cache import WholeObservationCache
from run_contract import read_freeze, protocol_contract, admission_contract

def append_error(result, stage, error):
    result["errors"].append({"stage": stage, "error_type": type(error).__name__, "error": str(error)})

def check_complete_counts(trajectory, observed, cached):
    counts, points, reuse = trajectory["counts"], observed["counts"], cached["counts"]
    committed, diagnostics = counts["events_committed"], len(trajectory["diagnostics"])
    io.need(0 < committed <= 130 and committed % 13 == 0 and diagnostics == committed//13,
            "complete whole-epoch terminal")
    calls = 1 + committed + diagnostics
    io.need(len(trajectory["observations"]) == len(cached["records"]) == calls,
            "every logical observation has one cache request record")
    io.need(calls <= 141 and counts["events_attempted"] == committed and
            all(counts[key] == calls for key in ("observation_attempts", "oracle_attempted",
                "oracle_returned", "observations_completed")), "exact terminal core observation ledger")
    physical = reuse["miss_evaluations_attempted"]
    io.need(1 <= physical <= 28 and len(observed["points"]) == physical and
            all(reuse[key] == calls for key in ("logical_attempted", "logical_returned",
                "lookups_attempted", "lookups_completed")) and
            reuse["hits"] + physical == calls and
            all(reuse[key] == physical for key in ("misses", "miss_evaluations_returned",
                "misses_completed", "insertions_attempted", "insertions_completed")) and
            reuse["misses_failed"] == reuse["insertions_rolled_back"] == cached["evictions"] == 0 and
            cached["retained_entries"] == physical, "complete bounded serial cache ledger")
    io.need(all(points[key] == physical for key in ("entries", "point_attempted", "point_returned",
                "observer_returned", "constructors_attempted", "constructors_completed")) and
            all(points[key] == 4*physical for key in ("equity_attempted", "equity_completed",
                "first_hit_attempted", "first_hit_completed")) and
            points["selected_intervals_decoded"] == 7*physical, "observed complete physical point/method ledger")
    io.need(all(row["class_restored"] and row["status"] == "completed" for row in observed["points"]),
            "restored class after every successful call")
    for record, lookup in zip(trajectory["observations"], cached["records"]):
        index = lookup["source_miss_index"]
        io.need(type(index) is int and 0 <= index < physical, "completed cache-source point index")
        point = observed["points"][index]
        io.need(record["input_digest"] == lookup["input_digest"] == point["input_digest"] and
                record["purpose"] == lookup["purpose"] and
                lookup["context"] == trajectory["context"], "fresh logical request bound to exact complete point")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--authorization", type=Path, required=True)
    parser.add_argument("--authorization-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.perf_counter(), time.process_time()
    trajectory, observed, binding, file_io, cached = {}, {}, {}, {}, {}
    result = {"schema": "hepta.hcsn.coalesced.actual.v2", "status": "started", "goal_success": False,
        "source_freeze_sha256": args.freeze_sha256, "source_unchanged": False,
        "core_attempted": 0, "core_returned": 0, "errors": [], "artifacts": {},
        "physical_workers": 1, "logical_owners": 7, "physical_network_measured": False,
        "Hessian_calls": 0, "old_target_solver_calls": 0, "TRUTHS_files_read": 0,
        "automatic_retries": 0, "new_LLM_weights": 0, "whole_point_cache_hits": 0,
        "max_logical_observations": 141, "max_physical_graph_observations": 28}
    created, freeze, journal = False, None, None
    bound = {}
    try:
        args.out.mkdir(parents=False, exist_ok=False); created = True
        freeze, freeze_id = read_freeze(BASE, args.freeze, args.freeze_sha256, file_io)
        result["source_freeze"] = freeze_id
        cache = set(PINS) | {"FIXED_DEPENDENCIES_V1.json", "PROTOCOL_V2.json"}
        before, raw, errors = io.scan(BASE, freeze["files"], file_io, "source_before", cache=cache)
        result.update(source_before=before, source_before_errors=errors)
        io.need(not errors and len(before) == len(freeze["files"]), "complete unchanged source before")
        protocol = protocol_contract(io.parse_json(raw["PROTOCOL_V2.json"]))
        authorization, authorization_id, admitted = admission_contract(
            BASE, args.authorization, args.authorization_sha256, args.freeze_sha256, file_io)
        result.update(request_id=authorization["request_id"], authorization=authorization_id,
                      admitted_files=admitted, protocol=io.identity(raw["PROTOCOL_V2.json"]))
        bound = freeze["files"] | admitted | {
            "SOURCE_FREEZE_V2.json": freeze_id,
            "admission/ACTUAL_AUTHORIZATION_V2.json": authorization_id}
        matrix, target, context = metadata_contract(raw, binding)
        context.update(source_freeze=freeze_id, protocol=result["protocol"],
            request_id=authorization["request_id"], authorization=authorization_id,
            qualification=authorization["qualification"], root_review=authorization["root_review"])
        context["whole_observation_cache"] = {
            "capacity": 28, "retained_canonical_wire_cap": 4194304, "evictions": 0,
            "producer": "trusted serial same process", "failed_miss": "stop_without_retry",
            "key": "full exact context/profile/graph/arithmetic/precision and seven-coordinate bytes"}
        journal = io.Journal(args.out / "HCSN_JOURNAL.jsonl")
        journal({"kind": "actual_start", "request_id": authorization["request_id"],
                 "source_freeze_sha256": args.freeze_sha256})
        centered = load_centered(BASE, raw[CENTERED_PATH], binding)
        observer = ObservedPoint(centered, observed)
        cache = WholeObservationCache(observer, cached)
        arithmetic = {"source_freeze": freeze_id, "numeric_library": binding["numeric_library"],
            "endpoint_codec": freeze["files"]["exact_endpoint_codec.py"],
            "observer_wrapper": freeze["files"]["observed_point.py"],
            "cache_source": freeze["files"]["whole_observation_cache.py"]}
        def logical_observer(x, purpose):
            identity = {"context": trajectory["context"], "profile": trajectory["profile"],
                "graph": PINS, "arithmetic": arithmetic,
                "precision": {"iv_dps": 80, "iv_prec": binding["numeric_library"]["iv_prec"], "grid_bits": 48}}
            return cache.lookup(x, purpose, identity)
        result["core_attempted"] += 1
        core.run(matrix, target, logical_observer, context, trajectory, journal)
        result["core_returned"] += 1
        check_complete_counts(trajectory, observed, cached)
        io.need(trajectory["status"] in ("target_reached", "budget_exhausted"), "known core terminal")
        result["core_status"] = trajectory["status"]
        last = trajectory["diagnostics"][-1]
        result["final_bounds"] = {key: last[key] for key in (
            "epoch", "committed", "raw_observation_residuals", "transformed_intervals",
            "transformed_residual_upper", "posterior_root_distance_upper",
            "apriori_root_distance_upper", "root_tolerance_met")}
        posterior = last["posterior_root_distance_upper"]
        result["physical_parameter_distance_upper_by_coordinate"] = [
            abs(F(scale))*posterior for scale in context["coordinate_scales"]]
        result["logical_encoded_bytes"] = trajectory["logical_encoded_bytes"]
        result["logical_byte_scope"] = (
            "seven context-profile copies plus encoded queries/replies/commits; source archives, "
            "runtime transport, provider overhead and actual physical network are not measured")
        result["posterior_scope"] = (
            "fixed seven-parameter box and original clean_d2; q follows the pinned whole-box result "
            "with the declared mpmath displayed-bound guard assumption")
    except BaseException as error:
        append_error(result, "actual", error)
    finally:
        if journal is not None:
            try:
                journal.close()
            except BaseException as error:
                append_error(result, "journal_close", error)
            result["journal"] = {"entries_attempted": journal.attempted,
                "entries_completed": journal.completed, "bytes_written": journal.bytes}
        if freeze is not None:
            # Even admission failure checks the already-known source roster and freeze.
            expected = bound or (freeze["files"] | {"SOURCE_FREEZE_V2.json": result["source_freeze"]})
            after, unused, errors = io.scan(BASE, expected, file_io, "source_after")
            result.update(source_after=after, source_after_errors=errors)
            for name, error in errors.items():
                result["errors"].append({"stage": "source_after", "name": name, **error})
            result["source_unchanged"] = bool(not errors and len(after) == len(expected) and
                all(after.get(name) == record for name, record in expected.items()) and
                result.get("source_before") == freeze["files"])
        result["observed_counts"] = observed.get("counts", {})
        result["cache_counts"] = cached.get("counts", {})
        result["whole_point_cache_hits"] = cached.get("counts", {}).get("hits", 0)
        result["retained_cache_entries"] = cached.get("retained_entries", 0)
        result["retained_cache_wire_bytes"] = cached.get("retained_wire_bytes", 0)
        result["core_counts"] = trajectory.get("counts", {})
        result["real_graph_point_calls_attempted"] = observed.get("counts", {}).get("point_attempted", 0)
        result["real_graph_point_calls_returned"] = observed.get("counts", {}).get("point_returned", 0)
        result["core_status"] = trajectory.get("status", "not_started")
        result["binding"] = binding
        result["file_io"] = file_io
        result["environment"] = {"python": sys.version, "executable": sys.executable,
            "system": os.uname().sysname, "release": os.uname().release, "machine": os.uname().machine,
            "sys_platform": sys.platform, "affinity": sorted(os.sched_getaffinity(0)),
            "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
            "cpu_seconds": list(resource.getrlimit(resource.RLIMIT_CPU)),
            "file_bytes": list(resource.getrlimit(resource.RLIMIT_FSIZE))}
        if created:
            for name, value in (("CORE_TRAJECTORY.json", trajectory), ("OBSERVER_TRACE.json", observed),
                                ("CACHE_TRACE.json", cached)):
                try:
                    result["artifacts"][name] = io.write_json(args.out, name, value)
                except BaseException as error:
                    append_error(result, "artifact:" + name, error)
        cost = {"schema": "hepta.hcsn.async.child-cost.v1",
            "self_cpu_seconds_before_final_artifacts": time.process_time()-cpu,
            "wall_seconds_before_final_artifacts": time.perf_counter()-started,
            "self_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "core_body": trajectory.get("body_cost"), "numeric_import": binding.get("import_cost"),
            "cache_body_including_oracle": cached.get("cost"),
            "sum_cache_oracle_cpu_seconds": sum(x.get("oracle_cpu_seconds", 0.0) for x in cached.get("records", [])),
            "instrumented_file_read_bytes": file_io.get("instrumented_read_bytes", 0),
            "scope": "child self prefix; outer owned-child wait4 includes imports through final serialization"}
        if created:
            try:
                result["artifacts"]["HCSN_COST.json"] = io.write_json(args.out, "HCSN_COST.json", cost)
            except BaseException as error:
                append_error(result, "cost_artifact", error)
        result["goal_success"] = bool(result["source_unchanged"] and not result["errors"] and
            result["core_attempted"] == result["core_returned"] == 1 and
            trajectory.get("status") == "target_reached" and trajectory.get("root_tolerance_met") is True)
        result["status"] = ("target_reached" if result["goal_success"] else
            "budget_exhausted" if result["source_unchanged"] and not result["errors"] and
            trajectory.get("status") == "budget_exhausted" else "failed")
        try:
            io.need(created, "no fresh owned output directory")
            io.write_json(args.out, "HCSN_PUBLIC_RESULTS.json", result)
        except BaseException as error:
            result.update(status="failed", goal_success=False)
            append_error(result, "public_artifact", error)
        print(io.canonical(result).decode(), flush=True)
    return 0 if result["goal_success"] else 2 if result["status"] == "budget_exhausted" else 1

if __name__ == "__main__":
    raise SystemExit(main())

