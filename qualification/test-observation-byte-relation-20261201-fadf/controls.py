"""Authored byte/JSON controls only; no process, network, task or model calls."""

import hashlib
import json

from observation import PROFILE, SCHEMA, inspect_observation


def wire(value):
    return json.dumps(value, separators=(",", ":")).encode()


def fixture():
    names = ["tests/test_example.py::test_new", "tests/test_example.py::test_old"]
    statuses = {names[0]: "FAILED", names[1]: "PASSED"}
    frozen = {"instance_id": "authored__fixture-1", "FAIL_TO_PASS": names[:1], "PASS_TO_PASS": names[1:]}
    report = {frozen["instance_id"]: {
        "patch_is_None": False, "patch_exists": True, "patch_successfully_applied": True,
        "resolved": False, "tests_status": {
            "FAIL_TO_PASS": {"success": [], "failure": names[:1]},
            "PASS_TO_PASS": {"success": names[1:], "failure": []},
            "FAIL_TO_FAIL": {"success": [], "failure": []},
            "PASS_TO_FAIL": {"success": [], "failure": []},
        },
    }}
    execution = {"index": 0, "container": "a" * 64, "cmd": "/bin/bash /eval.sh", "kwargs": {},
                 "state": "CREATED", "real_call_started": True, "exec_id": "b" * 64}
    worker = {
        "status": "EXPECTED_EMPTY_BASELINE_OBSERVED", "task_assigned": 1, "task_attempts": 1,
        "task_replacements": 0, "external_model_calls": 0, "gold_solution_patch_reads": 0,
        "training": 0, "payment": 0, "run_instance_calls": 0, "timed_out": False,
        "official_parser_found": True, "scientific_admission": "BLOCKED",
        "all_46_named_tests_observed": True, "official_report": report,
        "F2P_passed": 0, "P2P_passed": 1, "observed_execs": [execution],
    }
    log = b"warning: authored fixture\n" + b"".join(f"{s} {n}\n".encode() for n, s in statuses.items())
    stdout = wire({k: worker[k] for k in (
        "status", "task_assigned", "task_attempts", "external_model_calls", "scientific_admission"
    )}) + b"\n"
    child = {
        "name": "original-evaluator", "argv": ["python", "-B", "/authored/evaluator_worker.py",
            "/authored/inputs", "/authored/source", "/authored/output", "a" * 64],
        "state": "EXITED", "returncode": 0, "pid": 123,
        "waitid_exit": {"pid": 123, "code": 1, "status": 0, "reaped": False},
        "leader_reaped": True, "leader_exit_observed_without_reaping": True,
        "stdout_bytes": len(stdout), "stdout_sha256": hashlib.sha256(stdout).hexdigest(),
    }
    stream = {"exec_id": "b" * 64, "state": "STREAM_EOF", "start_response_received": True,
              "retained_bytes": len(log), "decoded_bytes_observed": len(log), "decoded_sha256": hashlib.sha256(log).hexdigest()}
    panels = {p: [{"name": n, "actual_status": statuses[n]} for n in frozen[p]] for p in ("FAIL_TO_PASS", "PASS_TO_PASS")}
    documents = {"frozen": frozen, "parsed": statuses, "panels": panels, "report": report,
                 "worker": worker, "child": child, "exec": execution, "stream": stream}
    return {**{k: wire(v) for k, v in documents.items()}, "log": log, "child_output": stdout, "patch": b""}


def pins(files):
    return {"schema": SCHEMA, "profile": PROFILE, "instance_id": "authored__fixture-1",
            "declared_evaluation_binding_sha256": None, "container_id": "a" * 64,
            "files": {k: {"bytes": len(v), "sha256": hashlib.sha256(v).hexdigest()} for k, v in files.items()}}


def change(files, kind, path, value):
    document = json.loads(files[kind])
    target = document
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    files[kind] = wire(document)


def all_passed(files):
    name = "tests/test_example.py::test_new"
    files["log"] = files["log"].replace(b"FAILED", b"PASSED")
    change(files, "parsed", [name], "PASSED")
    change(files, "panels", ["FAIL_TO_PASS", 0, "actual_status"], "PASSED")
    for kind, prefix in (("report", []), ("worker", ["official_report"])):
        path = prefix + ["authored__fixture-1"]
        change(files, kind, path + ["resolved"], True)
        change(files, kind, path + ["tests_status", "FAIL_TO_PASS"], {"success": [name], "failure": []})


def append_status(files, prefix, name):
    files["log"] += prefix + b" " + name + b"\n"
    for key in ("retained_bytes", "decoded_bytes_observed"):
        change(files, "stream", [key], len(files["log"]))
    change(files, "stream", ["decoded_sha256"], hashlib.sha256(files["log"]).hexdigest())


def main():
    results = []

    def case(name, edit=lambda f: None, expected_reason=None, edit_pins=lambda p: None):
        files = fixture()
        edit(files)
        expected = pins(files)
        edit_pins(expected)
        actual = inspect_observation(files, wire(expected))
        complete = expected_reason is None
        try:
            assert actual["status"] == ("COMPLETE_UNAUTHENTICATED_BYTE_RELATION" if complete else "UNKNOWN")
            assert actual["reason"] == expected_reason
            assert actual["untrusted_candidate_label"] == ("FAIL" if complete else None)
            assert actual["named_tests"] == ({"assigned": 2, "passed": 1, "failed": 1} if complete else None)
            assert actual["admission"] == "DENY_ALL" and actual["physical_costs"] is None
            assert all(actual[k] is False for k in (
                "authenticated_runtime_owner", "authenticated_grader_owner", "label_truth_verified",
                "memory_replay_authority", "payment_authority"
            ))
            results.append({"case": name, "status": "PASS", "reason": expected_reason})
        except AssertionError:
            results.append({"case": name, "status": "FAIL", "expected_reason": expected_reason, "actual": actual})

    case("complete authored relation")
    case("indented documentation is not a pytest node", lambda f: append_status(f, b"  ..", b"versionadded::"))
    case("complete all-passed requires a different real worker profile", all_passed, "empty_profile_mismatch")
    case("optional declared binding grants no authority", edit_pins=lambda p: p.update(declared_evaluation_binding_sha256="c" * 64))
    case("missing raw test", lambda f: f.update(log=f["log"].replace(b"FAILED tests/test_example.py::test_new\n", b"")), "missing_named_test")
    case("duplicate raw test", lambda f: f.update(log=f["log"] + b"FAILED tests/test_example.py::test_new\n"), "duplicate_observed_test")
    case("unexpected raw test", lambda f: f.update(log=f["log"] + b"PASSED tests/other.py::test_extra\n"), "unexpected_named_test")
    for status in (b"ERROR", b"SKIPPED", b"XFAIL", b"XPASS", b"UNKNOWN"):
        case("nonbinary " + status.decode(), lambda f, s=status: f.update(log=f["log"].replace(b"FAILED", s)), "nonbinary_test_status")
    for prefix, name in ((b"passed", b"tests/test_example.py::test_new"),
                         (b"X" * 64, b"tests/test_example.py::test_new"),
                         (b"RERUN", b"tests/other.py::test_extra"),
                         (b" XFAIL", b"tests/test_example.py::test_new"),
                         (b"\tERROR", b"tests/test_example.py::test_new"),
                         (b" UNKNOWN", b"tests/test_example.py::test_new")):
        case("additional unsupported status " + prefix.decode(),
             lambda f, p=prefix, n=name: append_status(f, p, n), "nonbinary_test_status")
    for kind, path, value, reason in [
        ("parsed", ["tests/test_example.py::test_new"], "PASSED", "parser_disagreement"),
        ("panels", ["FAIL_TO_PASS", 0, "actual_status"], "PASSED", "panel_disagreement"),
        ("frozen", ["PASS_TO_PASS"], ["tests/test_example.py::test_new"], "duplicate_assigned_test"),
        ("frozen", ["FAIL_TO_PASS"], [], "panel_bound"),
        ("frozen", ["instance_id"], "wrong__task-1", "wrong_instance"),
        ("report", ["authored__fixture-1", "resolved"], True, "report_resolution_disagreement"),
        ("report", ["authored__fixture-1", "tests_status", "FAIL_TO_PASS", "failure"], [], "report_panel_disagreement"),
        ("worker", ["official_report", "authored__fixture-1", "resolved"], 0, "worker_report_disagreement"),
        ("worker", ["timed_out"], True, "worker_incomplete"),
        ("worker", ["official_parser_found"], False, "worker_incomplete"),
        ("worker", ["status"], "FAILED_OR_INCOMPLETE", "worker_not_complete"),
        ("worker", ["task_attempts"], 2, "worker_scope"),
        ("worker", ["task_assigned"], True, "worker_scope"),
        ("child", ["state"], "UNKNOWN", "child_not_successful"),
        ("child", ["state"], "CANCELLED", "child_not_successful"),
        ("child", ["returncode"], 1, "child_not_successful"),
        ("child", ["returncode"], False, "child_not_successful"),
        ("child", ["waitid_exit", "pid"], 456, "child_exit_disagreement"),
        ("child", ["argv", 6], "d" * 64, "child_subject"),
        ("stream", ["state"], "UNKNOWN", "test_stream_incomplete"),
        ("stream", ["decoded_bytes_observed"], 1, "test_stream_binding"),
        ("stream", ["exec_id"], "d" * 64, "test_stream_incomplete"),
    ]:
        case(kind + "." + ".".join(map(str, path)) + "=" + str(value),
             lambda f, k=kind, p=path, v=value: change(f, k, p, v), reason)
    case("different subject", expected_reason="wrong_instance", edit_pins=lambda p: p.update(instance_id="other__task-1"))
    case("wrong expected hash", expected_reason="byte_binding", edit_pins=lambda p: p["files"]["log"].update(sha256="0" * 64))
    case("wrong expected length", expected_reason="byte_binding", edit_pins=lambda p: p["files"]["patch"].update(bytes=False))
    case("missing file", lambda f: f.pop("patch"), "file_set")
    case("nonempty patch outside profile", lambda f: f.update(patch=b"x"), "file_bound")
    case("child output mismatch", lambda f: f.update(child_output=f["child_output"] + b"x"), "child_stdout_binding")
    case("invalid UTF8 log", lambda f: f.update(log=f["log"] + b"\xff"), "malformed_input")
    case("JSON escaped duplicate", lambda f: f.update(parsed=b'{"a":0,"\\u0061":1}'), "duplicate_json_key")
    case("JSON nonfinite", lambda f: f.update(worker=b'{"x":1e999}'), "nonfinite_number")
    case("JSON unpaired surrogate", lambda f: f.update(worker=b'{"x":"\\ud800"}'), "malformed_input")
    case("JSON depth bound", lambda f: f.update(worker=b'[' * 18 + b'0' + b']' * 18), "json_shape_bound")
    case("JSON bytes bound", lambda f: f.update(worker=b' ' * (256 * 1024 + 1)), "file_bound")
    failed = sum(row["status"] == "FAIL" for row in results)
    print(json.dumps({"authored_controls": results, "passed": len(results) - failed, "failed": failed,
                      "network_requests": 0, "task_model_native_executions": 0}, indent=2))
    assert failed == 0, "authored byte-relation controls failed"


if __name__ == "__main__":
    main()
