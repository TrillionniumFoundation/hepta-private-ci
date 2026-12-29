"""Eighteen fixed pure pre-GET checks; no DNS, HTTP, model or file-source access."""
from copy import deepcopy
import errno
from http.client import IncompleteRead
import socket
from urllib.error import HTTPError, URLError
from origin_io import ContractError, error_projection, require
from resume_http import NetworkFault, original_error, transient
from resume_seed import MODEL, pending_geometry, shape_window

def _attempt(attempt, start, count, complete):
    return {"asset":MODEL,"window":0,"attempt":attempt,"start":start,"end":107,
        "method":"GET","kind":"range","bytes_durable":count,"bytes_returned":count,
        "path":"returns/%s/window_000000_attempt_%d.raw"%(MODEL,attempt),
        "actual_file":{"bytes":count,"sha256":str(attempt)*64},"sha256":str(attempt)*64,
        "seal_errors":[],"segments":[{"offset":0,"bytes":count,"read_requested":count,
                                      "exception_partial":False,"sha256":str(attempt)*64}],
        "complete":complete,"normal_function_return":complete,
        "error":None if complete else {"type":"synthetic.TimeoutError"},
        "private_error":None if complete else {"synthetic":True}}

def _window(records):
    return {"asset":MODEL,"index":0,"start":100,"end":107,"bytes":8,"attempts":records}

def run(retain):
    require(callable(retain), "complete pure-return retainer")
    cases = (
        ("gaierror_again",NetworkFault(socket.gaierror(socket.EAI_AGAIN,"fixture"),"open"),True),
        ("url_gaierror_again",NetworkFault(URLError(socket.gaierror(socket.EAI_AGAIN,"fixture")),"open"),True),
        ("gaierror_noname",NetworkFault(socket.gaierror(socket.EAI_NONAME,"fixture"),"open"),False),
        ("gaierror_fail",NetworkFault(socket.gaierror(socket.EAI_FAIL,"fixture"),"open"),False),
        ("generic_negative_errno",NetworkFault(OSError(socket.EAI_AGAIN,"fixture"),"open"),False),
        ("message_match_is_not_type",NetworkFault(URLError("[Errno -3] Temporary failure in name resolution"),"open"),False),
        ("HTTP403",NetworkFault(HTTPError("https://huggingface.co/fixture",403,"fixture",{},None),"open"),False),
        ("HTTP503",NetworkFault(HTTPError("https://huggingface.co/fixture",503,"fixture",{},None),"open"),False),
        ("existing_timeout",NetworkFault(TimeoutError("fixture"),"read"),True),
        ("existing_connection_reset",NetworkFault(ConnectionResetError(errno.ECONNRESET,"fixture"),"read"),True),
        ("local_contract",NetworkFault(ContractError("fixture local identity"),"read"),False),
        ("unwrapped_error_is_not_transport_call",socket.gaierror(socket.EAI_AGAIN,"fixture"),False))
    results=[]
    for number,(name,error,expected) in enumerate(cases,1):
        value=transient(error)
        projection=error_projection(original_error(error))
        row={"index":number,"name":name,"returned":True,"value":value,
             "expected":expected,"projection":projection,"synthetic":True,
             "DNS_calls":0,"HTTP_calls":0}
        retain("pure/%02d_%s.json"%(number,name),row)
        require(type(value) is bool and value is expected, "fixed pure classification")
        if name=="url_gaierror_again":
            require(projection["inner_exception"]=={"type":"socket.gaierror","errno":socket.EAI_AGAIN},
                    "structured original inner type and errno")
        results.append(row)
    full=_window([_attempt(1,100,8,True)])
    split=_window([_attempt(1,100,2,False),_attempt(2,102,6,True)])
    overlap=deepcopy(split);overlap["attempts"][1]["start"]=101
    missing=deepcopy(split);missing["attempts"][1]["bytes_durable"]=5
    wrong_path=deepcopy(full);wrong_path["attempts"][0]["path"]="returns/other/raw"
    ledger=(("one_complete_window",lambda:shape_window(full,0,100,107),False),
            ("partial_then_remaining",lambda:shape_window(split,0,100,107),False),
            ("overlap_rejected",lambda:shape_window(overlap,0,100,107),True),
            ("missing_byte_rejected",lambda:shape_window(missing,0,100,107),True),
            ("different_part_path_rejected",lambda:shape_window(wrong_path,0,100,107),True),
            ("fixed_actual_extent_accounting",lambda:pending_geometry(
                1488915288,477237522,2097152,list(range(385)),{385:1310720,387:262144}),False))
    for number,(name,call,rejection) in enumerate(ledger,13):
        try:
            value=call();error=None
        except ContractError as exc:
            value=None;error=error_projection(exc)
        row={"index":number,"name":name,"returned":error is None,"value":value,
             "error":error,"expected_rejection":rejection,"synthetic":True,
             "prior_payload_reads":0,"HTTP_calls":0}
        retain("pure/%02d_%s.json"%(number,name),row)
        require((error is not None) is rejection,"fixed pure ledger outcome")
        if number==18:
            require(len(value)==98 and sum(b-a+1 for _,a,b in value)==202701382
                    and 202701382+36864581==239565963
                    and value[0]==(385,1285951762,1286738193),
                    "fixed exact remaining byte arithmetic")
        results.append(row)
    return {"schema":"hepta.model-bounded-resume.pure.v1","passed":True,"cases":18,
        "classification":12,"ledger":6,"expected_ledger_rejections":3,
        "DNS_calls":0,"HTTP_calls":0,"model_imports":0,"prior_payload_reads":0,
        "all_return_records_retained_before_assert":True,
        "not_a_network_or_complete_prior_admission_result":True,"results":results}
