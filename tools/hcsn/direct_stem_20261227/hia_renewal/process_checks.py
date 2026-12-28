"""Independent prefix readback and qualification gates for local process batches."""
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import io
import json

from .native_renewal import (Q, NATIVE_SHA, PROFILE_SHA, require, exception_record)
from .process_owner import ProcessSession
from .process_reference import frozen_bytes
from .process_wire import WireError
from .semantic_storage import encoded
from .state_router_native_support import PREFIX_SHA, bias


def admission_probe(journal, trace):
    owner = ProcessSession()
    initial, history = owner.snapshot(), owner.histories()
    unit = F(3,2048)
    first = owner.stage(bias(initial.active.parameters,unit),expected=initial)
    pending = owner.snapshot()
    second = owner.stage(bias(initial.active.parameters,2*unit),expected=pending)
    journal.append("aggregate_probe",dict(scheduler="atomic_batch",unit=unit,initial=initial,history=history,
        first=first,pending=pending,second=second,after=owner.snapshot(),
        same_pending_object=owner.snapshot() is pending,backend_invocations=0))
    require(first.accepted and first.nu_pair == F(3,16)*unit
            and not second.accepted and second.nu_pair == F(3,8)*unit
            and second.reason == "aggregate_functional_drift"
            and owner.snapshot() is pending and owner.histories() == history,
            "process active-anchored aggregate probe")
    record = dict(scheduler="atomic_batch",unit=unit,first=first,second=second,
        pending_parameters=pending.staged.parameters,preserved=True,backend_invocations=0)
    trace.append("aggregate_probe",record)
    return record


def expected_failure(owner, pool, journal, trace, fault):
    reasons = {"missing":"process_EOF_before_response", "duplicate":"process_envelope_identity",
               "timeout":"process_response_timeout"}
    before = owner.snapshot()
    verdict = owner.stage(bias(before.active.parameters,F(1,1024)),expected=before)
    require(verdict.accepted,"process failure probe stage")
    pending,history = owner.snapshot(),owner.histories()
    journal.append("failure_probe_before",dict(owner=pending,histories=history,verdict=verdict,fault=fault))
    try:
        owner.advance(value_ages=(0,)*8,feature_ages=(0,)*8,parameter_age=0,expected=pending)
    except WireError as error:
        observed = exception_record(error)
    else:
        raise ArithmeticError("registered process fault did not refuse")
    after,after_history = owner.snapshot(),owner.histories()
    require(observed["message"] == reasons[fault] and after == replace(pending,poisoned=True)
            and history == after_history and after.active is pending.active and after.staged is pending.staged
            and after.state is pending.state and owner.cleanup_error is None and pool.closed
            and pool.failed and pool.tasks == 0,"process fault atomic failure state")
    journal.append("failure_probe_after",dict(owner=after,histories=after_history,error=observed,
                                            fully_returned_process_batches=pool.tasks))
    try:
        owner.advance(value_ages=(0,)*8,feature_ages=(0,)*8,parameter_age=0,expected=after)
    except RuntimeError as error:
        retry = exception_record(error)
    else:
        raise ArithmeticError("poisoned process owner retried backend")
    require(retry["message"] == "hybrid_owner_poisoned" and owner.snapshot() is after
            and pool.tasks == 0,"process poison retry gate")
    trace.append("failure_probe",dict(fault=fault,pending_generation=pending.staged.generation,
        original_state=pending.state,after_state=after.state,transition=after.transition,
        poison_only=True,history_preserved=True,initial_returned_worker=0,
        missing_worker=1,expected_refusal=observed["message"],retry_refused=retry["message"]))
    return dict(expected_fault=fault,observed_refusal=observed,retry_refusal=retry,
        owner_publications=0,old_snapshot_and_histories_preserved=True,poisoned=True,
        native_instruction_overlap_claim=False,overlap_qualification_applies=False)


def prefix_readback(pool, slot, snapshot, expected_calls, outcome, identities):
    require(snapshot["path"] == "NATIVE_RETURNS.jsonl" and snapshot["closed"] is True
            and snapshot["poisoned"] is False and snapshot["pending_request"] is None,
            "process native prefix closed state")
    for key in ("requests","invocations_observed","returns_observed","durable_outcomes"):
        require(type(snapshot[key]) is int and snapshot[key] == expected_calls,
                "process actual scalar denominator")
    require(snapshot["exceptions_observed"] == 0 and
            snapshot["durable_records"] == 2*expected_calls+2, "process prefix complete records")
    raw = frozen_bytes(pool.output/str(slot)/snapshot["path"],snapshot["durable_bytes"],
                       snapshot["durable_prefix_sha256"],64*1024*1024)
    previous, count, requests, returns, size = "0"*64,0,0,0,0
    pending = None
    stream = io.BytesIO(raw)
    while True:
        line = stream.readline(256*1024+1)
        if not line:
            break
        require(len(line) <= 256*1024 and count+1 <= snapshot["durable_records"]
                and size+len(line) <= snapshot["durable_bytes"],"process prefix frozen read bounds")
        record = json.loads(line)
        require(encoded(record) == line and type(record["sequence"]) is int
                and record["sequence"] == count and record["previous_sha256"] == previous,
                "process native canonical event chain")
        kind,data = record["kind"],record["data"]
        if count == 0:
            require(kind == "header" and data["native_sha256"] == NATIVE_SHA
                    and data["profile_sha256"] == PROFILE_SHA
                    and data["runtime_source_sha256"] == PREFIX_SHA,"process pinned native header")
        elif count == snapshot["durable_records"]-1:
            require(kind == "terminal" and data["outcome"] == outcome and pending is None,
                    "process native terminal")
        elif kind == "request":
            require(pending is None and data["call_sequence"] == requests+1,
                    "process native matching request")
            task,coordinate = requests//2,requests%2
            location = data["location"]
            cell = 2*(task%2)+slot
            require(location["owner"] == pool.owner and location["worker"] == slot
                    and location["transition"] == task and location["cell"] == cell
                    and location["logical_version"] in identities.new_versions
                    and location["executed_version"] in identities.new_versions,
                    "process native request owner/slot/clock/version")
            coefficients = identities.new_versions[location["executed_version"]].parameters.coefficients[cell]
            mixed = location["mixed_state"]
            require(type(mixed) is list and len(mixed) == 2 and
                    all(type(word) is int and 0<=word<=Q for word in mixed),"process prefix Q24 input")
            db,g,rb,da,ra = coefficients
            function,arguments = ("renewal_b_q24",[mixed[0],mixed[1],db,g,rb]) if coordinate == 0 else (
                "renewal_a_q24",[mixed[1],da,ra])
            require(data["function"] == function and data["arguments"] == arguments,
                    "process actual native scalar arguments")
            response = pool.batches[task]["worker_responses"][slot] if task < len(pool.batches) else (
                pool.slots[slot].last_result)
            require(response is not None and response["task"] == task
                    and response["slot"] == slot,"process returned native pair identity")
            pending = (requests+1,response["result"][coordinate])
            requests += 1
        elif kind == "returned":
            require(pending is not None and data["call_sequence"] == pending[0]
                    and type(data["raw_return"]) is int and data["raw_return"] == pending[1]
                    and data["raw_type"] == "int","process raw scalar return agrees with checked batch")
            returns += 1
            pending = None
        else:
            require(False,"unexpected process native prefix kind")
        previous,count,size = hashlib.sha256(line).hexdigest(),count+1,size+len(line)
    require(count == snapshot["durable_records"] and size == snapshot["durable_bytes"]
            and previous == snapshot["last_durable_record_sha256"]
            and requests == returns == expected_calls and pending is None,"complete process native readback")
    return dict(slot=slot,actual_scalar_requests=requests,actual_scalar_returns=returns,
                durable_bytes=size,durable_records=count,sha256=snapshot["durable_prefix_sha256"],
                independently_checked_raw_arguments_and_returns=True,new_Cell_evaluations=0)


def final_workers(pool, identities, *, fault):
    report = pool.final_report
    require(report is not None and not report["cleanup_errors"]
            and report["worker_group_cpu_complete"] is True
            and len(report["worker_processes"]) == 2,"process complete final worker reports")
    retained = []
    for slot,item in enumerate(report["worker_processes"]):
        worker = item["actual_worker_result"]
        pairs = 128 if fault == "none" else (1 if slot == 0 else 0)
        reason = "completed" if fault == "none" else ("aborted" if slot == 0 else "injected_"+fault)
        require(item["slot"] == slot and item["returncode"] == 0 and item["stdout_EOF"] is True
                and item["decode_error"] is None and worker is not None
                and worker["owner"] == pool.owner and worker["contract"] == pool.contract
                and worker["mode"] == "native" and worker["reason"] == reason
                and worker["error"] is None and not worker["retention_errors"]
                and worker["source"] == worker["source_after"] and worker["source_binding_error"] is None
                and worker["backend_pair_attempts"] == worker["backend_pairs_returned"] == pairs
                and worker["reference_pair_evaluations"] == 0
                and worker["unfinished_backend_pair_work"] == 0,"process actual final native work")
        retained.append(prefix_readback(pool,slot,worker["native_return_prefix"],2*pairs,
            "scientific_checks_completed" if fault == "none" else "failed",identities))
    return retained


def overlap_gate(pool):
    batches = pool.batches
    values = []
    for index,record in enumerate(batches):
        responses = record["worker_responses"]
        require(record["task"] == index and len(responses) == 2 and
                [item["slot"] for item in responses] == [0,1],"process main interval identity")
        overlap = max(0,min(item["work_end_ns"] for item in responses) -
                        max(item["work_start_ns"] for item in responses))
        require(overlap == record["overlap_ns"],"process interval intersection readback")
        values.append(overlap)
    observed = dict(main_batches=len(values),positive_overlap_batches=sum(value>0 for value in values),
        sum_worker_work_intersections_ns=sum(values),minimum_overlap_ns=min(values) if values else None,
        maximum_overlap_ns=max(values) if values else None,
        includes_native_prefix_retention=True,native_instruction_overlap_claim=False,training_speedup_claim=False)
    require(len(values) == 128 and observed["positive_overlap_batches"] >= 1,
            "no naturally observed main process work overlap")
    return observed
