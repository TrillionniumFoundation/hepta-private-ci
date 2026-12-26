"""Complete only the fifteen unobserved fixed HEADs; never GET or follow redirects."""
from hashlib import sha256
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener
from fresh_io import parse

SELECTED_SHA = "7ac4267dbccc592657a3f93e8b77fca90a30f05eae28b03c2713921a160ad76b"
PRIOR_SHA = "7ca0296666547d196e7bb6d9627394fc17c9205a92bb7e062ed368fb86e4b53a"
EPISODES = ("P25_05","P30_113","P18_08","P31_06","P29_02","P05_08","P35_103",
            "P27_101","P10_03","P19_06","P21_01","P01_103","P20_04","P23_02","P13_05","P24_01")
KEYS = ("Content-Length","Content-Type","Content-Encoding","Transfer-Encoding",
        "ETag","Last-Modified","Location","Content-Range","Accept-Ranges")
REQUEST_HEADERS = {"Accept-Encoding":"identity","User-Agent":"hepta-frozen-fresh-metadata/2"}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

def admit(selected_raw, prior_raw):
    if type(selected_raw) is not bytes or len(selected_raw)!=8351 or sha256(selected_raw).hexdigest()!=SELECTED_SHA:
        raise ValueError("Original fixed selection bytes")
    if type(prior_raw) is not bytes or len(prior_raw)!=480 or sha256(prior_raw).hexdigest()!=PRIOR_SHA:
        raise ValueError("Original paid first HEAD bytes")
    selected=parse(selected_raw)
    if selected.get("schema")!="natural400.fresh-selected-metadata.v2":
        raise ValueError("Original selection schema")
    rows=selected["selected"]
    if len(rows)!=16 or tuple(r["episode_id"] for r in rows)!=EPISODES:
        raise ValueError("Fixed sixteen in original order")
    if len({r["source_url"] for r in rows})!=16:
        raise ValueError("Unique fixed URLs")
    for row in rows:
        u=urlsplit(row["source_url"])
        if u.scheme!="https" or u.netloc!="data.bris.ac.uk" or u.username or u.password or u.query or u.fragment:
            raise ValueError("Exact official public HTTPS origin")
    prior=parse(prior_raw)
    if (prior["index"]!=0 or prior["episode_id"]!=EPISODES[0] or prior["status"]!=200
        or prior["url"]!=rows[0]["source_url"] or prior["final_url"]!=prior["url"]
        or prior["headers"]["Content-Length"]!=["5614967064"]):
        raise ValueError("Actual first HEAD identity")
    return rows,prior

def error_value(exc):
    value={"class":type(exc).__name__,"module":type(exc).__module__,"message":str(exc),"repr":repr(exc)}
    reason=getattr(exc,"reason",None)
    if reason is not None:
        value["reason"]={"class":type(reason).__name__,"module":type(reason).__module__,"message":str(reason),"repr":repr(reason)}
    errno=getattr(exc,"errno",None)
    value["errno"]=errno if type(errno) is int else None
    return value

def response_value(response,index,row,kind,elapsed,error=None):
    # Preserve duplicate header lines and their order. This is parsed HTTP header
    # evidence, not a claim that urllib exposes the exact TLS/wire header octets.
    pairs=[[k,v] for k,v in response.headers.raw_items()]
    return {"index":index,"episode_id":row["episode_id"],"url":row["source_url"],
            "method":"HEAD","request_headers":dict(REQUEST_HEADERS),
            "kind":kind,"status":response.status if hasattr(response,"status") else response.code,
            "final_url":response.geturl(),"header_pairs":pairs,
            "headers":{k:response.headers.get_all(k,[]) for k in KEYS},
            "elapsed_seconds":elapsed,"error":error,
            "response_body_read_calls":0,"response_body_bytes":0}

def summarize(raw,*,inherited):
    h=raw.get("headers",{})
    lengths=h.get("Content-Length",[])
    size=None;issues=[]
    if len(lengths)==1 and type(lengths[0]) is str and lengths[0].isascii() and lengths[0].isdigit():
        size=int(lengths[0])
        if size<=0:issues.append("nonpositive_length")
    else:issues.append("missing_or_nonunique_decimal_length")
    if raw.get("status")!=200:issues.append("not_http_200")
    if raw.get("final_url")!=raw["url"]:issues.append("url_changed")
    if h.get("Content-Encoding",[]) not in ([],["identity"]):issues.append("not_identity_encoding")
    if h.get("Content-Range",[]):issues.append("unexpected_content_range_on_full_head")
    if h.get("Location",[]):issues.append("location_header")
    if raw.get("error") is not None:issues.append("retained_transport_or_http_error")
    ar=h.get("Accept-Ranges") if "Accept-Ranges" in h else None
    return {"index":raw["index"],"episode_id":raw["episode_id"],
            "origin":"inherited_original_first_HEAD" if inherited else "one_new_HEAD",
            "status":raw.get("status"),"size_bytes":size,
            "exceeds_original_512MiB_full_GET_cap":None if size is None else size>512*1024**2,
            "accept_ranges_header_values":ar,
            "accept_ranges_was_captured":ar is not None,
            "advertises_byte_ranges":None if ar is None else any(token.strip().lower()=="bytes" for v in ar for token in v.split(",")),
            "actual_byte_range_GET_tested":False,"ETag":h.get("ETag",[]),
            "Last-Modified":h.get("Last-Modified",[]),"Content-Type":h.get("Content-Type",[]),
            "metadata_issues":issues,"full_media_md5_verified":False,"full_media_sha256_verified":False}

def complete(selected_raw, prior_raw, *, output):
    output.put("SELECTED_METADATA.original.json",selected_raw)
    output.put("PRIOR_HEAD.original.json",prior_raw)
    rows,prior=admit(selected_raw,prior_raw)
    output.record("prior_head_reused",{"source_sha256":PRIOR_SHA,"original":prior,
        "prior_phase_remains_failed":True,"reason":"Original 512 MiB full-GET admission refused 5614967064 bytes",
        "prior_Accept_Ranges_not_captured":True,"new_request_for_index_zero":False})
    answers=[prior];summaries=[summarize(prior,inherited=True)]
    attempts=[];observed=[];returns=[];failure=None
    opener=build_opener(HTTPSHandler(),NoRedirect())
    try:
        for index in range(1,16):
            output.check()
            row=rows[index];started=time.monotonic()
            intent={"index":index,"episode_id":row["episode_id"],"url":row["source_url"],
                    "method":"HEAD","headers":dict(REQUEST_HEADERS),"socket_timeout_seconds":15,
                    "automatic_retry":False,"automatic_redirect":False,"body_read_allowed":False}
            output.record("head_intent",intent)
            attempts.append({"index":index,"start_monotonic":started})
            response=None;answer=None;request_error=None;fatal=None
            try:
                response=opener.open(Request(row["source_url"],method="HEAD",headers=REQUEST_HEADERS),timeout=15)
            except HTTPError as exc:
                response=exc;request_error=exc
            except (URLError,TimeoutError,OSError) as exc:
                request_error=exc
            except BaseException as exc:
                request_error=exc;fatal=exc
            try:
                elapsed=time.monotonic()-started
                if response is not None:
                    answer=response_value(response,index,row,"http_error" if request_error is not None else "response",
                                          elapsed,None if request_error is None else error_value(request_error))
                else:
                    answer={"index":index,"episode_id":row["episode_id"],"url":row["source_url"],
                            "method":"HEAD","request_headers":dict(REQUEST_HEADERS),
                            "kind":"transport_error" if fatal is None else "unexpected_exception",
                            "status":None,"final_url":None,"header_pairs":[],"headers":{},
                            "elapsed_seconds":elapsed,"error":error_value(request_error),
                            "remote_HEAD_effect_unknown":True,
                            "response_body_read_calls":0,"response_body_bytes":0}
                # Durable actual return/error BEFORE semantic classification or deadline.
                observed.append({"index":index,"kind":answer["kind"],"status":answer.get("status")})
                descriptor=output.record("head_return",answer)
                returns.append({"index":index,"record":descriptor})
                answers.append(answer)
            except BaseException as exc:
                if fatal is None:fatal=exc
                else:fatal.add_note("Additional return-retention error: "+repr(exc))
            finally:
                if response is not None:
                    try:response.close()
                    except BaseException as exc:
                        try:output.record("head_close_error",{"index":index,"error":error_value(exc)})
                        except BaseException as retain_exc:exc.add_note("Close-error retention failed: "+repr(retain_exc))
                        if fatal is None:fatal=exc
                        else:fatal.add_note("Additional response-close error: "+repr(exc))
            if fatal is not None:raise fatal
            summary=summarize(answer,inherited=False)
            summaries.append(summary)
            output.record("head_metadata_classification",summary)
        result={"schema":"natural400.remaining-head-metadata-result.v1","complete_fixed_matrix":True,
                "selected_sha256":SELECTED_SHA,"prior_head_sha256":PRIOR_SHA,
                "raw_observations":answers,"summaries":summaries,
                "new_HEAD_attempts":len(attempts),"new_HEAD_responses_or_errors_observed":len(observed),
                "new_HEAD_returns_or_errors_retained":len(returns),
                "inherited_HEAD_observations":1,"new_index_zero_HEADs":0,
                "all_new_HEAD_HTTP200":all(a.get("status")==200 and a.get("error") is None for a in answers[1:]),
                "new_GET_attempts":0,"new_Range_requests":0,"response_body_read_calls":0,"response_body_bytes":0,
                "retries":0,"redirects_followed":0,"substitutions":0,"selection_changed":False,
                "network_errors_are_metadata_outcomes_not_media_readiness":True,
                "all_source_checksums_still_unverified":True,"prior_phase_remains_FAILED":True}
        output.json("RESULT.json",result)
        if [r["index"] for r in attempts]!=list(range(1,16)) or [r["index"] for r in returns]!=list(range(1,16)):
            raise ValueError("Exactly one attempted/retained observation per remaining source")
        return result
    except BaseException as exc:
        failure=exc
        raise
    finally:
        prefix={"attempts":attempts,"observed_returns_or_errors":observed,
                "retained_returns":returns,"completed_summaries":summaries,
                "error":None if failure is None else error_value(failure),
                "new_GET_attempts":0,"new_index_zero_HEADs":0,"no_automatic_replay":True}
        try:output.json("ACTUAL_PREFIX.json",prefix)
        except BaseException as exc:
            if failure is None:raise
            failure.add_note("Additional prefix-retention failure: "+repr(exc))
