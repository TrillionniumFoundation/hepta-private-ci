"""Exact saved-byte reconciliation for one failed PEN H. No model, exp or fit API."""
import hashlib
import json

JOB = "1a2b1adfb7d-d253-2e25b"
SCIENCE_ROOT = "/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1/science_numpy_v1"
SOURCE_ROOT = "/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1/source_numpy_v1"
ERROR = dict(message="actual_Owner_receipt_full_join",
             stage="Owner_output_inventory", type="ValueError")
PHASES = (("teacher", 16, 80, 1280), ("test", 8, 128, 1024))

def need(ok, why):
    if not ok:
        raise ValueError(why)

def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

def _pairs(items):
    obj = {}
    for key, value in items:
        need(key not in obj, "duplicate_json_key")
        obj[key] = value
    return obj

def _constant(value):
    raise ValueError("nonfinite_json_constant:" + value)

def decode(raw):
    need(type(raw) is bytes, "raw_bytes_required")
    return json.loads(raw, object_pairs_hook=_pairs, parse_constant=_constant)

def phase_names(phase, count):
    return [f"{phase}_{i:02}.jsonl" for i in range(count)]

def names():
    value = {"DATA_RECEIPT.json", "FIT.json", "QUALITY.json", "RESULT.json",
             "critic.bin", "MANIFEST.json"}
    value.update(phase_names("teacher", 16))
    value.update(phase_names("test", 8))
    value.update("commands/" + phase + "." + suffix
                 for phase in ("teacher", "test")
                 for suffix in ("argv.json", "stdin.bin", "stderr.bin", "receipt.json"))
    return value

def reconcile(files, spec, status_raw, prefix_raw, record, checkpoint):
    record.update(schema="hepta.pen-pair.saved-reconciliation.v1", reconciled=False,
                  original_H_exit_code=1, original_quality_passed=False,
                  whole_experiment_accepted=False, automatic_model_replay=False,
                  complete_files=[], complete_phases=[], receipt_differences=[],
                  model_calls=0, Owner_calls=0, fit_calls=0, exp_calls=0)
    need(set(files) == set(spec["members"]) == names() and len(files) == 38,
         "exact_thirty_native_science_plus_eight_Owner_files")
    for name in sorted(files):
        checkpoint()
        need(pin(files[name]) == spec["members"][name]["pin"],
             "whole_original_pin:" + name)
        record["complete_files"].append(name)
    need(pin(status_raw) == spec["provenance_files"]["ORIGINAL_H_STATUS.json"] and
         pin(prefix_raw) == spec["provenance_files"]["ORIGINAL_ROOT_PREFIX_SCOPE.json"],
         "original_failed_H_evidence_pins")
    status, prefix = decode(status_raw), decode(prefix_raw)
    need(status["job_id"] == JOB and status["exit_code"] == 1 and
         status["state"] == "failed" and status["output_complete"] is True and
         status["output_durable"] is True and status["terminal_publication_confirmed"] is True and
         status["cancelled"] is False and status["timed_out"] is False and
         status["log_synced"] == {"stderr": True, "stdout": True} and
         status["log_truncated"] == {"stderr": False, "stdout": False} and
         status["log_errors"] == {"stderr": None, "stdout": None},
         "original_terminal_failure_not_reclassified")
    need(prefix["H_job"] == JOB and prefix["H_exit_code"] == 1 and
         prefix["quality_passed"] is False and prefix["whole_experiment_accepted"] is False and
         prefix["entry_cleanup"] == [ERROR], "original_published_negative_scope")
    manifest, result = decode(files["MANIFEST.json"]), decode(files["RESULT.json"])
    need(manifest["schema"] == "hepta.pen-pair.science-manifest.v1" and
         manifest["completed"] is False and manifest["quality_passed"] is False and
         manifest["command_files"] == {} and
         set(manifest["files"]) == names() - {"MANIFEST.json"} -
         {n for n in names() if n.startswith("commands/")} and len(manifest["files"]) == 29,
         "original_failed_manifest_unchanged")
    need(all(manifest["files"][n] == pin(files[n]) for n in manifest["files"]),
         "all_twenty_nine_manifest_members")
    need(result["schema"] == "hepta.pen-pair.science-result.v1" and
         result["completed"] is False and result["all_fixed_work_returned"] is True and
         result["quality_passed"] is False and result["first_error"] is None and
         result["cleanup_errors"] == [] and result["byte_cleanup"] == [] and
         result["entry"]["entry_error"] is None and result["entry"]["entry_cleanup"] == [ERROR],
         "only_the_known_entry_cleanup_failure")
    need(result["entry"]["source_freeze"] == spec["original_source_freeze"],
         "original_science_source_binding")
    q = result["qualification"]
    need(q["testsRun"] == 8 and q["started"] == q["names"] and len(q["names"]) == 8 and
         not any(q[k] for k in ("errors", "failures", "skipped", "expectedFailures",
                               "unexpectedSuccesses")), "original_eight_not_replayed")
    need(result["work_summary"]["native_sessions"] == 5888 and
         result["work_summary"]["point_steps"] == 35328 and
         result["work_summary"]["paid_heads"] == 5888 and
         result["work_summary"]["ridge_solves"] == 1 and
         result["work_summary"]["certified_exp_calls"] == 2 and
         result["exp_work"]["completed"] is True and
         result["exp_work"]["reward_moment_exp_started"] ==
         result["exp_work"]["reward_moment_exp_returned"] == 2,
         "original_complete_work_counts")
    quality, fit = decode(files["QUALITY.json"]), decode(files["FIT.json"])
    need(quality["quality_passed"] is False and result["quality"] == pin(files["QUALITY.json"]) and
         result["fit"] == pin(files["FIT.json"]) and fit["artifact"] == pin(files["critic.bin"]),
         "unchanged_negative_quality_and_frozen_fit")
    attempts = result["output_work"]["attempts"]
    need(len(attempts) == 28 and len({a["name"] for a in attempts}) == 28 and
         all(a["complete"] is True and a["pin"] == manifest["files"][a["name"]]
             for a in attempts) and
         {a["name"] for a in attempts} == set(manifest["files"]) - {"RESULT.json"},
         "all_original_saved_output_attempts")
    final_disk = result["disk"]
    need(len(final_disk["samples"]) == 2 and
         all(s["complete"] is True and s["first_error"] is None and s["root"] == SCIENCE_ROOT
             for s in final_disk["samples"]), "original_final_two_samples")
    last = final_disk["samples"][1]
    need(last["started_ns"] >= final_disk["samples"][0]["completed_ns"] and
         last["completed_ns"] >= last["started_ns"], "completed_final_sample_order")
    for phase, count, per, total in PHASES:
        checkpoint()
        owner = decode(files[f"commands/{phase}.receipt.json"])
        current = result[phase]["receipt"]
        need(result[phase]["started"] is result[phase]["completed"] is True and
             owner["schema"] == "ndu.owner.cargo-build-command.v3" and
             owner["returncode"] == 0 and all(owner[k] is True for k in
                 ("passed", "started", "wait_returned", "waitpid_ECHILD", "process_group_absent")) and
             owner["eof"] == {"stdout": True, "stderr": True} and
             owner["first_error"] is owner["cleanup_error"] is None and
             owner["stdout_is_materialized_blob_stream"] is True and
             owner["retained_log_bytes"]["stdout"] == 0, "original_closed_Owner:" + phase)
        old_samples = owner["disk_measurement"]["samples"]
        need(len(old_samples) == 1 and current["disk_measurement"] == final_disk and
             old_samples == final_disk["samples"][:1], "one_appended_sample:" + phase)
        comparison = decode(files[f"commands/{phase}.receipt.json"])
        comparison["disk_measurement"]["samples"] = final_disk["samples"]
        need(comparison == current, "no_other_receipt_difference:" + phase)
        record["receipt_differences"].append(dict(
            phase=phase, path=".disk_measurement.samples.length",
            original=1, in_RESULT=2, appended_sample=last))
        argv = decode(files[f"commands/{phase}.argv.json"])
        request = files[f"commands/{phase}.stdin.bin"]
        need(argv == dict(argv=owner["argv"], cwd=SOURCE_ROOT, stdin_bytes=len(request),
             stdin_sha256=pin(request)["sha256"], environment_values_not_published=True) and
             result[phase]["request"] == pin(request) and
             owner["argv"][-2:] == ["--stdin-sha256", pin(request)["sha256"]],
             "original_Owner_request_join:" + phase)
        stderr = files[f"commands/{phase}.stderr.bin"]
        need(pin(stderr) == dict(bytes=owner["observed_bytes"]["stderr"],
             sha256=owner["observed_sha256"]["stderr"]) and
             len(stderr) == owner["retained_log_bytes"]["stderr"] == 0,
             "complete_original_stderr:" + phase)
        sink = result[phase]["sink"]
        wanted = phase_names(phase, count)
        need(sink["complete"] is True and sink["first_error"] is None and
             sink["records"] == total and sink["files"] ==
             [dict(name=n, pin=pin(files[n])) for n in wanted],
             "whole_original_shard_inventory:" + phase)
        digest, size, observed = hashlib.sha256(), 0, 0
        for name in wanted:
            checkpoint()
            raw = files[name]
            digest.update(raw)
            size += len(raw)
            lines = raw.splitlines(keepends=True)
            need(len(lines) == per, "exact_rows_in_original_shard")
            for line in lines:
                need(line.endswith(b"\n") and len(line) <= 16384,
                     "bounded_original_native_line")
                value = decode(line)
                need(value["schema"] == "hepta.pen-pair.native-row.v1" and value["phase"] == phase and
                     value["index"] == (observed if phase == "teacher" else observed // 4) and
                     (phase == "teacher" or value["arm"] == observed % 4),
                     "fixed_original_native_row_order")
                observed += 1
        footer = bytes.fromhex(sink["footer_raw_hex"])
        need(footer.hex() == sink["footer_raw_hex"] and 0 < len(footer) <= 16384 and
             footer.endswith(b"\n") and decode(footer) == sink["footer"] and
             sink["footer"]["schema"] == "hepta.pen-pair.native-complete.v1" and
             sink["footer"]["phase"] == phase and sink["footer"]["records"] == total and
             sink["footer"]["request_sha256"] == pin(request)["sha256"],
             "original_footer_bytes_not_reserialized")
        digest.update(footer)
        size += len(footer)
        stream_pin = dict(bytes=size, sha256=digest.hexdigest())
        need(observed == total and stream_pin == sink["delivered_stdout_pin"] and
             stream_pin == dict(bytes=owner["observed_bytes"]["stdout"],
                                sha256=owner["observed_sha256"]["stdout"]),
             "all_shards_plus_raw_footer_equal_original_stdout:" + phase)
        record["complete_phases"].append(dict(phase=phase, rows=observed,
                                              reconstructed_stdout=stream_pin))
    record.update(reconciled=True, original_work_summary=result["work_summary"],
                  certified_output_bytes_unchanged=True,
                  source_of_quality="original QUALITY.json only; no recomputation",
                  semantic_model_revalidation=False)
    return record
