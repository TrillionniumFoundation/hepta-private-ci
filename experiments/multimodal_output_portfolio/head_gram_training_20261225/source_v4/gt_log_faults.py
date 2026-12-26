"""Ten fixed I/O/counter cases. No QP solve, model, old input or transcendental call."""
import hashlib
import json
from pathlib import Path
import time
import traceback
import qp_store
from qp_arithmetic import Limited
from gt_qp_log import QPLog, LogFinalizationError, TOTAL_LOG_CAP
from checked_io import write_json

NAMES=("outside_deadline","after_end_deadline","inside_deadline","outside_arithmetic_cap",
       "channels_and_aggregate_cap","request_close_failure","role_close_failure",
       "both_close_failures","outside_partial_write","immutable_refusal_snapshot")


def attempt(function):
    try:
        value=function()
        return {"error":None,"returned":value}
    except BaseException as error:
        return {"error":{"type":type(error).__name__,"message":str(error),
                        "traceback":traceback.format_exc()},"returned":None}


def raw_records(root):
    result={}
    for path in sorted(Path(root).rglob("journal.jsonl")):
        raw=path.read_bytes()
        result[str(path.relative_to(root))]={"bytes":len(raw),
            "sha256":hashlib.sha256(raw).hexdigest(),"raw_hex":raw.hex()}
    return result


def fail_after_close(original,message,trace,name):
    def close():
        trace.append(name)
        original()
        raise OSError(message)
    return close


def make_case(name,root):
    # Declared fault inputs tighten the Work guard; they do not run a solver.
    q=QPLog(root/"logs",time.monotonic()+60)
    initial_work=q.work
    trace=[];extra={};operation=None
    if name in ("outside_deadline","after_end_deadline","inside_deadline","immutable_refusal_snapshot"):
        if name in ("after_end_deadline","inside_deadline"):
            q.begin("request")
            if name=="after_end_deadline":q.end()
        q.work.deadline=time.monotonic()-1
        operation=attempt(lambda:q.work.tick("float_parses"))
        if name=="immutable_refusal_snapshot":
            first=q.result()
            first["last_work_refusal_attempt"]["fields"]["counts"]["float_parses"]=999
            extra={"caller_mutated_copy":first["last_work_refusal_attempt"],
                   "fresh_copy":q.result()["last_work_refusal_attempt"]}
    elif name=="outside_arithmetic_cap":
        q.work.total_cap=0
        operation=attempt(lambda:q.work.tick("arithmetic_attempts"))
    elif name=="channels_and_aggregate_cap":
        q.emit("outside_before",value=1)
        q.begin("request");q.emit("inside",value=2);q.end()
        q.emit("outside_after",value=3)
        existing=raw_records(q.root)
        extra={"actual_prior_bytes":sum(v["bytes"] for v in existing.values()),
               "charged_prior_bytes":q.used,"prior_streams":existing,
               "fixture_injected_used":TOTAL_LOG_CAP-1}
        q.used=TOTAL_LOG_CAP-1
        q.work.deadline=time.monotonic()-1
        operation=attempt(lambda:q.work.tick("float_parses"))
        extra["after_refusal_bytes"]=sum(v["bytes"] for v in raw_records(q.root).values())
    elif name in ("request_close_failure","role_close_failure","both_close_failures"):
        if name in ("request_close_failure","both_close_failures"):
            q.begin("request")
            q.current.close=fail_after_close(q.current.close,"injected_request_close_after_actual_close",
                                             trace,"request_actual_close")
        if name in ("role_close_failure","both_close_failures"):
            q.role_events.close=fail_after_close(q.role_events.close,"injected_role_close_after_actual_close",
                                                 trace,"role_actual_close")
        else:
            original=q.role_events.close
            def role_close():
                trace.append("role_actual_close")
                original()
            q.role_events.close=role_close
        operation=attempt(q.close)
    elif name=="outside_partial_write":
        q.work.deadline=time.monotonic()-1
        original=qp_store.write_all
        def partial(fd,raw):
            original(fd,raw[:17])
            raise OSError("injected_partial_role_event_after_17_bytes")
        qp_store.write_all=partial
        try:operation=attempt(lambda:q.work.tick("float_parses"))
        finally:qp_store.write_all=original
    else:
        raise ValueError("Unknown fixed fixture")
    if not q.role_close_attempted:
        finalization=attempt(q.close)
    else:
        finalization={"error":None,"returned":None,"not_retried":True}
    result={"case":name,"operation":operation,"finalization":finalization,
        "counts_and_state":q.result(),"streams":raw_records(q.root),"trace":trace,"extra":extra,
        "same_Work_instance":q.work is initial_work,"new_QP_solves":0,"new_model_calls":0,
        "old_input_reads":0,"transcendental_calls":0,"fixture_counter_ticks_are_not_model_parses":True}
    write_json(root/"RETURN_BEFORE_ASSERT.json",result)
    return result


def check(record):
    name=record["case"];r=record["counts_and_state"];e=record["operation"]["error"]
    streams=record["streams"];counts=r["work_counts"]
    if (not record["same_Work_instance"] or counts["columns_started"]!=0
            or counts["columns_completed"]!=0 or counts["columns_failed"]!=0
            or r["completed_head_solves"]!=0 or r["completed_head_consumers"]!=0):
        raise AssertionError("The fault gate ran a QP or replaced Work")
    if name in ("outside_deadline","after_end_deadline","inside_deadline","immutable_refusal_snapshot"):
        if (e is None or e["type"]!="Limited" or e["message"]!="Cooperative deadline reached"
                or counts["float_parses"]!=1 or record["finalization"]["error"] is not None):
            raise AssertionError("The actual deadline refusal was masked or uncharged")
        key="request/journal.jsonl" if name=="inside_deadline" else "role_events/journal.jsonl"
        rows=[json.loads(x) for x in bytes.fromhex(streams[key]["raw_hex"]).splitlines()]
        if rows[-1]["event"]!="work_refused" or rows[-1]["fields"]["reason"]!="cooperative_deadline":
            raise AssertionError("No exact durable deadline event")
        if rows[-1]!=r["last_work_refusal_attempt"]:
            raise AssertionError("Refusal byte snapshot differs from written event")
        if name=="immutable_refusal_snapshot" and record["extra"]["fresh_copy"]["fields"]["counts"]["float_parses"]!=1:
            raise AssertionError("A returned metadata copy mutated the retained refusal")
    elif name=="outside_arithmetic_cap":
        if (e is None or e["type"]!="Limited" or e["message"]!="Exact arithmetic work cap exhausted"
                or counts["arithmetic_attempts"]!=1
                or r["last_work_refusal_attempt"]["fields"]["reason"]!="arithmetic_cap"):
            raise AssertionError("The tighter counter cap was masked or refunded")
    elif name=="channels_and_aggregate_cap":
        x=record["extra"]
        if (x["actual_prior_bytes"]!=x["charged_prior_bytes"]
                or x["after_refusal_bytes"]!=x["actual_prior_bytes"]
                or e is None or e["type"]!="RuntimeError"
                or e["message"]!="Aggregate QP original-prefix cap; no reset or refund"
                or r["actual_qp_log_bytes_attempted"]!=TOTAL_LOG_CAP-1
                or r["last_work_refusal_attempt"]["fields"]["reason"]!="cooperative_deadline"):
            raise AssertionError("The role channel bypassed the common cap or lost attempted refusal")
    elif name in ("request_close_failure","role_close_failure","both_close_failures"):
        expected=(["request_close"] if name=="request_close_failure" else
                  ["role_close"] if name=="role_close_failure" else ["request_close","role_close"])
        if (e is None or e["type"]!="LogFinalizationError"
                or [x["stage"] for x in r["close_errors"]]!=expected
                or not r["role_log"]["close_attempted"]
                or "role_actual_close" not in record["trace"]):
            raise AssertionError("Independent final close or original failure metadata was lost")
        if name=="request_close_failure" and not r["role_log"]["close_succeeded"]:
            raise AssertionError("A request-close failure suppressed the independent role close")
        if name!="request_close_failure" and r["role_log"]["close_succeeded"]:
            raise AssertionError("The injected role-close failure became success")
    elif name=="outside_partial_write":
        raw=bytes.fromhex(streams["role_events/journal.jsonl"]["raw_hex"])
        if (e is None or e["type"]!="OSError" or len(raw)!=17 or counts["float_parses"]!=1
                or r["last_work_refusal_attempt"]["fields"]["reason"]!="cooperative_deadline"
                or r["role_log"]["records"]!=0):
            raise AssertionError("A partial refusal write was discarded or falsely completed")
        intended=qp_store.encoded(r["last_work_refusal_attempt"])
        if raw!=intended[:17]:
            raise AssertionError("Original attempted bytes differ from the saved prefix")
    if name not in ("request_close_failure","role_close_failure","both_close_failures"):
        if not r["role_log"]["close_succeeded"] or r["close_errors"]:
            raise AssertionError("Unexpected finalization failure")
    return True


def run(root,deadline):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    results=[]
    for name in NAMES:
        if time.monotonic()>deadline:
            raise TimeoutError("Pure I/O cooperative budget exhausted before the next fixed case")
        path=root/name;path.mkdir()
        record=make_case(name,path)
        if time.monotonic()>deadline:
            raise TimeoutError("Pure I/O cooperative budget exhausted; the complete current case is retained")
        check(record)
        write_json(path/"CASE_RESULT.json",{"passed":True,"case":name})
        results.append(record)
    return {"passed":True,"role":"io","fixed_cases":len(results),"passed_names":list(NAMES),
        "new_QP_solves":0,"new_model_calls":0,"old_input_reads":0,"transcendental_calls":0,
        "new_parameter_updates":0,"counter_fixture_scope":"Only explicit tick/refusal/I/O; no real numeric parse or optimizer",
        "cases":results,"source_defect_addressed":"GT-LOG-1; request-external Work refusal has a live durable role channel"}
