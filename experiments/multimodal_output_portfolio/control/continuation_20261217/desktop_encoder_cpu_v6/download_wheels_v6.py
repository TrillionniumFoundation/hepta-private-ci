"""Fetch one frozen wheel set once, using at most four ordinary HTTPS streams."""
import concurrent.futures as cf
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import stat
import sys
import threading
import time
from urllib.error import HTTPError
from urllib.parse import unquote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6")
LOCK=ROOT/"evidence"/"wheel_lock.original.json"
LOCK_SHA="c772eb3e27f65dac718c10edf74c2b89447ad17f47587f6845bc30db8b015621"
START=time.monotonic()
END=START+360
ABORT=threading.Event()
PRINT_LOCK=threading.Lock()
R={"schema":"hepta.encoder.fixed-wheel-streams.v1","wheels":[],"wheel_reuse_set":[],
   "max_workers":4,"command_deadline_seconds":360,"automatic_retries":0,
   "resume":False,"mirrors":False,"complete":False,"model_imported":False}
def need(ok,reason):
    if not ok:raise RuntimeError(reason)
def check():
    need(not ABORT.is_set(),"PEER_FAILURE_ABORT")
    need(time.monotonic()<END,"SHARED_DOWNLOAD_DEADLINE")
def emit(row):
    raw=json.dumps(row,sort_keys=True,ensure_ascii=False,allow_nan=False)
    need(len(raw.encode())<=131072,"DOWNLOAD_LOG_RECORD_BOUND")
    with PRINT_LOCK:
        print(raw,flush=True)
def fixed_bytes(path,expected,maximum):
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),"rb") as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_size<=maximum,"FIXED_INPUT_FILE")
        raw=f.read(maximum+1);b=os.fstat(f.fileno())
    stamp=lambda v:(v.st_dev,v.st_ino,v.st_size,v.st_mtime_ns,v.st_ctime_ns)
    need(stamp(a)==stamp(b) and len(raw)==a.st_size<=maximum
         and hashlib.sha256(raw).hexdigest()==expected,"FIXED_INPUT_IDENTITY")
    return raw
class NoRedirect(HTTPRedirectHandler):
    def http_error_302(self,req,fp,code,msg,headers):
        fp.close()
        raise RuntimeError("FIXED_WHEEL_URL_REDIRECT_REJECTED:"+str(code))
    http_error_301=http_error_303=http_error_307=http_error_308=http_error_302
def fetch(w):
    started=time.monotonic()
    row={"name":w["name"],"filename":w["filename"],"url":w["url"],"attempted":False,
         "completed":False,"expected_bytes":w["bytes"],"expected_sha256":w["sha256"],
         "retained_partial_identity_verified":False}
    count=0;sha=hashlib.sha256()
    target=ROOT/"wheelhouse"/w["filename"]
    partial=target.with_name(target.name+".partial")
    row["partial_path"]=str(partial)
    try:
        check()
        need(not target.exists() and not target.is_symlink()
             and not partial.exists() and not partial.is_symlink(),"FRESH_WHEEL_PATH")
        opener=build_opener(NoRedirect())
        req=Request(w["url"],method="GET",headers={"User-Agent":"hepta-fixed-wheelhouse/6",
                                                   "Accept-Encoding":"identity"})
        row.update(attempted=True,started_unix_ms=time.time_ns()//1000000)
        try:
            with opener.open(req,timeout=min(20,max(.01,END-time.monotonic()))) as response:
                row.update(http_status=response.status,final_url=response.geturl())
                selected={k:response.headers.get_all(k,[]) for k in
                          ("Content-Length","Content-Encoding","Content-Range","ETag","Last-Modified")}
                need(len(json.dumps(selected).encode())<=4096,"SELECTED_HEADER_BOUND")
                row["headers"]=selected
                need(response.status==200 and response.geturl()==w["url"]
                     and not selected["Content-Range"],"FULL_FIXED_URL_RESPONSE")
                lengths=selected["Content-Length"];encoding=selected["Content-Encoding"]
                need(not encoding or [x.strip().lower() for x in encoding]==["identity"],"IDENTITY_ENCODING")
                need(not lengths or (len(set(lengths))==1 and lengths[0].isascii()
                     and lengths[0].isdigit() and int(lengths[0])==w["bytes"]),"CONTENT_LENGTH_IDENTITY")
                with partial.open("xb") as out:
                    while True:
                        check()
                        chunk=response.read(min(65536,w["bytes"]-count+1))
                        if not chunk:break
                        need(count+len(chunk)<=w["bytes"],"WHEEL_BODY_GROWTH")
                        out.write(chunk);sha.update(chunk);count+=len(chunk)
                    out.flush()
                    need(os.fstat(out.fileno()).st_size==count==w["bytes"]
                         and sha.hexdigest()==w["sha256"],"COMPLETE_STREAM_SHA256")
                check()
                os.replace(partial,target)
                row.update(completed=True,stream_bytes=count,stream_sha256=sha.hexdigest(),
                           published_path=str(target),parent_independent_verification_required=True)
        except HTTPError as exc:
            row.update(http_status=exc.code,final_url=exc.geturl())
            exc.close()
            raise
    except BaseException as exc:
        ABORT.set()
        row.update(error=repr(exc),streamed_bytes_before_exception=count,
                   streamed_sha256_before_exception=sha.hexdigest())
    finally:
        row["elapsed_seconds"]=time.monotonic()-started
        emit({"event":"wheel_result","result":row})
    return row
def main():
    code=1
    try:
        need(len(sys.argv)==2 and sys.executable==str(ROOT/"venv"/"bin"/"python")
             and platform.python_version()=="3.12.3" and platform.system()=="Linux"
             and platform.machine()=="x86_64" and Path.cwd()==ROOT,"FIXED_CHILD_CONTEXT")
        source=Path(__file__)
        need(source==ROOT/"sources"/"download_wheels_v6.py","OWNED_CHILD_SOURCE")
        raw=fixed_bytes(source,sys.argv[1],16384)
        R["source"]={"bytes":len(raw),"sha256":sys.argv[1]}
        raw=fixed_bytes(LOCK,LOCK_SHA,262144);lock=json.loads(raw)
        R["lock"]={"bytes":len(raw),"sha256":LOCK_SHA}
        wheels=lock["wheels"]
        need(lock["schema"]=="hepta.encoder.wheelhouse-lock.v1" and len(wheels)==24
             and sum(w["bytes"] for w in wheels)==55350765,"FROZEN_24_WHEELS")
        need(len({w["filename"] for w in wheels})==len({w["url"] for w in wheels})==24,"UNIQUE_WHEELS")
        for w in wheels:
            p=urlsplit(w["url"])
            need(p.scheme=="https" and p.hostname=="files.pythonhosted.org"
                 and p.port in (None,443) and p.username is None and p.password is None
                 and not p.query and not p.fragment and not any(c.isspace() for c in w["url"])
                 and unquote(p.path).rsplit("/",1)[-1]==w["filename"],"FIXED_PUBLIC_URL")
            need(Path(w["filename"]).name==w["filename"] and w["filename"].endswith(".whl")
                 and type(w["bytes"]) is int and 0<w["bytes"]<=29627860,"FIXED_WHEEL_BOUND")
        house=ROOT/"wheelhouse"
        need(house.resolve()==house and house.is_dir() and not list(house.iterdir()),"NEW_EMPTY_WHEELHOUSE")
        R["declared_body_bytes"]=55350765
        R["rlimits"]={str(k):resource.getrlimit(k) for k in (resource.RLIMIT_FSIZE,resource.RLIMIT_AS,resource.RLIMIT_CPU)}
        check()
        with cf.ThreadPoolExecutor(max_workers=4) as pool:
            futures=[pool.submit(fetch,w) for w in wheels]
            for done in cf.as_completed(futures):
                R["wheels"].append(done.result())
        R["wheels"].sort(key=lambda x:x["name"])
        need(len(R["wheels"])==24 and all(x["completed"] for x in R["wheels"]),"ALL_WHEELS_REQUIRED")
        check()
        R["complete"]=True;code=0
    except BaseException as exc:
        ABORT.set();R["error"]=repr(exc)
    finally:
        usage=resource.getrusage(resource.RUSAGE_SELF)
        R.update(exit_code=code,elapsed_seconds=time.monotonic()-START,
                 cpu_seconds=usage.ru_utime+usage.ru_stime,linux_maxrss_bytes=usage.ru_maxrss*1024)
        emit({"event":"download_receipt","receipt":R})
    return code
if __name__=="__main__":
    raise SystemExit(main())
