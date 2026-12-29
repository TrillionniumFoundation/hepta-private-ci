"""Bounded contiguous HTTP ranges; saved v1 bytes are never modified."""
import hashlib
import os
import re
import time
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request,ProxyHandler,build_opener
from recovery_common import Redirects,public_location,full_identity,canonical,error_record

KEYS=("Content-Length","Content-Encoding","Content-Range","ETag","Last-Modified","Accept-Ranges")
def returned_headers(g,response,tag):
    g.range_header_sequence=getattr(g,"range_header_sequence",0)+1
    obj={"status":response.status if hasattr(response,"status") else response.code,
        "location":public_location(response.geturl()),
        "headers":{k:response.headers.get_all(k,[]) for k in KEYS}}
    rec=g.put("range_headers/%06d.json"%g.range_header_sequence,obj)
    g.event("range_headers_retained",{"tag":tag,"record":rec})
    return obj

def open_response(g,url,method,headers,tag):
    u=urlsplit(url)
    if (u.scheme!="https" or u.hostname!="huggingface.co" or u.port not in (None,443)
        or u.query or u.fragment or u.username or u.password):
        raise ValueError("fixed public range origin")
    g.gate()
    client=build_opener(ProxyHandler({}),Redirects(g))
    request=Request(url,method=method,headers={"Accept-Encoding":"identity",
        "User-Agent":"hepta-fixed-assets-range/2",**headers})
    g.gate()
    try:
        return client.open(request,timeout=max(.001,min(g.plan["range"]["socket_seconds"],
            g.deadline-time.monotonic())))
    except HTTPError as exc:
        try:returned_headers(g,exc,tag+"_HTTP_ERROR")
        finally:exc.close()
        raise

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

def download(g,url,path,total,expected_sha256=None,expected_git=None,prefix=None):
    part=Path(str(path)+".partial");canonical(part);part.parent.mkdir(parents=True,exist_ok=True)
    if path.exists() or part.exists():raise ValueError("one fresh range target")
    g.gate()
    fd=os.open(part,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    h=hashlib.sha256();gh=hashlib.sha1(b"blob "+str(total).encode()+b"\0")
    count=0;complete=False;failure=None;etag=None
    try:
        if prefix is not None:
            if not 0<prefix["bytes"]<total:raise ValueError("strict original prefix extent")
            count=copy_prefix(g,fd,prefix,h,gh)
        heads=getattr(g,"range_head_requests",0)
        if heads>=g.plan["range"]["max_head_requests"]:raise ValueError("fixed HEAD attempt cap")
        g.event("range_head_intent",{"origin":public_location(url),"total":total})
        g.gate();g.range_head_requests=heads+1
        with open_response(g,url,"HEAD",{},"HEAD") as response:
            head=returned_headers(g,response,"HEAD")
        etag=validate_head(head,total)
        while count<total:
            calls=getattr(g,"range_get_requests",0)
            if calls>=g.plan["range"]["max_get_requests"]:raise ValueError("fixed range attempt cap")
            start=count;end=min(total-1,start+g.plan["range"]["span_bytes"]-1)
            g.gate();g.event("range_request_intent",{"origin":public_location(url),
                "start":start,"end":end,"total":total,"etag":etag,"destination":str(part)})
            response=None;returned=0;written=0;range_error=None;reached_eof=False
            try:
                g.gate();g.range_get_requests=calls+1
                response=open_response(g,url,"GET",{"Range":"bytes=%d-%d"%(start,end),"If-Range":etag},"RANGE")
                header=returned_headers(g,response,"RANGE")
                validate_range(header,start,end,total,etag)
                while count<=end:
                    g.gate()
                    partial_error=None
                    try:chunk=response.read(min(65536,end+2-count))
                    except IncompleteRead as exc:
                        chunk=exc.partial;partial_error=exc
                        if type(chunk) is not bytes:raise
                    if not chunk:
                        if partial_error is not None:raise partial_error
                        reached_eof=True;break
                    returned+=len(chunk);view=memoryview(chunk)
                    while view:
                        n=os.write(fd,view)
                        if not 0<n<=len(view):raise OSError("range write made no progress")
                        h.update(view[:n]);gh.update(view[:n]);count+=n;written+=n;view=view[n:]
                    if count>end+1:raise ValueError("range returned extent overflow")
                    if partial_error is not None:raise partial_error
                # All requested bytes are enough; no extra bytes are silently consumed.
                os.fsync(fd)
            except BaseException as exc:range_error=exc
            finally:
                if response is not None:
                    try:response.close()
                    except BaseException as exc:
                        if range_error is None:range_error=exc
                        else:g.errors.append({"phase":"range_response_close","error":error_record(exc)})
                try:os.fsync(fd)
                except BaseException as exc:
                    if range_error is None:range_error=exc
                    else:g.errors.append({"phase":"range_fsync","error":error_record(exc)})
                try:
                    g.event("range_return_prefix_retained",{"start":start,"requested_end":end,
                        "last_written_offset":count-1,"returned_bytes":returned,
                        "written_bytes":written,"file_prefix_sha256":h.hexdigest(),
                        "requested_span_complete":count==end+1 and range_error is None,
                        "short_positive_eof":reached_eof and 0<written<end-start+1,
                        "error":None if range_error is None else error_record(range_error)})
                except BaseException as exc:
                    if range_error is None:range_error=exc
                    else:g.errors.append({"phase":"range_return_record","error":error_record(exc)})
            if range_error is not None:raise range_error
            if written<=0:raise ValueError("range made no progress")
            # Only a positive EOF-short prefix advances to a NEW offset. No same-offset retry.
            if count<end+1 and not reached_eof:raise ValueError("incomplete range without EOF")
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
            "sha256":h.hexdigest(),"git_blob_sha1":gh.hexdigest(),"etag":etag})
        return {"path":str(path),"bytes":count,"sha256":h.hexdigest(),
            "git_blob_sha1":gh.hexdigest(),"etag":etag}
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
                    "error":None if failure is None else error_record(failure)})
            except BaseException as exc:g.errors.append({"phase":"ranged_failure_prefix","error":error_record(exc)})
