"""Recover exactly two original CSV byte strings into private storage; never parse them."""
from hashlib import sha1,sha256
from http.client import IncompleteRead
import os
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.request import HTTPSHandler,HTTPRedirectHandler,ProxyHandler,Request,build_opener
from fresh_io import canonical,parse,relative,stable

REVISION="ea8b40457a400c3fffa1c7f406ef3dc169cc2522"
PREFIX="https://raw.githubusercontent.com/epic-kitchens/epic-kitchens-100-annotations/"+REVISION+"/"
FIXED={
 "train":{"filename":"EPIC_100_train.csv","bytes":8415872,
          "sha256":"a3a7ef2e397bd8af12bd0496b09d61b1f2c1f3f6e1726fa86af50a27f4855e87",
          "git_blob":"a7c4d226126f60bf1a15a7524092f7c731beeea9"},
 "validation":{"filename":"EPIC_100_validation.csv","bytes":1184998,
          "sha256":"35f7932ba0a1127a96cac215a98d35398946f343e3cea9ad6688ed17eee9d75d",
          "git_blob":"5683790a9b2e22834e3932849f9a8e40b4d273a3"}}
HEADER_KEYS=("Content-Length","Content-Type","Content-Encoding","Transfer-Encoding",
             "ETag","Last-Modified","Content-Range","Location")
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def response_value(response):
    return {"status":response.status,"final_url":response.geturl(),
            "headers":{key:response.headers.get_all(key,[]) for key in HEADER_KEYS},
            "parsed_header_pairs":[list(pair) for pair in response.headers.raw_items()]}
def err(exc):return {"class":type(exc).__name__,"message":str(exc)}
def validate_plan(raw):
    plan=parse(raw)
    if plan.get("schema")!="natural400.original-private-annotations-plan.v1" or plan.get("official_commit")!=REVISION:
        raise ValueError("Original immutable official revision")
    expected={k:{**v,"url":PREFIX+v["filename"]} for k,v in FIXED.items()}
    if plan.get("sources")!=expected or plan.get("GETs")!=2 or plan.get("retries")!=0:
        raise ValueError("Exactly the two original full CSV identities")
    return plan
def admit_binding(raw,plan_raw):
    plan=validate_plan(plan_raw);binding=parse(raw)
    if (binding.get("schema")!="natural400.original-private-annotations-authorization.v1"
        or binding.get("private_original_CSV_GET_authorized") is not True
        or binding.get("plan_sha256")!=sha256(plan_raw).hexdigest()
        or binding.get("official_commit")!=REVISION
        or binding.get("media_GET_authorized") is not False
        or binding.get("CSV_parse_or_encoder_access_authorized") is not False):
        raise ValueError("Explicit private-original recovery role; no media or annotation parsing")
    return plan
def fetch_one(split,item,output,opener,counters):
    output.check()
    url=item["url"];partial=relative(output.root,"private/"+item["filename"]+".partial")
    target=relative(output.root,"private/"+item["filename"]);partial.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if partial.exists() or target.exists():raise ValueError("Create-only original annotation")
    output.record("csv_get_intent",{"split":split,"url":url,"expected":item,"method":"GET",
                  "socket_timeout_seconds":20,"retry":False})
    counters["GETs_attempted"]+=1
    response=None;fd=None;failure=None;observed=0;written=0;answer=None;complete=False
    h=sha256();g=sha1(b"blob "+str(item["bytes"]).encode()+b"\0");chunk_records=[]
    def persist(raw):
        nonlocal observed,written
        if type(raw) is not bytes:raise TypeError("Actual returned network bytes")
        if not raw:return
        observed+=len(raw)
        view=memoryview(raw);begin=written
        while view:
            n=os.write(fd,view)
            if type(n) is not int or not 0<n<=len(view):raise OSError("Nonprogressing private original write")
            h.update(view[:n]);g.update(view[:n]);written+=n;view=view[n:]
        os.fsync(fd)
        # The actual bytes are durable before descriptor admission or the next deadline gate.
        record={"offset":begin,"bytes":len(raw),"sha256":sha256(raw).hexdigest()}
        chunk_records.append(record)
        output.record("csv_body_chunk_retained",{"split":split,**record})
        if written>item["bytes"]:raise ValueError("Original annotation body exceeded fixed byte length")
    try:
        try:
            response=opener.open(Request(url,method="GET",headers={
                "Accept-Encoding":"identity","User-Agent":"hepta-frozen-private-annotation-recovery/1"}),timeout=20)
        except HTTPError as exc:
            response=exc
            answer=response_value(exc)
            output.record("csv_http_error_return",{"split":split,"actual":answer,"error":err(exc)})
            raise
        answer=response_value(response);counters["header_returns"]+=1
        output.record("csv_headers_return",{"split":split,"actual":answer})
        headers=answer["headers"]
        if (answer["status"]!=200 or answer["final_url"]!=url
            or headers["Content-Encoding"] not in ([],["identity"])
            or headers["Content-Range"] or headers["Location"]
            or headers["Transfer-Encoding"] not in ([],["chunked"])
            or headers["Content-Length"] not in ([],[str(item["bytes"])])
            or (headers["Transfer-Encoding"] and headers["Content-Length"])):
            raise ValueError("Complete untransformed original CSV response")
        fd=os.open(partial,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        while True:
            output.check()
            try:chunk=response.read(min(65536,item["bytes"]+1-written))
            except IncompleteRead as exc:
                if type(exc.partial) is bytes:persist(exc.partial)
                raise
            counters["body_read_returns"]+=1
            if not chunk:
                output.record("csv_body_eof_return",{"split":split,"written_bytes":written})
                complete=True;break
            persist(chunk)
        if written!=item["bytes"]:raise ValueError("Fixed original CSV was short at EOF")
        if h.hexdigest()!=item["sha256"] or g.hexdigest()!=item["git_blob"]:
            raise ValueError("Complete original SHA256/Git blob mismatch")
    except BaseException as exc:failure=exc
    finally:
        if fd is not None:
            for operation in (lambda:os.fsync(fd),lambda:os.close(fd)):
                try:operation()
                except BaseException as exc:
                    if failure is None:failure=exc
                    else:failure.add_note("Additional private file close: "+repr(exc))
        if response is not None:
            try:response.close()
            except BaseException as exc:
                if failure is None:failure=exc
                else:failure.add_note("Additional response close: "+repr(exc))
        terminal={"split":split,"url":url,"headers_returned":answer,"observed_body_bytes":observed,
                  "written_body_bytes":written,"sha256":h.hexdigest(),"git_blob_using_expected_length":g.hexdigest(),
                  "eof_observed":complete,"chunks":chunk_records,"error":None if failure is None else err(failure)}
        try:output.record("csv_get_terminal",terminal)
        except BaseException as exc:
            if failure is None:failure=exc
            else:failure.add_note("Additional terminal retention: "+repr(exc))
    if failure is not None:raise failure
    actual=stable(partial,item["bytes"]);actual_desc={"bytes":len(actual),"sha256":sha256(actual).hexdigest(),
        "git_blob":sha1(b"blob "+str(len(actual)).encode()+b"\0"+actual).hexdigest()}
    output.record("csv_complete_readback",{"split":split,"actual":actual_desc})
    if actual_desc!={key:item[key] for key in ("bytes","sha256","git_blob")}:
        raise ValueError("Original private body readback differed")
    if target.exists():raise ValueError("No replacement of private original")
    os.rename(partial,target)
    dfd=os.open(target.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(dfd)
    finally:os.close(dfd)
    record={"name":"private/"+item["filename"],"bytes":len(actual),"sha256":sha256(actual).hexdigest()}
    output.files.append(record);output.bytes+=len(actual)
    counters["complete_originals"]+=1
    return {"split":split,"file":record,"git_blob":actual_desc["git_blob"],"url":url,"complete_original":True}
def recover(plan_raw,binding_raw,output):
    plan=admit_binding(binding_raw,plan_raw)
    output.put("PLAN.original.json",plan_raw);output.put("AUTHORIZATION.original.json",binding_raw)
    counters={"GETs_attempted":0,"header_returns":0,"body_read_returns":0,"complete_originals":0}
    completed=[];failure=None
    opener=build_opener(ProxyHandler({}),HTTPSHandler(),NoRedirect())
    try:
        for split in ("train","validation"):
            value=fetch_one(split,plan["sources"][split],output,opener,counters)
            output.record("complete_csv_return",value)
            completed.append(value)
        result={"schema":"natural400.original-private-annotations-result.v1","complete":True,
                "official_commit":REVISION,"originals":completed,"actual_counts":dict(counters),
                "new_media_GETs":0,"annotation_parse_calls":0,"encoder_model_training_calls":0,"retries":0,
                "private_CSV_bytes_were_read_and_retained":True,"scope":"Private preparation originals only"}
        output.json("RESULT.json",result);return result
    except BaseException as exc:failure=exc;raise
    finally:
        value={"actual_counts":dict(counters),"completed":completed,
               "error":None if failure is None else err(failure)}
        try:output.json("ACTUAL_PREFIX.json",value)
        except BaseException as exc:
            if failure is None:raise
            failure.add_note("Additional CSV prefix retention: "+repr(exc))
