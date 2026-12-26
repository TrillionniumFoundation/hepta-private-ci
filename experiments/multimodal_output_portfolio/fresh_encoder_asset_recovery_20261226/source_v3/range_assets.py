"""Bounded two-MiB windows with finite, explicitly classified network recovery."""
import hashlib
import os
import re
from http.client import IncompleteRead
from pathlib import Path
from recovery_common import public_location,full_identity,canonical,error_record
from range_transport import (NetworkFault,original_error,endpoint_identity,open_response,
                             read_response,permit_retry)

KEYS=("Content-Length","Content-Encoding","Content-Range","ETag","Last-Modified","Accept-Ranges")
def returned_headers(g,response,tag):
    g.range_header_sequence=getattr(g,"range_header_sequence",0)+1
    obj={"status":response.status if hasattr(response,"status") else response.code,
        "location":public_location(response.geturl()),
        "headers":{k:response.headers.get_all(k,[]) for k in KEYS}}
    rec=g.put("range_headers/%06d.json"%g.range_header_sequence,obj)
    g.event("range_headers_retained",{"tag":tag,"record":rec})
    return obj


def strong_etag(h):
    values=h["ETag"]
    if (len(values)!=1 or len(values[0])>256 or not re.fullmatch(r'"[\x21\x23-\x7e]*"',values[0])):
        raise ValueError("one strong bounded ETag")
    return values[0]

def validate_head(obj,total):
    h=obj["headers"]
    if (obj["status"]!=200 or h["Content-Length"]!=[str(total)]
        or h["Content-Encoding"] not in ([],["identity"]) or h["Content-Range"]):
        raise ValueError("fixed total identity HEAD")
    return strong_etag(h)

def validate_range(obj,start,end,total,etag):
    h=obj["headers"]
    if (obj["status"]!=206 or h["Content-Length"]!=[str(end-start+1)]
        or h["Content-Encoding"] not in ([],["identity"])
        or h["Content-Range"]!=["bytes %d-%d/%d"%(start,end,total)]
        or strong_etag(h)!=etag):
        raise ValueError("exact bound Content-Range and ETag")

def copy_prefix(g,fd,prefix,h,gh):
    expected={"bytes":prefix["bytes"],"sha256":prefix["sha256"]}
    if full_identity(prefix["path"],prefix["bytes"])!=expected:
        raise ValueError("original partial identity changed")
    count=0
    with Path(prefix["path"]).open("rb") as src:
        while True:
            g.gate();chunk=src.read(1048576)
            if not chunk:break
            view=memoryview(chunk)
            while view:
                n=os.write(fd,view)
                if not 0<n<=len(view):raise OSError("prefix write made no progress")
                h.update(view[:n]);gh.update(view[:n]);count+=n;view=view[n:]
    os.fsync(fd)
    if count!=prefix["bytes"] or h.hexdigest()!=prefix["sha256"]:
        raise ValueError("copied prefix exact identity")
    g.event("original_partial_copied",{"source":prefix["path"],"bytes":count,
        "sha256":h.hexdigest(),"original_unchanged":True,
        "prefix_content_validity_deferred_to_final_fixed_hash":True})
    return count


def admitted_endpoint(g,url,total,prefix):
    for attempt in range(1,g.plan["range"]["max_attempts_per_head"]+1):
        g.gate()
        g.event("range_head_intent",{"origin":public_location(url),"total":total,"attempt":attempt})
        response=None;error=None;cleanup_failed=False;endpoint=None;etag=None
        try:
            response=open_response(g,url,"HEAD",{},"HEAD",returned_headers,canonical_origin=True)
            header=returned_headers(g,response,"HEAD")
            etag=validate_head(header,total)
            endpoint=response.geturl()
            endpoint_identity(endpoint,g)
            if prefix is not None and prefix.get("expected_etag") is not None and prefix["expected_etag"]!=etag:
                raise ValueError("retained prefix strong ETag changed")
        except BaseException as exc:error=exc
        finally:
            if response is not None:
                try:response.close()
                except BaseException as exc:
                    cleanup_failed=True
                    if error is None:error=exc
                    else:g.errors.append({"phase":"HEAD_close","error":error_record(exc)})
        # Headers and the final classified result are retained before any retry gate.
        g.event("range_head_attempt_finished",{"attempt":attempt,"complete":error is None,
            "endpoint":None if endpoint is None else public_location(endpoint),"etag":etag,
            "error":None if error is None else error_record(original_error(error))})
        if error is None:return endpoint,etag
        if not cleanup_failed and permit_retry(g,error,attempt,"head"):continue
        raise original_error(error)
    raise RuntimeError("bounded HEAD attempts exhausted")

def download(g,url,path,total,expected_sha256=None,expected_git=None,prefix=None):
    path=Path(path);part=Path(str(path)+".partial");canonical(part);part.parent.mkdir(parents=True,exist_ok=True)
    if path.exists() or part.exists():raise ValueError("one fresh range target")
    if type(total) is not int or total<=0:raise ValueError("positive fixed full extent")
    endpoint_identity(url,g,True)
    g.gate();fd=os.open(part,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    h=hashlib.sha256();gh=hashlib.sha1(b"blob "+str(total).encode()+b"\0")
    count=0;complete=False;failure=None;etag=None;window=0
    try:
        if prefix is not None:
            if not 0<prefix["bytes"]<total:raise ValueError("strict original prefix extent")
            count=copy_prefix(g,fd,prefix,h,gh)
        endpoint,etag=admitted_endpoint(g,url,total,prefix)
        # Only this normal HEAD's actual endpoint is reused. Its signed query is
        # kept in memory, never in control files. No refresh follows an HTTP error.
        g.event("range_endpoint_admitted",{"origin":public_location(url),
            "endpoint":public_location(endpoint),"etag":etag,"same_role_only":True})
        while count<total:
            window+=1;window_start=count
            end=min(total-1,window_start+g.plan["range"]["span_bytes"]-1)
            for attempt in range(1,g.plan["range"]["max_attempts_per_window"]+1):
                start=count;response=None;returned=0;written=0;error=None;cleanup_failed=False
                g.gate()
                g.event("range_request_intent",{"origin":public_location(url),
                    "endpoint":public_location(endpoint),"window":window,"window_start":window_start,
                    "attempt":attempt,"start":start,"end":end,"total":total,"etag":etag,"destination":str(part)})
                try:
                    response=open_response(g,endpoint,"GET",{"Range":"bytes=%d-%d"%(start,end),
                        "If-Range":etag},"RANGE",returned_headers)
                    header=returned_headers(g,response,"RANGE")
                    validate_range(header,start,end,total,etag)
                    while count<=end:
                        g.gate()
                        chunk,fault=read_response(response,min(65536,end+2-count))
                        if type(chunk) is not bytes:raise TypeError("actual network bytes only")
                        if chunk:
                            returned+=len(chunk);view=memoryview(chunk)
                            while view:
                                n=os.write(fd,view)
                                if not 0<n<=len(view):raise OSError("range write made no progress")
                                h.update(view[:n]);gh.update(view[:n]);count+=n;written+=n;view=view[n:]
                            if count>end+1:raise ValueError("range returned extent overflow")
                        if fault is not None:raise fault
                        if not chunk:
                            raise NetworkFault(IncompleteRead(b"",end+1-count),"read_eof")
                    os.fsync(fd)
                except BaseException as exc:error=exc
                finally:
                    if response is not None:
                        try:response.close()
                        except BaseException as exc:
                            cleanup_failed=True
                            if error is None:error=exc
                            else:g.errors.append({"phase":"range_response_close","error":error_record(exc)})
                    try:os.fsync(fd)
                    except BaseException as exc:
                        cleanup_failed=True
                        if error is None:error=exc
                        else:g.errors.append({"phase":"range_fsync","error":error_record(exc)})
                    try:
                        g.event("range_return_prefix_retained",{"window":window,"window_start":window_start,
                            "attempt":attempt,"start":start,"requested_end":end,
                            "last_written_offset":count-1,"returned_bytes":returned,"written_bytes":written,
                            "file_prefix_sha256":h.hexdigest(),"requested_span_complete":count==end+1 and error is None,
                            "network_phase":error.phase if type(error) is NetworkFault else None,
                            "error":None if error is None else error_record(original_error(error))})
                    except BaseException as exc:
                        cleanup_failed=True
                        if error is None:error=exc
                        else:g.errors.append({"phase":"range_return_record","error":error_record(exc)})
                if error is None:
                    if count!=end+1:raise ValueError("complete admitted window extent")
                    break
                if count<end+1 and not cleanup_failed and permit_retry(g,error,attempt,"range"):continue
                raise original_error(error)
            if count!=end+1:raise RuntimeError("bounded window attempts exhausted")
        os.fsync(fd)
        if count!=total or (expected_sha256 is not None and h.hexdigest()!=expected_sha256) or (expected_git is not None and gh.hexdigest()!=expected_git):
            raise ValueError("complete fixed ranged asset identity")
        os.close(fd);fd=None
        if full_identity(part,total)!={"bytes":count,"sha256":h.hexdigest()}:
            raise ValueError("ranged asset complete readback")
        os.rename(part,path)
        directory=os.open(path.parent,os.O_RDONLY)
        try:os.fsync(directory)
        finally:os.close(directory)
        complete=True
        g.event("ranged_asset_return_retained",{"path":str(path),"bytes":count,
            "sha256":h.hexdigest(),"git_blob_sha1":gh.hexdigest(),"etag":etag,
            "logical_windows":window})
        return {"path":str(path),"bytes":count,"sha256":h.hexdigest(),
            "git_blob_sha1":gh.hexdigest(),"etag":etag,"logical_windows":window}
    except BaseException as exc:
        failure=exc;raise
    finally:
        if fd is not None:
            try:os.fsync(fd)
            except BaseException as exc:g.errors.append({"phase":"asset_final_fsync","error":error_record(exc)})
            try:os.close(fd)
            except BaseException as exc:g.errors.append({"phase":"asset_final_close","error":error_record(exc)})
        if not complete:
            try:
                actual=full_identity(part,total+65536)
                g.event("ranged_asset_failure_prefix",{"path":str(part),"actual":actual,
                    "counted_written_bytes":count,"complete":False,
                    "error":None if failure is None else error_record(original_error(failure))})
            except BaseException as exc:g.errors.append({"phase":"ranged_failure_prefix","error":error_record(exc)})
