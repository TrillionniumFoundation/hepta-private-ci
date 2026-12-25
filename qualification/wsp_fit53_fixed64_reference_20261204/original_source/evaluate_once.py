"""One fixed 64-world, eight-model evaluation; no fitting, retries, or selection."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import time
import traceback

from execution_validation import IMPLEMENTATION, PROFILE, validate
from fixed_statistics import LABELS
from new_schedule_readback import inspect_world, load_support
from sample_once import encoded, sha, snapshot, synced_new, sync_directory


def now():
    return datetime.now(timezone.utc).isoformat()


def file_pin(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024**2):
            digest.update(chunk)
    return {"path": str(path), "bytes": path.stat().st_size, "sha256": digest.hexdigest()}


def configure(limits, cpu):
    assert cpu in os.sched_getaffinity(0)
    os.sched_setaffinity(0, {cpu})
    resource.setrlimit(resource.RLIMIT_AS, (limits["memory_bytes"], limits["memory_bytes"]))
    resource.setrlimit(resource.RLIMIT_CPU, (limits["cpu_seconds"], limits["cpu_seconds"]+2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    def fail(signum, frame):
        raise TimeoutError("fixed runner resource deadline signal " + str(signum))

    signal.signal(signal.SIGALRM, fail)
    signal.signal(signal.SIGXCPU, fail)
    signal.setitimer(signal.ITIMER_REAL, limits["wall_seconds"])


def run_child(binary, request, prefix, limits, deadline):
    assert len(request) <= limits["maximum_request_bytes"]
    request_path = prefix.with_suffix(".request.json")
    response_path = prefix.with_suffix(".response.json")
    stderr_path = prefix.with_suffix(".stderr")
    synced_new(request_path, request)
    record = {"request": file_pin(request_path), "started_utc": now(),
              "response": None, "stderr": None, "cleanup": [], "runtime_called": False}
    start, cpu_before = time.monotonic(), resource.getrusage(resource.RUSAGE_CHILDREN)

    def child_limits():
        n = limits["per_child_cpu_seconds"]
        resource.setrlimit(resource.RLIMIT_CPU, (n, n+1))
        resource.setrlimit(resource.RLIMIT_FSIZE, (limits["maximum_raw_response_bytes"],)*2)

    process = None
    try:
        with request_path.open("rb") as source, response_path.open("xb") as out, stderr_path.open("xb") as err:
            process = subprocess.Popen([str(binary)], stdin=source, stdout=out, stderr=err,
                                       close_fds=True, preexec_fn=child_limits)
            record["runtime_called"] = True
            try:
                remaining = deadline-time.monotonic()
                assert remaining > 0
                record["exit_code"] = process.wait(timeout=min(limits["per_child_wall_seconds"], remaining))
            finally:
                if process.poll() is None:
                    process.terminate()
                    record["cleanup"].append("TERM sent to owned reader PID")
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        record["cleanup"].append("KILL sent to owned reader PID")
                        process.wait(timeout=5)
                    record["cleanup"].append("owned reader reaped")
                for stream in (out, err):
                    stream.flush()
                    os.fsync(stream.fileno())
        record["response"], record["stderr"] = file_pin(response_path), file_pin(stderr_path)
        assert record["response"]["bytes"] <= limits["maximum_raw_response_bytes"]
        assert record["stderr"]["bytes"] <= 65536
        assert record["exit_code"] == 0, stderr_path.read_text(errors="replace")[:2000]
        raw = response_path.read_bytes()
        value = json.loads(raw)
        assert value["request_sha256"] == sha(request)
        return value, record
    except BaseException as error:
        record["failure"] = type(error).__name__ + ": " + str(error)
        for key, path in (("response", response_path), ("stderr", stderr_path)):
            if path.exists():
                record[key] = file_pin(path)
        raise
    finally:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record.update(wall_seconds=time.monotonic()-start, finished_utc=now(),
                      child_cpu_seconds=after.ru_utime+after.ru_stime-cpu_before.ru_utime-cpu_before.ru_stime)
        synced_new(prefix.with_suffix(".call.json"), encoded(record)+b"\n")


def validate_response(value, request, inputs, scheduled):
    assert value["schema"] == "hepta.fit53-fixed-reference-native-reader.v1"
    assert value["profile"] == PROFILE
    assert value["source_identity"]["implementation_sha256"] == IMPLEMENTATION
    for name in ("original", "candidate", "environment_reference"):
        assert value[name+"_sha256"] == request["expected_"+name+"_sha256"]
    for name in ("artifacts_published", "production_eligible", "effect_authorized", "incumbent_adoption", "actual_priced_net_claimed"):
        assert value[name] is False
    assert value["new_worlds_drawn"] == value["optimizer_calls"] == 0
    quality = value["quality"]
    assert quality["profile"] == PROFILE
    assert quality["complete_requested_cohort_evaluated"] is True
    assert quality["worlds_checked"] == quality["worlds_requested"] == 2
    assert len(value["worlds"]) == len(quality["worlds"]) == 2
    assert quality["environment_reference_sha256"] == inputs["artifacts"]["environment_reference"]["sha256"]
    assert quality["environment_changed_by_candidate"] is False
    assert quality["same_law_permutation_proof_used"] is False
    for index, (audit, result, world) in enumerate(zip(value["worlds"], quality["worlds"], scheduled, strict=True)):
        assert audit["public_sha256"] == result["public_sha256"] == world["public_json_sha256"]
        assert audit["world_id"] == result["world_id"] == world["public"]["id"]
        assert len(audit["rows"]) == result["states_checked"] == result["states_enumerated"]
        assert 0 < len(audit["rows"]) <= 20000
        assert audit["environment_graph_sha256"] == result["environment_graph_sha256"]
        assert result["environment_reference_sha256"] == quality["environment_reference_sha256"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execution-freeze", type=Path, required=True)
    parser.add_argument("--expected-execution-freeze-sha256", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    frozen = validate(root, args.execution_freeze, args.expected_execution_freeze_sha256)
    freeze_raw, freeze, inputs, captures, artifacts = frozen
    limits = freeze["limits"]
    assert tuple(inputs["model_order"]) == LABELS
    output = Path(freeze["output_directory"])
    assert output.is_dir()
    complete = json.loads((output/"DRAW_COMPLETE.json").read_bytes())
    assert complete["status"] == "complete"
    schedules_raw = (output/"SCHEDULES.json").read_bytes()
    assert sha(schedules_raw) == complete["schedule_sha256"]
    assert len(schedules_raw) == complete["schedule_bytes"]
    schedules = json.loads(schedules_raw)
    assert schedules["execution_freeze_sha256"] == sha(freeze_raw)
    assert len(schedules["worlds"]) == 64
    worlds = {(w["domain"], w["ordinal"]): w for w in schedules["worlds"]}
    assert set(worlds) == {(d, i) for d in ("iid", "ood") for i in range(32)}
    assert len({w["schedule13_sha256"] for w in worlds.values()}) == 64
    for row in worlds.values():
        raw = encoded(row["public"])+b"\n"
        assert sha(raw) == row["public_json_sha256"] and len(raw) == row["public_json_bytes"]
    os.umask(0o077)
    evaluation = output/"evaluation"
    evaluation.mkdir(mode=0o700)
    started = time.monotonic()
    deadline = started+limits["wall_seconds"]
    report = {"schema": "hepta-fit53-new-schedule-evaluation-v1", "status": "RUNNING",
              "started_utc": now(), "execution_freeze_sha256": sha(freeze_raw),
              "schedule_manifest_sha256": sha(schedules_raw), "model_sha256": inputs["model_sha256"],
              "environment_reference_sha256": inputs["artifacts"]["environment_reference"]["sha256"],
              "fully_completed": False, "worlds": [], "native_calls": [], "failures": [],
              "parameter_fits": 0, "model_selection": False, "quality_rejections_skipped": False,
              "cpu_provider": "existing authorized ROG Linux single CPU; no new cloud allocation",
              "effect_authorized": False, "live_source_modified": False}
    synced_new(evaluation/"EVALUATION_STARTED.json", encoded(report)+b"\n")
    sync_directory(evaluation)
    evidence_bytes = 0
    try:
        configure(limits, freeze["cpu_affinity"])
        d, r = load_support(artifacts)
        packet = json.loads(captures["environment_reference"])
        baseline = captures["model_"+LABELS[0]]
        common = {"profile": PROFILE, "expected_implementation_sha256": IMPLEMENTATION,
                  "original_json": baseline.decode(), "expected_original_sha256": sha(baseline),
                  "environment_reference_json": captures["environment_reference"].decode(),
                  "expected_environment_reference_sha256": sha(captures["environment_reference"])}
        batches = json.loads(artifacts["invocation_contract"])["batches"]
        for batch_index, batch in enumerate(batches):
            assert time.monotonic() < deadline
            selected = [worlds[(batch["domain"], i)] for i in batch["ordinals"]]
            request_worlds = [{"public_json": (encoded(w["public"])+b"\n").decode(),
                              "expected_public_sha256": w["public_json_sha256"]} for w in selected]
            responses = {}
            for label in LABELS:
                request = dict(common, candidate_json=captures["model_"+label].decode(),
                               expected_candidate_sha256=inputs["model_sha256"][label], worlds=request_worlds)
                assert evidence_bytes+limits["maximum_request_bytes"]+limits["maximum_raw_response_bytes"] < limits["maximum_evidence_bytes"]
                prefix = evaluation/f"batch_{batch_index:02d}_{label}"
                try:
                    value, call = run_child(Path(freeze["execution_artifacts"]["reader_binary"]["path"]),
                                            encoded(request)+b"\n", prefix, limits, deadline)
                    validate_response(value, request, inputs, selected)
                    responses[label] = value
                    call.update(batch=batch_index, domain=batch["domain"], ordinals=batch["ordinals"], model=label)
                    report["native_calls"].append(call)
                except Exception as error:
                    report["failures"].append({"batch": batch_index, "model": label,
                                               "kind": "execution_or_integrity", "error": repr(error)})
                    # Keep this pair and try the remaining fixed requests once.
                    # Missing results will prohibit final population statistics.
                finally:
                    evidence_bytes = sum(path.stat().st_size for path in evaluation.iterdir() if path.is_file())
                    assert evidence_bytes < limits["maximum_evidence_bytes"]
            if set(responses) != set(LABELS):
                continue
            for i, selected_world in enumerate(selected):
                try:
                    result = inspect_world(d, r, packet, selected_world["public"],
                                           {label: value["worlds"][i] for label, value in responses.items()},
                                           {label: value["quality"]["worlds"][i] for label, value in responses.items()}, deadline)
                    detail = encoded(result)+b"\n"
                    assert evidence_bytes+len(detail) < limits["maximum_evidence_bytes"]
                    path = evaluation/f"{selected_world['domain']}_{selected_world['ordinal']:02d}_independent.json"
                    synced_new(path, detail)
                    evidence_bytes += len(detail)
                    result.pop("all_state_values_and_deltas")
                    result.update({k: selected_world[k] for k in ("domain", "ordinal", "schedule13_sha256", "public_json_sha256")})
                    result.update(all_requested_models_evaluated=True, independent_environment_law_verified=True,
                                  independent_detail=file_pin(path))
                    report["worlds"].append(result)
                except Exception as error:
                    report["failures"].append({"batch": batch_index, "domain": selected_world["domain"],
                                               "ordinal": selected_world["ordinal"], "kind": "independent_readback",
                                               "error": repr(error), "traceback": traceback.format_exc()})
            synced_new(evaluation/f"batch_{batch_index:02d}.complete.json", encoded({
                "batch": batch_index, "successful_native_calls": len(responses),
                "completed_worlds_so_far": len(report["worlds"]), "failures_so_far": len(report["failures"]),
                "wall_seconds": time.monotonic()-started})+b"\n")
            print(json.dumps({"batch_completed": batch_index, "worlds_completed": len(report["worlds"]),
                              "failures": len(report["failures"])}), flush=True)
        final = validate(root, args.execution_freeze, args.expected_execution_freeze_sha256)
        assert final[0] == freeze_raw and final[3] == captures and final[4] == artifacts
        assert (output/"SCHEDULES.json").read_bytes() == schedules_raw
        assert len(report["native_calls"]) == 256 and len(report["worlds"]) == 64 and not report["failures"]
        report.update(status="COMPLETE", fully_completed=True, all_sources_inputs_revalidated=True)
    except BaseException as error:
        report.update(status="INCOMPLETE_OR_VERIFICATION_FAILED", terminal_error=repr(error), traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        report.update(finished_utc=now(), wall_seconds=time.monotonic()-started,
                      self_cpu_seconds=time.process_time(), evidence_bytes_accounted=evidence_bytes,
                      child_cpu_seconds=usage.ru_utime+usage.ru_stime, peak_child_rss_kib=usage.ru_maxrss)
        synced_new(evaluation/"RESULTS.json", encoded(report)+b"\n")
        sync_directory(evaluation)
        print(json.dumps({"status": report["status"], "worlds": len(report["worlds"]),
                          "native_calls": len(report["native_calls"]), "failures": len(report["failures"]),
                          "result": file_pin(evaluation/"RESULTS.json"), "wall_seconds": report["wall_seconds"]}), flush=True)
    if not report["fully_completed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
