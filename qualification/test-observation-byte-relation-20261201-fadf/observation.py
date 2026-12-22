"""Compare supplied test bytes; never authenticate their origin or grant use."""

import hashlib
import json
import math
import re


SCHEMA = "hepta.test-observation-byte-relation.v1"
PROFILE = "pytest-summary-existing-empty-worker-v1"
PANELS = ("FAIL_TO_PASS", "PASS_TO_PASS")
LIMITS = dict.fromkeys(
    ("frozen", "parsed", "panels", "report", "worker", "child", "exec", "stream"),
    256 * 1024,
)
LIMITS.update(log=4 * 1024**2, child_output=64 * 1024, patch=0)
HEX = re.compile(r"[0-9a-f]{64}\Z")
STATUS_LINE = re.compile(r"^[ \t]*(\S+)[ \t]+(\S+)(?:[ \t]+.*)?$")
KNOWN_STATUSES = {"PASSED", "FAILED", "ERROR", "SKIPPED", "XFAIL", "XPASS"}


class Incomplete(ValueError):
    pass


def require(condition, code):
    if not condition:
        raise Incomplete(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def decode(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate_json_key")
            result[key] = value
        return result

    def number(value):
        require(len(value) <= 32, "number_length")
        parsed = float(value) if any(c in value for c in ".eE") else int(value)
        require(math.isfinite(parsed), "nonfinite_number")
        require(type(parsed) is float or abs(parsed) <= 2**63 - 1, "integer_range")
        return parsed

    value = json.loads(
        raw.decode("utf-8"), object_pairs_hook=unique,
        parse_int=number, parse_float=number,
        parse_constant=lambda _: require(False, "nonfinite_number"),
    )
    pending = [(value, 0)]
    count = 0
    while pending:
        item, depth = pending.pop()
        count += 1
        require(depth <= 16 and count <= 10000, "json_shape_bound")
        if type(item) is dict:
            pending.extend((v, depth + 1) for pair in item.items() for v in pair)
        elif type(item) is list:
            pending.extend((v, depth + 1) for v in item)
        elif type(item) is str:
            require(len(item.encode("utf-8")) <= 16384, "json_string_bound")
    return value


def same_json(left, right):
    return json.dumps(left, sort_keys=True) == json.dumps(right, sort_keys=True)


def integer(value, expected):
    return type(value) is int and value == expected


def pytest_node(name):
    parts = name.split("::")
    return len(parts) >= 2 and parts[0].endswith(".py") and all(parts)


def named_relation(documents, raw_log, instance):
    frozen, parsed, panels, report = (documents[k] for k in ("frozen", "parsed", "panels", "report"))
    require(type(frozen) is dict and set(frozen) == {"instance_id", *PANELS}, "frozen_schema")
    require(frozen["instance_id"] == instance, "wrong_instance")
    names = []
    for panel in PANELS:
        values = frozen[panel]
        require(type(values) is list and 0 < len(values) <= 1024, "panel_bound")
        for name in values:
            require(type(name) is str and pytest_node(name) and 0 < len(name.encode()) <= 1024
                    and not any(c.isspace() or ord(c) < 32 for c in name), "test_name")
        names.extend(values)
    require(len(names) <= 1024 and len(names) == len(set(names)), "duplicate_assigned_test")
    expected = set(names)
    observed = {}
    for line in raw_log.decode("utf-8").split("\n"):
        match = STATUS_LINE.fullmatch(line.rstrip("\r"))
        if match and (match[1] in KNOWN_STATUSES or match[2] in expected or pytest_node(match[2])):
            status, name = match[1], match[2]
            require(status in {"PASSED", "FAILED"}, "nonbinary_test_status")
            require(name in expected, "unexpected_named_test")
            require(name not in observed, "duplicate_observed_test")
            observed[name] = status
    require(set(observed) == expected, "missing_named_test")
    require(type(parsed) is dict and parsed == observed, "parser_disagreement")
    expected_panels = {p: [{"name": n, "actual_status": observed[n]} for n in frozen[p]] for p in PANELS}
    require(panels == expected_panels, "panel_disagreement")
    require(type(report) is dict and set(report) == {instance}, "report_subject")
    claim = report[instance]
    require(type(claim) is dict and set(claim) == {
        "patch_is_None", "patch_exists", "patch_successfully_applied", "resolved", "tests_status"
    }, "report_schema")
    require(claim["patch_is_None"] is False and claim["patch_exists"] is True
            and claim["patch_successfully_applied"] is True, "patch_claim_incomplete")
    expected_status = {p: {
        "success": [n for n in frozen[p] if observed[n] == "PASSED"],
        "failure": [n for n in frozen[p] if observed[n] == "FAILED"],
    } for p in PANELS}
    expected_status.update({p: {"success": [], "failure": []} for p in ("FAIL_TO_FAIL", "PASS_TO_FAIL")})
    require(claim["tests_status"] == expected_status, "report_panel_disagreement")
    all_passed = all(status == "PASSED" for status in observed.values())
    require(claim["resolved"] is all_passed, "report_resolution_disagreement")
    return frozen, observed, all_passed


def existing_worker_relation(documents, files, expected, frozen, observed):
    worker, child, execution, stream = (documents[k] for k in ("worker", "child", "exec", "stream"))
    require(worker["status"] == "EXPECTED_EMPTY_BASELINE_OBSERVED", "worker_not_complete")
    for key, value in {"task_assigned": 1, "task_attempts": 1, "task_replacements": 0,
                       "external_model_calls": 0, "gold_solution_patch_reads": 0,
                       "training": 0, "payment": 0, "run_instance_calls": 0}.items():
        require(integer(worker[key], value), "worker_scope")
    require(worker["timed_out"] is False and worker["official_parser_found"] is True
            and worker["scientific_admission"] == "BLOCKED", "worker_incomplete")
    require(worker["all_46_named_tests_observed"] is True, "worker_coverage_claim")
    require(same_json(worker["official_report"], documents["report"]), "worker_report_disagreement")
    require(all(observed[n] == "FAILED" for n in frozen[PANELS[0]])
            and all(observed[n] == "PASSED" for n in frozen[PANELS[1]]), "empty_profile_mismatch")
    require(integer(worker["F2P_passed"], 0) and integer(worker["P2P_passed"], len(frozen[PANELS[1]])), "worker_counts")
    require(child["name"] == "original-evaluator" and child["state"] == "EXITED"
            and integer(child["returncode"], 0) and child["leader_reaped"] is True, "child_not_successful")
    pid = child["pid"]
    require(type(pid) is int and pid > 0 and same_json(child["waitid_exit"],
            {"pid": pid, "code": 1, "status": 0, "reaped": False}), "child_exit_disagreement")
    require(child["leader_exit_observed_without_reaping"] is True, "child_exit_unobserved")
    argv = child["argv"]
    require(type(argv) is list and len(argv) == 7 and all(type(v) is str for v in argv)
            and argv[1] == "-B" and argv[2].endswith("/evaluator_worker.py")
            and argv[-1] == expected["container_id"], "child_subject")
    require(integer(child["stdout_bytes"], len(files["child_output"]))
            and child["stdout_sha256"] == sha(files["child_output"]), "child_stdout_binding")
    files["child_output"].decode("utf-8")
    summary = decode(files["child_output"].splitlines()[-1])
    require(same_json(summary, {k: worker[k] for k in (
        "status", "task_assigned", "task_attempts", "external_model_calls", "scientific_admission"
    )}), "child_summary_disagreement")
    records = worker["observed_execs"]
    require(type(records) is list and len(records) <= 256, "exec_bound")
    selected = [r for r in records if type(r) is dict and r.get("cmd") == "/bin/bash /eval.sh"]
    require(len(selected) == 1 and same_json(selected[0], execution), "test_exec_ambiguous")
    index = execution["index"]
    require(type(index) is int and 0 <= index < len(records) and same_json(records[index], execution), "exec_index")
    require(execution["state"] == "CREATED" and execution["real_call_started"] is True
            and execution["kwargs"] == {} and execution["container"] == expected["container_id"], "exec_subject")
    require(type(execution["exec_id"]) is str and HEX.fullmatch(execution["exec_id"]), "exec_identity")
    require(stream["state"] == "STREAM_EOF" and stream["start_response_received"] is True
            and stream["exec_id"] == execution["exec_id"], "test_stream_incomplete")
    require(integer(stream["retained_bytes"], len(files["log"]))
            and integer(stream["decoded_bytes_observed"], len(files["log"]))
            and stream["decoded_sha256"] == sha(files["log"]), "test_stream_binding")


def inspect_observation(files, expected_bytes):
    """Return an untrusted candidate only for the existing empty-worker profile.

    Even complete stdout can be forged by task code. Expected hashes and all
    receipts are supplied declarations, not an authenticated runtime capability.
    """
    result = {
        "schema": SCHEMA, "profile": PROFILE, "status": "UNKNOWN", "reason": None,
        "untrusted_candidate_label": None, "named_tests": None, "report_claim_resolved": None,
        "declared_evaluation_binding_sha256": None, "expected_bytes_sha256": None,
        "authenticated_runtime_owner": False, "authenticated_grader_owner": False,
        "label_truth_verified": False, "physical_costs": None, "admission": "DENY_ALL",
        "memory_replay_authority": False, "payment_authority": False,
    }
    try:
        require(type(files) is dict and set(files) == set(LIMITS), "file_set")
        require(type(expected_bytes) is bytes and len(expected_bytes) <= 16384, "expected_bound")
        for name, bound in LIMITS.items():
            require(type(files[name]) is bytes and len(files[name]) <= bound, "file_bound")
        expected = decode(expected_bytes)
        require(type(expected) is dict and set(expected) == {
            "schema", "profile", "instance_id", "declared_evaluation_binding_sha256", "container_id", "files"
        }, "expected_schema")
        require(expected["schema"] == SCHEMA and expected["profile"] == PROFILE, "profile")
        binding = expected["declared_evaluation_binding_sha256"]
        require(binding is None or type(binding) is str and HEX.fullmatch(binding), "declared_binding")
        instance = expected["instance_id"]
        require(type(instance) is str and re.fullmatch(r"[A-Za-z0-9_.-]{1,256}", instance), "instance_id")
        require(type(expected["container_id"]) is str and HEX.fullmatch(expected["container_id"]), "container_id")
        require(type(expected["files"]) is dict and set(expected["files"]) == set(LIMITS), "pin_set")
        for name, raw in files.items():
            pin = expected["files"][name]
            require(type(pin) is dict and set(pin) == {"bytes", "sha256"}, "pin_schema")
            require(integer(pin["bytes"], len(raw)) and pin["sha256"] == sha(raw), "byte_binding")
        documents = {k: decode(files[k]) for k in LIMITS if k not in {"log", "child_output", "patch"}}
        frozen, observed, resolved = named_relation(documents, files["log"], instance)
        existing_worker_relation(documents, files, expected, frozen, observed)
        result.update(status="COMPLETE_UNAUTHENTICATED_BYTE_RELATION", reason=None,
                      untrusted_candidate_label="PASS" if resolved else "FAIL",
                      named_tests={"assigned": len(observed), "passed": sum(v == "PASSED" for v in observed.values()),
                                   "failed": sum(v == "FAILED" for v in observed.values())},
                      report_claim_resolved=resolved, declared_evaluation_binding_sha256=binding,
                      expected_bytes_sha256=sha(expected_bytes))
    except Incomplete as error:
        result["reason"] = str(error)
    except (ValueError, TypeError, KeyError, IndexError, UnicodeError, RecursionError, OverflowError):
        result["reason"] = "malformed_input"
    return result
