"""Observe exactly sixteen frozen public video URLs with anonymous HEAD only."""
import concurrent.futures as cf
import hashlib
import json
from pathlib import Path
import platform
import resource
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
BASE="/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python"
MANIFEST_BYTES=37741
MANIFEST_SHA="0314e1f1ddef85a20be36131f64d56b3260a69198ade64211c5bbb7a0161f4ed"
START=time.monotonic()
REQUEST_HEADERS={"User-Agent":"hepta-epic16-metadata/1","Accept-Encoding":"identity"}
R={"schema":"hepta.epic16.original-video-head-metadata.v1","responses":[],
   "media_downloaded":False,"media_admitted":False,"science_executed":False,
   "http_body_read_calls":0,"automatic_retries":0,"worker_threads":2,
   "socket_timeout_seconds":8,"checkpoint_seconds":95,"outer_seconds_requested":120}
def need(ok,why):
    if not ok:raise RuntimeError(why)
def check():need(time.monotonic()-START<95,"CHECKPOINT_DEADLINE")
def url(value):
    need(type(value) is str and 0<len(value)<=1024 and not any(ord(c)<33 or ord(c)==127 for c in value),"URL_TEXT")
    p=urlsplit(value)
    need(p.scheme=="https" and p.hostname=="data.bris.ac.uk" and p.port in (None,443)
         and p.username is None and p.password is None and not p.query and not p.fragment,
         "ONLY_ANONYMOUS_SAME_HOST_HTTPS")
    return value
def headers(row,source):
    data={k:source.get_all(k,[]) for k in
          ("Content-Length","ETag","Last-Modified","Content-Type","Content-Encoding","Accept-Ranges","Date")}
    row["captured_header_bytes"]+=len(json.dumps(data,ensure_ascii=False).encode())
    need(row["captured_header_bytes"]<=4096,"SELECTED_HEADERS_BOUND")
    return data
class HeadRedirect(HTTPRedirectHandler):
    def __init__(self,row):
        super().__init__();self.row=row;self.seen={row["original_url"]}
    def http_error_302(self,req,fp,code,msg,response_headers):
        try:
            self.row.update(response_observed=True,status=code,final_url=req.full_url,
                            headers=headers(self.row,response_headers))
            check()
            need(req.get_method()=="HEAD" and code in (301,302,303,307,308),"HEAD_REDIRECT_REQUIRED")
            locations=response_headers.get_all("Location",[])
            need(len(locations)==1,"ONE_REDIRECT_LOCATION")
            target=url(urljoin(req.full_url,locations[0]))
            need(target not in self.seen and len(self.row["redirects"])<3,"NO_REDIRECT_REPLAY")
            self.seen.add(target)
            self.row["redirects"].append({"status":code,"from_url":req.full_url,
                "to_url":target,"headers":self.row["headers"]})
        finally:
            fp.close()
        check();self.row["wire_request_open_calls"]+=1
        return self.parent.open(Request(target,method="HEAD",headers=REQUEST_HEADERS),
                                timeout=8)
    http_error_301=http_error_303=http_error_307=http_error_308=http_error_302
def observe(candidate):
    begin=time.monotonic()
    row={"candidate_index":candidate["candidate_index"],"id":candidate["id"],
         "original_url":candidate["original_url"],"request_method":"HEAD","attempted":False,
         "response_observed":False,"redirects":[],"status":None,"final_url":None,"headers":None,
         "content_length_bytes":None,"size_known":False,"captured_header_bytes":0,
         "response_body_read":False,"wire_request_open_calls":0}
    try:
        check();target=url(row["original_url"]);opener=build_opener(HeadRedirect(row))
        row.update(attempted=True,started_unix_ms=time.time_ns()//1000000,wire_request_open_calls=1)
        try:
            with opener.open(Request(target,method="HEAD",headers=REQUEST_HEADERS),timeout=8) as response:
                row.update(response_observed=True,status=response.status,final_url=url(response.geturl()),
                           headers=headers(row,response.headers))
        except HTTPError as exc:
            try:
                row.update(response_observed=True,status=exc.code,final_url=url(exc.geturl()),
                           headers=headers(row,exc.headers))
            finally:
                exc.close()
        check()
        values=row["headers"].get("Content-Length",[]) if row["headers"] else []
        encoding=row["headers"].get("Content-Encoding",[]) if row["headers"] else []
        if (row["status"]==200 and values and len(set(values))==1
                and values[0].isascii() and values[0].isdigit()
                and (not encoding or [x.lower().strip() for x in encoding]==["identity"])):
            count=int(values[0]);need(0<=count<2**63,"CONTENT_LENGTH_RANGE")
            row.update(content_length_bytes=count,size_known=True)
        else:
            row["size_unknown_reason"]="HTTP200_UNAMBIGUOUS_IDENTITY_CONTENT_LENGTH_NOT_OBSERVED"
    except BaseException as exc:
        row["error"]=repr(exc)
        row["size_known"]=False;row["content_length_bytes"]=None
    finally:
        row["elapsed_seconds"]=time.monotonic()-begin
    return row
def main():
    code=1
    try:
        need(sys.executable==BASE and platform.python_version()=="3.12.3"
             and platform.system()=="Linux" and len(sys.argv)==2,"FIXED_CONTEXT")
        own=Path(__file__)
        need(not own.is_symlink() and own.stat().st_size<=16384,"SOURCE_PATH_BOUND")
        raw=own.read_bytes()
        need(len(raw)<=16384 and hashlib.sha256(raw).hexdigest()==sys.argv[1],"SOURCE_SHA256")
        R["source"]={"bytes":len(raw),"sha256":sys.argv[1],"python":sys.executable,
                     "python_version":platform.python_version()}
        raw=sys.stdin.buffer.read(MANIFEST_BYTES+1)
        need(len(raw)==MANIFEST_BYTES and hashlib.sha256(raw).hexdigest()==MANIFEST_SHA,"FIXED_MANIFEST")
        manifest=json.loads(raw)
        need(manifest["schema"]=="epic-kitchens-natural-candidate16-metadata-v1","MANIFEST_SCHEMA")
        rows=manifest["selected"]
        need(type(rows) is list and len(rows)==16
             and [x["candidate_index"] for x in rows]==list(range(16)),"SIXTEEN_FIXED_CANDIDATES")
        need(len({url(x["original_url"]) for x in rows})==16,"UNIQUE_ORIGINAL_URLS")
        R["manifest"]={"git":"da04c042773e088f0e6a4d17b158d497e5c135c6",
                       "bytes":len(raw),"sha256":MANIFEST_SHA}
        with cf.ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(observe,row) for row in rows]
            for done in cf.as_completed(futures):
                R["responses"].append(done.result())
        R["responses"].sort(key=lambda x:x["candidate_index"])
        need(len(R["responses"])==16,"COMPLETE_RESPONSE_ACCOUNTING")
        R["all_metadata_observed"]=all(x["response_observed"] and "error" not in x for x in R["responses"])
        R["all_origin_200"]=all(x["status"]==200 for x in R["responses"])
        R["all_sizes_known"]=all(x["size_known"] for x in R["responses"])
        R["total_advertised_bytes"]=(sum(x["content_length_bytes"] for x in R["responses"])
                                     if R["all_sizes_known"] else None)
        check()
        R["metadata_gate_passed"]=R["all_metadata_observed"] and R["all_origin_200"] and R["all_sizes_known"]
        code=0 if R["metadata_gate_passed"] else 2
    except BaseException as exc:
        R.update(metadata_gate_passed=False,error=repr(exc))
    finally:
        usage=resource.getrusage(resource.RUSAGE_SELF)
        R.update(exit_code=code,elapsed_seconds=time.monotonic()-START,
                 cpu_seconds=usage.ru_utime+usage.ru_stime,linux_maxrss_bytes=usage.ru_maxrss*1024)
        data=(json.dumps(R,sort_keys=True,ensure_ascii=False,allow_nan=False)+"\n").encode()
        need(len(data)<=262144,"RECEIPT_OUTPUT_BOUND")
        sys.stdout.buffer.write(data);sys.stdout.buffer.flush()
    return code
if __name__=="__main__":
    raise SystemExit(main())
