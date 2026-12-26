"""Bounded official-source HEAD/full GET; no retry, Range, redirect or fallback."""
from hashlib import sha256,md5
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler,HTTPSHandler,Request,build_opener
from fresh_io import parse,canonical,write,relative,file_hash

FILE_CAP=512*1024**2
TOTAL_CAP=16*FILE_CAP
HEADER_KEYS=("Content-Length","Content-Type","Content-Encoding","Transfer-Encoding","ETag","Last-Modified","Location","Content-Range")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def rows(raw,pin):
    if type(raw) is not bytes or sha256(raw).hexdigest()!=pin:raise ValueError("Actual frozen selection")
    value=parse(raw)
    if value.get("schema")!="natural400.fresh-selected-metadata.v2" or len(value["selected"])!=16:raise ValueError("Fixed sixteen metadata rows")
    for row in value["selected"]:
        u=urlsplit(row["source_url"])
        if u.scheme!="https" or u.netloc!="data.bris.ac.uk" or u.query or u.fragment or u.username:
            raise ValueError("Exact official HTTPS origin only")
    return value["selected"]
def headers(response):
    return {k:response.headers.get_all(k,[]) for k in HEADER_KEYS}
def head(selected_raw,selected_sha,*,output):
    selected=rows(selected_raw,selected_sha);opener=build_opener(HTTPSHandler(),NoRedirect());answers=[]
    for index,row in enumerate(selected):
        output.check();url=row["source_url"]
        output.record("head_intent",{"index":index,"url":url})
        try:
            response=opener.open(Request(url,method="HEAD",headers={"Accept-Encoding":"identity",
                "User-Agent":"hepta-frozen-fresh-metadata/2"}),timeout=15)
        except HTTPError as e:
            output.record("head_http_error",{"index":index,"url":url,"status":e.code,"headers":headers(e)})
            raise
        with response:
            answer={"index":index,"episode_id":row["episode_id"],"url":url,
                    "final_url":response.geturl(),"status":response.status,"headers":headers(response)}
            output.record("head_return",answer)
        h=answer["headers"];length=h["Content-Length"]
        if (answer["status"]!=200 or answer["final_url"]!=url or len(length)!=1
            or not length[0].isdigit() or not 0<int(length[0])<=FILE_CAP
            or h["Content-Encoding"] not in ([],["identity"]) or h["Content-Range"] or h["Location"]):
            raise ValueError("Complete identity HEAD with bounded explicit source length")
        answer["expected_bytes"]=int(length[0]);answer["publisher_md5"]=row["publisher_md5"]
        answers.append(answer)
    if sum(r["expected_bytes"] for r in answers)>TOTAL_CAP:raise ValueError("Fixed aggregate download bound")
    return {"schema":"natural400.fresh-head-plan.v2","selected_sha256":selected_sha,
            "rows":answers,"range_requests":0,"retries":0,"redirects":0,
            "new_source_body_or_annotation_reads":0}

def get(selected_raw,selected_sha,head_raw,head_sha,*,output):
    selected=rows(selected_raw,selected_sha)
    if type(head_raw) is not bytes or sha256(head_raw).hexdigest()!=head_sha:raise ValueError("Root-frozen complete HEAD plan")
    plan=parse(head_raw)
    if plan.get("schema")!="natural400.fresh-head-plan.v2" or plan.get("selected_sha256")!=selected_sha or len(plan["rows"])!=16:
        raise ValueError("Same frozen sixteen sources")
    opener=build_opener(HTTPSHandler(),NoRedirect());done=[]
    for index,(row,item) in enumerate(zip(selected,plan["rows"])):
        if (item["index"]!=index or item["episode_id"]!=row["episode_id"] or item["url"]!=row["source_url"]
            or item["publisher_md5"]!=row["publisher_md5"] or type(item["expected_bytes"]) is not int
            or not 0<item["expected_bytes"]<=FILE_CAP):
            raise ValueError("HEAD/source binding")
        output.check();name="media/%02d.MP4"%index;partial=relative(output.root,name+".partial")
        partial.parent.mkdir(parents=True,exist_ok=True)
        h=sha256();m=md5(usedforsecurity=False);n=0
        output.record("get_intent",{"index":index,"source":item})
        response=None;fd=None;failure=None
        try:
            response=opener.open(Request(item["url"],method="GET",headers={"Accept-Encoding":"identity",
                "User-Agent":"hepta-frozen-fresh-full-get/2"}),timeout=15)
            record={"index":index,"status":response.status,"final_url":response.geturl(),"headers":headers(response)}
            output.record("get_headers_return",record)
            rh=record["headers"]
            if (record["status"]!=200 or record["final_url"]!=item["url"]
                or rh["Content-Length"]!=[str(item["expected_bytes"])]
                or rh["Content-Encoding"] not in ([],["identity"]) or rh["Content-Range"] or rh["Location"]):
                raise ValueError("Same complete identity response; no partial range accepted")
            fd=os.open(partial,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            while True:
                output.check()
                chunk=response.read(min(1048576,FILE_CAP+1-n))
                if not chunk:break
                view=memoryview(chunk)
                while view:
                    k=os.write(fd,view)
                    if type(k) is not int or not 0<k<=len(view):raise OSError("Nonprogressing source write")
                    h.update(view[:k]);m.update(view[:k]);n+=k;view=view[k:]
                # Returned network bytes are saved before this subsequent bound check.
                if n>item["expected_bytes"] or n>FILE_CAP:raise ValueError("Source length grew")
            os.fsync(fd)
        except BaseException as exc:failure=exc
        finally:
            if fd is not None:
                try:os.fsync(fd)
                except BaseException as exc:
                    if failure is None:failure=exc
                try:os.close(fd)
                except BaseException as exc:
                    if failure is None:failure=exc
            if response is not None:
                try:response.close()
                except BaseException as exc:
                    if failure is None:failure=exc
            # This original prefix is retained even on timeout or stream failure.
            try:
                output.record("get_terminal",{"index":index,"written_bytes":n,"sha256":h.hexdigest(),
                    "md5":m.hexdigest(),"complete_response_returned":failure is None,
                    "error":None if failure is None else {"type":type(failure).__name__,"message":str(failure)}})
            except BaseException as exc:
                if failure is None:failure=exc
                else:failure.add_note("Additional get-terminal retention failure: "+repr(exc))
        if failure is not None:raise failure
        actual=file_hash(partial,FILE_CAP,output.check)
        output.record("get_readback",{"index":index,"actual":actual})
        if n!=item["expected_bytes"] or actual!={"bytes":n,"sha256":h.hexdigest(),"md5":m.hexdigest()} or m.hexdigest()!=item["publisher_md5"]:
            raise ValueError("Complete source checksum/readback mismatch")
        target=relative(output.root,name)
        if target.exists():raise ValueError("Create-only media name")
        os.rename(partial,target)
        file={"name":name,"bytes":n,"sha256":h.hexdigest()}
        output.files.append(file);output.bytes+=n
        done.append({**file,"episode_id":row["episode_id"],"publisher_md5":m.hexdigest(),"source_url":item["url"]})
    return {"schema":"natural400.fresh-original-media.v2","selected_sha256":selected_sha,
            "head_plan_sha256":head_sha,"media":done,"retries":0,"substitutions":0,
            "source_sha256_was_unknown_before_download":True}
