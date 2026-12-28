"""Run exactly one owned native child and retain every uncertain prefix."""
import time

from research.cell_federation.memory_router_adapter.io_bound import (
    MAX_CONTROL, publish_json, read_bounded)
from research.cell_federation.memory_router_adapter.process_runner import run_child
from .codec_v1 import API_SOURCE_COMMIT, decoded, digest, equal, require
from .readback_v1 import inspect
from .verify_v1 import verify


def observe_stdout(directory, rust_directory, readback, execution, child):
    raw = read_bounded(directory/"child.stdout", 65536)
    stderr = read_bounded(directory/"child.stderr", 65536)
    for name, content in (("stdout", raw), ("stderr", stderr)):
        summary = child[name]
        require(summary["eof"] is True
                and type(summary["seen"]) is int and summary["seen"] == len(content)
                and type(summary["stored"]) is int and summary["stored"] == len(content)
                and summary["sha256"] == digest(content), "ridge_original_complete_child_stream")
    require(raw.endswith(b"\n") and raw.count(b"\n") == 1, "ridge_exact_stdout_line")
    equal(decoded(raw, 65536), dict(schema="hepta.memory-ridge.producer.stdout.v1",
        execution_id=execution, status=readback.result["outcome"]["status"],
        result_path=str(rust_directory/"RESULT.json"), counters=readback.result["counters"],
        api_source_commit=API_SOURCE_COMMIT), "ridge_stdout_original_result")


def invoke(context, compiled, plan, request_raw, request, input_guard, model_guard, deadline):
    directory, execution = context["directory"], request["execution_id"]
    compiled.check()
    input_guard.check("before_actual_ridge_child")
    model_guard.check("before_actual_ridge_child")
    require(time.monotonic_ns() < deadline, "ridge_deadline_before_native_child")
    context["input_token"] = input_guard.dispatch("ridge_native_child", execution)
    context["dispatch_entered"] = True
    try:
        context["child"] = run_child(compiled.binary_path, directory/"REQUEST.json",
            directory/"rust", directory, model_guard, execution, deadline)
    finally:
        # Only reconcile the retained exact child termination. A missing or
        # uncertain receipt never permits a second process or solver call.
        if context["child"] is None and (directory/"CHILD_FINISH.json").is_file():
            try:
                retained = decoded(read_bounded(directory/"CHILD_FINISH.json", MAX_CONTROL))
                require(retained["schema"] == "hepta.memory-router.rust-child.v2"
                        and retained["execution_id"] == execution, "ridge_retained_child_identity")
                context["child"] = retained
            except BaseException as error:
                context["completion_errors"].append(dict(phase="retained_child_confirmation",
                    type=type(error).__name__, error=str(error)))
        child = context["child"]
        if (context["input_token"] is not None and child is not None
                and child.get("confirmed_quiescent") is True
                and type(child.get("pid")) is int
                and type(child.get("wait4_rusage")) is dict
                and child["wait4_rusage"].get("pid") == child["pid"]):
            try:
                input_guard.complete(context["input_token"], status="returned"
                    if child.get("returncode") == 0 and child.get("reason") is None
                    else "failed_confirmed_quiescent")
                context["input_token"] = None
            except BaseException as error:
                context["completion_errors"].append(dict(phase="input_completion",
                    type=type(error).__name__, error=str(error)))
    compiled.check()
    readback = inspect(directory/"rust", request_raw, execution)
    context["readback"] = readback
    candidate, checked = verify(readback, plan, request)
    child = context["child"]
    require(child is not None and child["schema"] == "hepta.memory-router.rust-child.v2"
            and child["execution_id"] == execution
            and type(child["returncode"]) is int and child["returncode"] == 0
            and child["reason"] is None and child["errors"] == []
            and child["confirmed_quiescent"] is True
            and child["authority_completion_recorded"] is True
            and type(child["pid"]) is int and child["pid"] > 0
            and child["wait4_rusage"] is not None
            and child["wait4_rusage"]["pid"] == child["pid"]
            and context["input_token"] is None and not context["completion_errors"],
            "ridge_child_not_fully_confirmed")
    observe_stdout(directory, directory/"rust", readback, execution, child)
    require(time.monotonic_ns() < deadline, "ridge_deadline_after_native_verification")
    input_guard.publication()
    model_guard.publication()
    context["authority"] = dict(input=input_guard.observation(), model=model_guard.observation())
    publish_json(directory/"VERIFIED.json", dict(
        schema="hepta.memory-ridge.producer.verification.v1",
        status="verified_before_guard_release_and_return",
        execution_id=execution, build=compiled.identity, summary=checked,
        child=child, result_sha256=digest(readback.result_bytes),
        journal_sha256=digest(readback.journal_bytes), counters=readback.result["counters"],
        authority=context["authority"], owner_adoption_authorized=False,
        source_use_authority_granted=False, independent_user_utility_proven=False,
        cost_scope="verification marker only; complete owned command is recorded separately"))
    input_guard.publication()
    model_guard.publication()
    require(time.monotonic_ns() < deadline, "ridge_deadline_after_verification_publication")
    return candidate, checked
