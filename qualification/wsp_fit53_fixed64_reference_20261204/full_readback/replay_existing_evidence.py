"""Audit retained fixed64 bytes and replay their verifier; never draw or forward."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

ROOT = Path("/home/qian-qi/work/wsp-fit53-new-schedules-20261204-v1")
OUTPUT = Path("/home/qian-qi/work/wsp-fit53-new64-recovered-audit-20261204-v1")
FREEZE_SHA = "6ba9e14b7b11137d9638605d38f42ba63522f40847b36933b2d0302dd49334ac"
SEAL_SHA = "f0ab55695e6d1056af675657b1788591d1ed4c7102a5de4f4eb8f6749250f257"
RESULT_SHA = "c97409c73fa2c4dd7b9448d4e234185279da240828f8e7a9ba3f18b4ade27f56"
SCHEDULE_SHA = "599cfb05beb8bd2d667d048ed68304d9cabe7e7b29a3097bede1d51ddd201b26"
MANIFEST_SHA = "e248b6ee66917844ac0fe9fb8f494e2a9355f2780da4c7258aba755ad3b1d22b"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_pin(pin):
    p = Path(pin["path"])
    before = p.stat()
    raw = p.read_bytes()
    after = p.stat()
    assert tuple(getattr(before, x) for x in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")) == tuple(
        getattr(after, x) for x in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns"))
    assert len(raw) == pin["bytes"] and sha(raw) == pin["sha256"], str(p)
    return raw


def main():
    start = time.monotonic()
    os.umask(0o077)
    OUTPUT.mkdir(mode=0o700)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS, (1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CPU, (180, 182))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    def timeout(signum, frame):
        raise TimeoutError("fixed audit deadline")

    signal.signal(signal.SIGALRM, timeout)
    signal.signal(signal.SIGXCPU, timeout)
    signal.setitimer(signal.ITIMER_REAL, 300)
    deadline = start+300
    report = {"schema": "hepta-fit53-existing-fixed64-readonly-audit-v1", "status": "RUNNING",
              "started_utc": datetime.now(timezone.utc).isoformat(), "new_entropy_requests": 0,
              "new_native_or_model_calls": 0, "new_fits": 0,
              "original_execution_invoker_identity": "NOT_AUTHENTICATED_BY_FILE_OR_JOB_METADATA",
              "scope": "retained bytes, actual requests, native response identity and frozen independent-verifier replay"}
    try:
        seal_raw = (ROOT/"DESIGN_SEAL.json").read_bytes()
        assert sha(seal_raw) == SEAL_SHA
        seal = json.loads(seal_raw)
        for name, pin in seal["files"].items():
            read_pin(dict(pin, path=str(ROOT/name)))
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(ROOT))
        import execution_validation as ev
        import new_schedule_readback as nr
        import fixed_statistics as fs
        frozen = ev.validate(ROOT, ROOT/"EXECUTION_FREEZE.json", FREEZE_SHA)
        freeze_raw, freeze, inputs, captures, artifacts = frozen
        packet = json.loads(captures["environment_reference"])
        d, r = nr.load_support(artifacts)
        output = ROOT/"draw_once"
        schedule_raw = (output/"SCHEDULES.json").read_bytes()
        result_raw = (output/"evaluation/RESULTS.json").read_bytes()
        manifest_raw = (output/"EVIDENCE_MANIFEST.json").read_bytes()
        assert sha(schedule_raw) == SCHEDULE_SHA and sha(result_raw) == RESULT_SHA and sha(manifest_raw) == MANIFEST_SHA
        schedules, results, manifest = map(json.loads, (schedule_raw, result_raw, manifest_raw))
        assert results["fully_completed"] is True and results["status"] == "COMPLETE" and not results["failures"]
        assert len(results["native_calls"]) == 256 and len(results["worlds"]) == 64
        assert results["model_sha256"] == inputs["model_sha256"]
        assert results["schedule_manifest_sha256"] == SCHEDULE_SHA
        assert results["execution_freeze_sha256"] == schedules["execution_freeze_sha256"] == FREEZE_SHA
        assert schedules["design_seal_sha256"] == SEAL_SHA
        start_record = json.loads((output/"DRAW_STARTED.json").read_bytes())
        done = json.loads((output/"DRAW_COMPLETE.json").read_bytes())
        times = [datetime.fromisoformat(seal["created_utc"]).timestamp(),
                 datetime.fromisoformat(freeze["created_utc"]).timestamp(),
                 start_record["started_unix_ns"]/10**9, done["finished_unix_ns"]/10**9,
                 datetime.fromisoformat(results["started_utc"]).timestamp(),
                 datetime.fromisoformat(results["finished_utc"]).timestamp()]
        assert times == sorted(times)
        assert done["entropy_log_sha256"] == sha((output/"ENTROPY.jsonl").read_bytes())
        assert done["schedule_sha256"] == SCHEDULE_SHA
        evidence = {}
        for pin in manifest["files"]:
            assert time.monotonic() < deadline
            p = Path(pin["path"])
            assert p.is_relative_to(output) and pin["path"] not in evidence
            evidence[pin["path"]] = pin
            read_pin(pin)
        assert len(evidence) == 1129
        assert sum(pin["bytes"] for pin in evidence.values()) == manifest["complete_evidence_bytes"] == 797155346
        scheduled = {(w["domain"], w["ordinal"]): w for w in schedules["worlds"]}
        recorded = {(w["domain"], w["ordinal"]): w for w in results["worlds"]}
        assert set(scheduled) == set(recorded) == {(domain, i) for domain in ("iid", "ood") for i in range(32)}
        labels = list(fs.LABELS)
        assert inputs["model_order"] == labels
        calls, states, branches = 0, 0, 0
        for pair in range(32):
            domain = "iid" if pair < 16 else "ood"
            ordinals = [2*(pair % 16), 2*(pair % 16)+1]
            selected = [scheduled[(domain, i)] for i in ordinals]
            request_worlds = [{"public_json": (json.dumps(w["public"], sort_keys=True, separators=(",", ":"))+"\n"),
                              "expected_public_sha256": w["public_json_sha256"]} for w in selected]
            responses = {}
            for label in labels:
                call = results["native_calls"][calls]
                assert call["batch"] == pair and call["model"] == label
                assert call["domain"] == domain and call["ordinals"] == ordinals
                assert call["exit_code"] == 0 and call["runtime_called"] is True and call["cleanup"] == []
                for kind in ("request", "response", "stderr"):
                    assert call[kind] == evidence[call[kind]["path"]]
                request_raw, response_raw = read_pin(call["request"]), read_pin(call["response"])
                assert read_pin(call["stderr"]) == b""
                request, response = json.loads(request_raw), json.loads(response_raw)
                assert set(request) == {"profile", "expected_implementation_sha256", "original_json", "expected_original_sha256",
                                       "candidate_json", "expected_candidate_sha256", "environment_reference_json",
                                       "expected_environment_reference_sha256", "worlds"}
                assert request["original_json"].encode() == captures["model_"+labels[0]]
                assert request["candidate_json"].encode() == captures["model_"+label]
                assert request["environment_reference_json"].encode() == captures["environment_reference"]
                assert request["worlds"] == request_worlds
                assert request["profile"] == response["profile"] == ev.PROFILE
                assert request["expected_implementation_sha256"] == ev.IMPLEMENTATION
                assert response["source_identity"] == json.loads(artifacts["reader_identity"])
                assert response["request_sha256"] == sha(request_raw)
                for name in ("original", "candidate", "environment_reference"):
                    assert response[name+"_sha256"] == request["expected_"+name+"_sha256"] == sha(request[name+"_json"].encode())
                assert response["quality"]["complete_requested_cohort_evaluated"] is True
                assert response["quality"]["worlds_checked"] == response["quality"]["worlds_requested"] == 2
                assert len(response["worlds"]) == len(response["quality"]["worlds"]) == 2
                responses[label] = response
                calls += 1
            for i, world in enumerate(selected):
                result = nr.inspect_world(d, r, packet, world["public"],
                                          {label: x["worlds"][i] for label, x in responses.items()},
                                          {label: x["quality"]["worlds"][i] for label, x in responses.items()}, deadline)
                old = recorded[(domain, world["ordinal"])]
                detail_raw = read_pin(old["independent_detail"])
                detail = json.loads(detail_raw)
                assert result == detail
                for key in ("states", "branch_count", "environment_graph_sha256", "root_values",
                            "model_state_summaries", "matched_gradient_state_contrasts"):
                    assert result[key] == old[key]
                states += result["states"]
                branches += result["branch_count"]
            print(json.dumps({"verified_pair": pair, "verified_calls": calls}), flush=True)
        calculated = fs.summarize(schedules, results)
        calculated["results_sha256"] = RESULT_SHA
        calculated["schedules_sha256"] = SCHEDULE_SHA
        assert calculated == json.loads((output/"STATISTICS.json").read_bytes())
        final = ev.validate(ROOT, ROOT/"EXECUTION_FREEZE.json", FREEZE_SHA)
        assert frozen[0] == final[0] and frozen[3] == final[3] and frozen[4] == final[4]
        assert sha((output/"evaluation/RESULTS.json").read_bytes()) == RESULT_SHA
        report.update(status="PASS", checked_evidence_files=1129, checked_evidence_bytes=797155346,
                      exact_request_response_pairs=calls, full_state_graphs=64, model_worlds=512,
                      states_per_model=states, policy_audit_rows=states*8, reference_branches=branches,
                      pre_draw_hash_and_time_order_verified=True, all_18_statistics_reproduced=True,
                      full_independent_verifier_replay_matches_saved_detail=True,
                      source_model_reader_and_packet_bytes_unchanged=True,
                      retained_primary_mean_benefit_qualified_both_domains=calculated["primary_mean_benefit_qualified_both_domains"])
    except BaseException as error:
        report.update(status="FAIL", error=repr(error), traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        report.update(finished_utc=datetime.now(timezone.utc).isoformat(), wall_seconds=time.monotonic()-start,
                      cpu_seconds=time.process_time(), peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        raw = (json.dumps(report, sort_keys=True, indent=2)+"\n").encode()
        with (OUTPUT/"READBACK_AUDIT.json").open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps({"result": report, "sha256": sha(raw), "bytes": len(raw)}, sort_keys=True))
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
