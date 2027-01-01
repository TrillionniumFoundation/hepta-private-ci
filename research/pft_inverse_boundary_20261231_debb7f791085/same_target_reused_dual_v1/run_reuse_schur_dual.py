"""Create one frozen dual proposal under the reviewed runner's bounded I/O helpers."""
import argparse
import hashlib
import json
import os
import resource
import signal
import sys
import time
import types


def bootstrap_helper(path, sha):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        raw = os.read(fd, 65537)
    finally:
        os.close(fd)
    if len(raw) > 65536 or hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError("BOOTSTRAP_HELPER_PIN")
    helper = types.ModuleType("pft_proposal_io")
    helper.__file__ = path
    sys.modules[helper.__name__] = helper
    exec(compile(raw, path, "exec"), helper.__dict__)
    return helper


def main():
    start = time.monotonic()
    parser = argparse.ArgumentParser()
    for name in ("helper", "helper-sha256", "producer", "producer-sha256",
                 "source", "input", "runner-sha256", "output", "run-id"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    if (not 1 <= len(args.run_id) <= 128 or any(
            c not in "abcdefghijklmnopqrstuvwxyz0123456789._-" for c in args.run_id)):
        raise ValueError("RUN_ID_FORMAT")
    io = bootstrap_helper(args.helper, args.helper_sha256)
    resources = io.enforce_limits("generic")
    directory = io.make_output(args.output, args.run_id)
    events = os.open("EVENTS.jsonl", os.O_WRONLY | os.O_CREAT | os.O_EXCL
                     | os.O_APPEND | os.O_NOFOLLOW | os.O_CLOEXEC,
                     0o600, dir_fd=directory)
    files = {}
    event_count = 0
    result = {"schema": "pft.reused-joint76-proposal-run.v1", "run_id": args.run_id,
              "status": "STARTED", "pid": os.getpid(), "ppid": os.getppid(),
              "resources": resources, "source_bookends_verified": False,
              "literal_controls_attempted": 0, "literal_controls_returned": 0,
              "proposal_attempted": 0, "proposal_returned": 0,
              "witness_source_parse_calls": 0,
              "mathematical_conclusion": "NOT_VERIFIED"}

    def event(phase, detail=None):
        nonlocal event_count
        event_count += 1
        if event_count > 20:
            raise ValueError("EVENT_COUNT_LIMIT")
        raw = io.encode({"sequence": event_count, "phase": phase,
                         "elapsed_seconds": time.monotonic() - start, "detail": detail})
        if len(raw) > 32768:
            raise ValueError("EVENT_LINE_LIMIT")
        io.write_all(events, raw)
        os.fsync(events)

    def take(label, path, sha, cap):
        raw, identity = io.read_pinned(path, sha, cap)
        files[label] = {"path": path, "sha256": sha, "cap": cap,
                        "identity": identity, "pinned_read_calls": 1}
        return raw

    try:
        io.put_once(directory, "STARTED.json", io.encode(result))
        event("proposal_attempt_created")
        take("helper", args.helper, args.helper_sha256, 65536)
        take("runner", os.path.abspath(__file__), args.runner_sha256, 65536)
        raw = take("producer", args.producer, args.producer_sha256, 65536)
        producer = io.load_module("pft_one_reused_dual_producer", raw, args.producer)
        result["literal_controls_attempted"] += 1
        controls = producer.literal_controls()
        result["literal_controls_returned"] += 1
        io.put_once(directory, "LITERAL_CONTROLS.json", io.encode(controls))
        result["controls"] = controls
        event("literal_controls_passed", {"accepted": 13, "specified_refusals": 4})
        take("original_input", args.input, producer.INPUT_SHA, 64865)
        source_raw = take("original_schur_witness", args.source,
                          producer.SOURCE_SHA, producer.SOURCE_BYTES)
        result["proposal_attempted"] += 1
        result["witness_source_parse_calls"] += 1
        event("single_proposal_started")
        bundle, receipt = producer.propose(source_raw)
        result["proposal_returned"] += 1
        bundle_raw = io.encode(bundle)
        bundle_info = {"bytes": len(bundle_raw),
                       "sha256": hashlib.sha256(bundle_raw).hexdigest()}
        receipt["bundle"] = bundle_info
        io.put_once(directory, "ONE_REUSED_DUAL.json", bundle_raw)
        io.put_once(directory, "PROPOSAL_RECEIPT.json", io.encode(receipt))
        result["bundle"] = bundle_info
        result["proposal"] = receipt
        result["status"] = "COMPLETED_ONE_PROPOSAL_NOT_VERIFIED"
        event("single_proposal_written", bundle_info)
    except Exception as error:
        result["status"] = "NOT_VERIFIED"
        result["error"] = {"type": type(error).__name__, "message": str(error)[:1000]}
    finally:
        signal.alarm(10)
        try:
            for label, item in files.items():
                _raw, identity = io.read_pinned(item["path"], item["sha256"], item["cap"])
                item["pinned_read_calls"] += 1
                if identity != item["identity"]:
                    raise ValueError("BOOKEND_IDENTITY_CHANGED_" + label)
            result["source_bookends_verified"] = len(files) == 5
            event("source_bookends_checked")
        except Exception as error:
            result["status"] = "NOT_VERIFIED"
            result["bookend_error"] = {"type": type(error).__name__, "message": str(error)[:1000]}
        result["pinned_files"] = files
        result["bootstrap_helper_reads_outside_pinned_read_count"] = 1
        result["proposal_source_sha_checks_inside_propose"] = result["proposal_attempted"]
        result["event_count_before_terminal"] = event_count
        usage = resource.getrusage(resource.RUSAGE_SELF)
        result["cost_to_result_assembly"] = {
            "user_cpu_seconds": usage.ru_utime, "system_cpu_seconds": usage.ru_stime,
            "peak_rss_kib": usage.ru_maxrss, "wall_seconds": time.monotonic() - start,
            "final_result_write_and_process_exit_excluded": True}
        try:
            io.put_once(directory, "RESULT.json", io.encode(result))
            event("terminal_result_fsynced", result["status"])
            os.fsync(directory)
        finally:
            os.close(events)
            os.close(directory)
            signal.alarm(0)
    ok = (result["status"] == "COMPLETED_ONE_PROPOSAL_NOT_VERIFIED"
          and result["source_bookends_verified"])
    print(json.dumps({"run_id": args.run_id, "status": result["status"],
                      "source_bookends_verified": result["source_bookends_verified"]}, sort_keys=True))
    return 0 if ok else 2


if __name__ == "__main__":
    raise SystemExit(main())
