"""Three pure classifier cases, once at cohort index 1; no network or codec."""
import errno
import socket
from urllib.error import URLError
from fresh_io import parse,stable,checked
from range_resumable import transient

CASE_IDS=("D01_temporary_dns","D02_permanent_dns","D03_other_url_error")

def initial_stats():
    return {"phase":"NOT_STARTED","cases_attempted":0,"top_level_calls_attempted":0,
            "top_level_calls_returned":0,"returns_retained":0,"calls_raised":0,
            "raised_records_retained":0,"assertions_passed":0,"network_calls":0,
            "codec_calls":0,"first_failure":None}

def specifications():
    return (
        (CASE_IDS[0],URLError(socket.gaierror(socket.EAI_AGAIN,"synthetic temporary DNS")),True),
        (CASE_IDS[1],URLError(socket.gaierror(socket.EAI_NONAME,"synthetic permanent DNS")),False),
        (CASE_IDS[2],URLError(PermissionError(errno.EACCES,"synthetic nontransport error")),False))

def input_record(name,error,expected):
    reason=error.reason
    return {"case":name,"wrapper_module":type(error).__module__,"wrapper_class":type(error).__name__,
            "reason_module":type(reason).__module__,"reason_class":type(reason).__name__,
            "reason_errno":reason.errno,"reason_repr":repr(reason),"expected":expected}

def run(output,ordinal,stats):
    records=[];primary=None
    if ordinal!=1:
        stats["phase"]="NOT_RUN_OTHER_INDEX"
        report={"schema":"natural400.range-dns-classification.v1","fixed_selection_index":ordinal,
                "case_ids":list(CASE_IDS),"status":"NOT_RUN_OTHER_INDEX","records":[],
                "actual":dict(stats),"schedule":"Only index 1 executes these cases; serial controller requires its complete success before later starts."}
        output.json("DNS_CLASSIFICATION.json",report)
        return report
    stats["phase"]="RUNNING"
    try:
        for name,error,expected in specifications():
            output.check()
            request=input_record(name,error,expected)
            intent=output.record("dns_classification_intent",request)
            stats["cases_attempted"]+=1;stats["top_level_calls_attempted"]+=1
            try:
                actual=transient(error)
            except BaseException as exc:
                stats["calls_raised"]+=1
                output.record("dns_classification_raised",{"case":name,
                    "error":{"class":type(exc).__name__,"message":str(exc)}})
                stats["raised_records_retained"]+=1
                raise
            stats["top_level_calls_returned"]+=1
            # A completed classifier return is durable before type/value inspection.
            returned=output.record("dns_classification_return",{"case":name,"return":actual})
            stats["returns_retained"]+=1
            records.append({"request":request,"intent":intent,"returned":returned})
            if type(actual) is not bool or actual is not expected:
                raise ValueError("Classifier expectation: "+name)
            stats["assertions_passed"]+=1
    except BaseException as exc:
        primary=exc
        stats["first_failure"]={"class":type(exc).__name__,"message":str(exc),
                                "pending_output":output.pending}
    finally:
        stats["phase"]="PASSED" if primary is None else "FAILED"
        report={"schema":"natural400.range-dns-classification.v1","fixed_selection_index":ordinal,
                "case_ids":list(CASE_IDS),"status":stats["phase"],"records":records,
                "actual":dict(stats),"scope":"Three top-level pure calls; URLError.reason recursion is inside each call. No network, library model, GET, container or codec."}
        try:output.json("DNS_CLASSIFICATION.json",report)
        except BaseException as exc:
            stats["phase"]="FAILED"
            if primary is None:
                primary=exc
                stats["first_failure"]={"class":type(exc).__name__,"message":str(exc),
                                        "pending_output":output.pending}
            else:primary.add_note("Additional pure-classification finalization: "+repr(exc))
    if primary is not None:raise primary
    return report

def readback(window,ordinal):
    report=parse(stable(window/"DNS_CLASSIFICATION.json",65536))
    if (report["schema"]!="natural400.range-dns-classification.v1"
        or report["fixed_selection_index"]!=ordinal or report["case_ids"]!=list(CASE_IDS)):
        raise ValueError("Exact pure-classification identity")
    expected_stats=initial_stats()
    if ordinal!=1:
        expected_stats["phase"]="NOT_RUN_OTHER_INDEX"
        if report["status"]!="NOT_RUN_OTHER_INDEX" or report["records"]!=[] or report["actual"]!=expected_stats:
            raise ValueError("Do not label unexecuted cases as passed")
        return report
    expected_stats.update(phase="PASSED",cases_attempted=3,top_level_calls_attempted=3,
                          top_level_calls_returned=3,returns_retained=3,assertions_passed=3)
    if report["status"]!="PASSED" or report["actual"]!=expected_stats or len(report["records"])!=3:
        raise ValueError("Complete actual three-case classification")
    for record,(name,error,expected) in zip(report["records"],specifications()):
        request=input_record(name,error,expected)
        if record["request"]!=request or parse(checked(window,record["intent"],65536))!=request:
            raise ValueError("Original pure-case intent")
        actual=parse(checked(window,record["returned"],65536))
        if (set(actual)!={"case","return"} or actual["case"]!=name
            or type(actual["return"]) is not bool or actual["return"] is not expected):
            raise ValueError("Original pure-case return, not recomputation")
    return report
