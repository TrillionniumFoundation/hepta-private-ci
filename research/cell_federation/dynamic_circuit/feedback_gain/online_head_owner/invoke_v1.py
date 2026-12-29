"""One owned native process, fully read back before private issuance."""
import time

from research.cell_federation.memory_router_adapter.builder import MemoryBuilder
from research.cell_federation.memory_router_adapter.io_bound import (
    MAX_CONTROL, publish_json, read_bounded, sync_directory)
from research.cell_federation.memory_router_adapter.process_runner import run_child
from research.cell_federation.memory_router_adapter.records import decoded, digest, require
from . import issue_v1
from .invoke_prepare_v1 import prepare
from .native_observe_v1 import observe
from .native_readback_v1 import failed_prefix, inspect
from .port_v1 import CALL_DEADLINE_NS, MAX_ATTEMPTS
from .records_v1 import Model


def invoke(port, lease, operation, models, query, anchor, frontier, label):
    lease._current()
    require(type(models) is dict and models
            and all(type(model) is Model for model in models.values()),
            "editable_native_models")
    require(all(model.endpoint(query).authority_key(port.build_identity)
                in lease.model_guard.keys for model in models.values()),
            "editable_native_source_missing_from_whole_scope")
    require(type(label) is str and 0 < len(label) <= 96
            and all(c.isascii() and (c.isalnum() or c in "._-") for c in label)
            and label not in (".", ".."), "editable_native_attempt_label")
    require(label not in port._labels and len(port._labels) < MAX_ATTEMPTS,
            "editable_native_consumed_label_or_capacity")
    port._labels.add(label)
    execution = port.identity[:16]+"."+label
    directory = port._root/label
    child = rb = prepared = None
    started, cpu = time.monotonic_ns(), time.thread_time_ns()
    deadline = started+CALL_DEADLINE_NS
    dispatch_entered, input_token, completion_errors = False, None, []
    try:
        directory.mkdir(mode=0o700)
        sync_directory(port._root)
        request, endpoints = prepare(directory, execution, operation, models, query, anchor, frontier)
        publish_json(directory/"ATTEMPT_START.json", dict(execution_id=execution,
            owner=port._owner, port=port.identity, operation=operation,
            models={role:model.identity for role, model in models.items()},
            endpoints={role:endpoint.identity for role, endpoint in endpoints.items()},
            build=port.build_identity, expected_frontier=frontier, start_ns=started,
            deadline_ns=deadline, input_authority=lease.input_guard.observation(),
            model_authority=lease.model_guard.observation(),
            maximum_explicit_methods={"anchor":4, "readout":3, "compare":9}[operation],
            maximum_predictions=2 if operation == "compare" else 1))
        port._compiled.check()
        lease.check("before_actual_editable_native_child")
        require(time.monotonic_ns() < deadline, "editable_deadline_before_native_child")
        input_token = lease.input_guard.dispatch("editable_native_child", execution)
        dispatch_entered = True
        try:
            child = run_child(port._compiled.binary_path, directory/"REQUEST.json",
                directory/"rust", directory, lease.model_guard, execution, deadline)
        finally:
            if child is None and (directory/"CHILD_FINISH.json").is_file():
                try:
                    retained = decoded(read_bounded(directory/"CHILD_FINISH.json", MAX_CONTROL))
                    require(retained["schema"] == "hepta.memory-router.rust-child.v2"
                            and retained["execution_id"] == execution,
                            "editable_retained_owned_child_identity")
                    child = retained
                except BaseException as error:
                    completion_errors.append(dict(phase="retained_child_confirmation",
                        type=type(error).__name__, error=str(error)[:1024]))
            if (input_token is not None and child is not None
                    and child.get("confirmed_quiescent") is True
                    and type(child.get("pid")) is int
                    and type(child.get("wait4_rusage")) is dict
                    and child["wait4_rusage"].get("pid") == child["pid"]):
                try:
                    lease.input_guard.complete(input_token, status="returned"
                        if child.get("returncode") == 0 and child.get("reason") is None
                        else "failed_confirmed_quiescent")
                    input_token = None
                except BaseException as error:
                    completion_errors.append(dict(phase="input_completion_record",
                        type=type(error).__name__, error=str(error)[:1024]))
        port._compiled.check()
        rb = inspect(directory/"rust", request, execution)
        observed = observe(rb, operation, models, endpoints, anchor, frontier, execution)
        require(child is not None and child["schema"] == "hepta.memory-router.rust-child.v2"
                and child["returncode"] == 0 and child["reason"] is None
                and child["confirmed_quiescent"] is True
                and child["authority_completion_recorded"] is True
                and child["wait4_rusage"] is not None
                and child["wait4_rusage"]["pid"] == child["pid"]
                and input_token is None and not completion_errors,
                "editable_native_child_not_fully_confirmed")
        MemoryBuilder._stdout(directory, directory/"rust", rb, execution, child)
        require(observed["kind"] != "fatal",
                "editable_fatal_native_outcome:"+str(observed.get("reason", ""))[:2048])
        prepared = issue_v1.prepare(port, observed, models, endpoints, rb, execution, frontier)
        require(time.monotonic_ns() < deadline, "editable_deadline_after_native_validation")
        lease.publication()
        receipt = dict(schema="hepta.editable-feedback.native-attempt.v1",
            status="verified_before_private_issuance", execution_id=execution,
            directory=str(directory), child=child, operation=operation,
            models={role:model.identity for role, model in models.items()},
            build=port.build_identity, summary=prepared.summary,
            result_digest=digest(rb.result_bytes), journal_digest=digest(rb.journal_bytes),
            counters=rb.result["counters"], input_authority=lease.input_guard.observation(),
            model_authority=lease.model_guard.observation(), dispatch_entered=True,
            validation_wall_ns=time.monotonic_ns()-started,
            validation_thread_cpu_ns=time.thread_time_ns()-cpu,
            cost_scope="entry through validation; excludes receipt publication and return")
        publish_json(directory/"VERIFIED.json", receipt)
        lease.publication()
        require(time.monotonic_ns() < deadline, "editable_deadline_before_private_issuance")
        issue_v1.publish(port, prepared)
        port._append_attempt(dict(receipt, status="privately_issued",
            return_wall_ns=time.monotonic_ns()-started,
            return_thread_cpu_ns=time.thread_time_ns()-cpu))
        lease.publication()
        require(time.monotonic_ns() < deadline, "editable_deadline_before_native_return")
        return prepared.answer
    except BaseException as primary:
        port._failed = True
        if not dispatch_entered:
            observed_calls = dict(actual_explicit_methods=0, actual_predictions=0,
                                  scope="no child invocation entered")
        elif rb is not None:
            observed_calls = dict(counters=rb.result["counters"],
                                  unknown_explicit_method_tail=0)
        else:
            try:
                observed_calls = failed_prefix(directory/"rust", execution)
            except BaseException as error:
                observed_calls = dict(unknown_actual_tail=None,
                    readback_error=dict(type=type(error).__name__, message=str(error)[:1024]))
        retained = dict(origins=(), gains=(), decision=None)
        if prepared is not None:
            retained = dict(origins=tuple(x.identity for x in prepared.origins
                                if port._origins.get(x.identity) is x),
                gains=tuple(x.identity for x in prepared.gains if port._gains.get(x.identity) is x),
                decision=(prepared.decision.identity
                    if prepared.decision is not None
                    and port._decisions.get(prepared.decision.identity) is prepared.decision else None))
        failure = dict(schema="hepta.editable-feedback.native-attempt.v1",
            status="failed", execution_id=execution, directory=str(directory), child=child,
            operation=operation, models={role:model.identity for role, model in models.items()},
            dispatch_entered=dispatch_entered, observed_calls=observed_calls,
            input_dispatch_pending=input_token is not None, completion_errors=completion_errors,
            private_evidence_prefix_preserved=retained,
            error_type=type(primary).__name__, error=str(primary)[:2048],
            wall_ns=time.monotonic_ns()-started, thread_cpu_ns=time.thread_time_ns()-cpu,
            retry_allowed=False, owner_or_registry_reset=False)
        if not port._attempts or decoded(port._attempts[-1]).get("execution_id") != execution:
            try:
                port._append_attempt(failure)
            except BaseException as error:
                failure["in_memory_retention_error"] = (
                    type(error).__name__, str(error)[:1024])
        port._last_error = failure
        try:
            publish_json(directory/"FAILURE.json", failure)
        except BaseException as error:
            port._last_error = dict(primary=failure,
                secondary_retention_error=(type(error).__name__, str(error)[:1024]))
        raise
