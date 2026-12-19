"""Fetch fifteen fixed public model assets into the owned desktop task; no model imports."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import resource
import shutil
import signal
import sys
import time
import traceback
from urllib.parse import quote, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.error import HTTPError

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6")
BASE = "/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python"
REV = "f9972ac22e696a105c482202646979e33e4b5a1e"
API_SHA = "b3b4a48986789f62fd96c7318e324c26409473c512776d7c19dc0624a2c5378b"
ENV_SOURCE = "88b338fcbbafac6da47e5dc65f03169f3998ba09c8dda8578da6631d9dea1f7e"
TOTAL, MAX_FILE = 1525810627, 1488915288
START, OUT = time.monotonic(), None
R = {"schema":"hepta.encoder.fixed-public-assets.v6","revision":REV,"assets":[],
     "assets_verified":False,"model_loaded":False,"encoder_accepted":False,"retries":0,
     "download_deadline_seconds":840,"outer_timeout_requested_seconds":900}

def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def deadline(signum, frame):
    raise TimeoutError("ASSET_STAGE_DEADLINE_OR_SIGNAL")

def identity(p):
    with Path(p).open("rb") as f:
        a=os.fstat(f.fileno())
        sha=hashlib.sha256()
        for b in iter(lambda:f.read(1048576),b""):
            sha.update(b)
        z=os.fstat(f.fileno())
    stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    need(stamp(a)==stamp(z),"FILE_CHANGED_DURING_READ")
    return {"bytes":a.st_size,"sha256":sha.hexdigest()}

def save(name, obj):
    raw=(json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False)+"\n").encode()
    need(len(raw)<=262144,"RECEIPT_SIZE")
    p=OUT/name
    with p.with_name(p.name+".preparing").open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,p)

def public_url(url):
    u=urlsplit(url)
    good=u.hostname=="huggingface.co" or (u.hostname or "").endswith((".huggingface.co",".hf.co"))
    need(u.scheme=="https" and good and u.username is None and u.password is None
         and u.port in (None,443),"PUBLIC_HF_HTTPS_URL")
    return {"scheme":u.scheme,"host":u.hostname,"path":u.path,"signed_query_present":bool(u.query)}

class PublicRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        public_url(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def resource_state():
    cgroup=Path("/proc/self/cgroup").read_text()
    entries=[x.split(":",2)[2] for x in cgroup.splitlines() if x.startswith("0::")]
    mounts=[x.split() for x in Path("/proc/self/mountinfo").read_text().splitlines() if " - cgroup2 " in x]
    need(len(entries)==1 and any(x[3:5]==["/","/sys/fs/cgroup"] for x in mounts),"KNOWN_CGROUP2_LAYOUT")
    leaf=Path("/sys/fs/cgroup")/entries[0].lstrip("/")
    need(leaf.resolve().is_relative_to(Path("/sys/fs/cgroup")),"CGROUP_PATH")
    mem=(leaf/"memory.max").read_text().strip()
    cpu=(leaf/"cpu.max").read_text().strip()
    need(mem==str(1024**3),"NEW_ASSET_MEMORY_LIMIT")
    q,p=cpu.split()
    need(q!="max" and int(q)==int(p),"NEW_ASSET_ONE_CPU")
    fsize=resource.getrlimit(resource.RLIMIT_FSIZE)
    need(fsize[0]==resource.RLIM_INFINITY or fsize[0]>=MAX_FILE,"COMPLETE_ASSET_FSIZE_ADMISSION")
    free=shutil.disk_usage(ROOT).free
    need(free>=TOTAL+8*1024**3,"ASSET_FREE_DISK")
    need(cgroup==Path("/proc/self/cgroup").read_text(),"CGROUP_CHANGED")
    return {"cgroup_membership":cgroup,"memory_max":mem,"cpu_max":cpu,"fsize":fsize,
            "all_rlimits_unchanged":{str(k):resource.getrlimit(k) for k in (resource.RLIMIT_AS,resource.RLIMIT_FSIZE,resource.RLIMIT_CPU)},
            "free_disk_before":free,"space_reserved":False}

def download(opener, model, row):
    name=row["rfilename"]
    path=model.joinpath(*PurePosixPath(name).parts)
    path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
    need(path.parent.resolve().is_relative_to(model) and not path.exists(),"OWNED_NEW_ASSET_PATH")
    part=path.with_name(path.name+".partial")
    count,sha,git=0,hashlib.sha256(),hashlib.sha1(b"blob "+str(row["size"]).encode()+b"\0")
    url="https://huggingface.co/google/embeddinggemma-2/resolve/"+REV+"/"+quote(name,safe="/")
    item={"file":name,"expected_bytes":row["size"],"origin_url":url,"complete":False}
    R["assets"].append(item)
    start=time.monotonic()
    try:
        request=Request(url,headers={"User-Agent":"hepta-fixed-public-model/1","Accept-Encoding":"identity"})
        with opener.open(request,timeout=20) as response, part.open("xb") as target:
            need(response.status==200,"HTTP_STATUS")
            item["http"]={"status":response.status,"final_public_location":public_url(response.url),
                          "content_length":response.headers.get("Content-Length"),
                          "content_encoding":response.headers.get("Content-Encoding")}
            need(response.headers.get("Content-Encoding") in (None,"identity"),"CONTENT_ENCODING")
            if response.headers.get("Content-Length") is not None:
                need(int(response.headers["Content-Length"])==row["size"],"HTTP_DECLARED_SIZE")
            while True:
                need(time.monotonic()-START<840,"DOWNLOAD_CHECKPOINT")
                b=response.read(min(1048576,row["size"]-count+1))
                if not b:
                    break
                need(count+len(b)<=row["size"],"ASSET_EXCESS_BYTES")
                target.write(b)
                sha.update(b)
                git.update(b)
                count+=len(b)
            target.flush()
            os.fsync(target.fileno())
        need(count==row["size"],"ASSET_INCOMPLETE")
        need(sha.hexdigest()==row["lfs"]["sha256"] if "lfs" in row else git.hexdigest()==row["blobId"],"ASSET_HASH")
        os.replace(part,path)
        path.chmod(0o444)
        item.update(complete=True,bytes=count,sha256=sha.hexdigest(),git=git.hexdigest(),
                    expected_identity_kind="lfs_sha256" if "lfs" in row else "git_blob")
    except BaseException as exc:
        item.update(error=repr(exc),streamed_bytes_before_exception=count,streamed_sha256_before_exception=sha.hexdigest(),
                    retained_partial_identity_verified=False,
                    retained_partial=str(part.relative_to(ROOT)) if part.exists() else None)
        if isinstance(exc,HTTPError):
            item["http_error_status"]=exc.code
        raise
    finally:
        item["elapsed_seconds"]=time.monotonic()-start
        save("asset_"+str(len(R["assets"])).zfill(2)+".json",item)

def main():
    global OUT
    parser=argparse.ArgumentParser()
    for key in ("source-sha256","environment-receipt-sha256","runtime-lock-sha256"):
        parser.add_argument("--"+key,required=True)
    a=parser.parse_args()
    need(sys.executable==BASE and platform.python_version()=="3.12.3"
         and platform.system()=="Linux","FIXED_BASE")
    need(ROOT.is_dir() and ROOT.resolve()==ROOT,"OWNED_TASK_ROOT")
    R["source"]=identity(__file__)
    need(R["source"]["sha256"]==a.source_sha256 and R["source"]["bytes"]<=32768,"SOURCE_IDENTITY")
    receipt=ROOT/"evidence"/"environment_receipt.json"
    lock=ROOT/"evidence"/"runtime_lock.json"
    need(receipt.stat().st_size<=2097152 and lock.stat().st_size<=65536,"ENVIRONMENT_INPUT_SIZE")
    R["environment_receipt"]=identity(receipt)
    R["runtime_lock"]=identity(lock)
    need(R["environment_receipt"]["sha256"]==a.environment_receipt_sha256
         and R["runtime_lock"]["sha256"]==a.runtime_lock_sha256,"BOUND_PREPARED_ENVIRONMENT")
    env=json.loads(receipt.read_bytes())
    need(env["schema"]=="hepta.encoder.desktop-environment-preparation.v6"
         and env["environment_prepared"] is True and env["unsafe_child_group"] is False
         and env["source"]["sha256"]==ENV_SOURCE and env["runtime_lock"]==R["runtime_lock"],"PREPARATION_ACCEPTANCE")
    need(len(env["commands"])==6 and all(x.get("returncode")==0 and x.get("group_absent") is True
         and not x.get("timeout") for x in env["commands"]),"ENVIRONMENT_COMMANDS")
    raw=sys.stdin.buffer.read(6685)
    need(len(raw)==6684 and hashlib.sha256(raw).hexdigest()==API_SHA,"FIXED_API_ORIGINAL")
    api=json.loads(raw)
    need(api["sha"]==REV and api["private"] is False and api["gated"] is False
         and len(api["siblings"])==15,"FIXED_PUBLIC_REVISION")
    rows=api["siblings"]
    need(len({x["rfilename"] for x in rows})==15 and sum(x["size"] for x in rows)==TOTAL
         and max(x["size"] for x in rows)==MAX_FILE,"ASSET_SET")
    for row in rows:
        p=PurePosixPath(row["rfilename"])
        need(not p.is_absolute() and ".." not in p.parts and str(p)==row["rfilename"],"ASSET_RELATIVE_PATH")
    R["resources"]=resource_state()
    out=ROOT/"asset_stage_v1"
    out.mkdir(mode=0o700)
    OUT=out
    (OUT/"model_api.original.json").write_bytes(raw)
    raw_source=Path(__file__).read_bytes()
    need(hashlib.sha256(raw_source).hexdigest()==a.source_sha256,"SOURCE_CHANGED")
    (OUT/"download_model_assets.py").write_bytes(raw_source)
    model=ROOT/"model"
    model.mkdir(mode=0o700)
    signal.setitimer(signal.ITIMER_REAL,max(.01,840-(time.monotonic()-START)))
    opener=build_opener(PublicRedirects())
    for row in rows:
        download(opener,model,row)
    need(len(R["assets"])==15 and all(x["complete"] for x in R["assets"])
         and sum(x["bytes"] for x in R["assets"])==TOTAL,"COMPLETE_15_ASSETS")
    need(identity(receipt)==R["environment_receipt"] and identity(lock)==R["runtime_lock"],"PREPARATION_CHANGED")
    save("asset_manifest.json",R["assets"])
    R.update(assets_verified=True,model_dir=str(model),model_api=str(OUT/"model_api.original.json"),
             total_bytes=TOTAL,full_weights_local_sha_verified=True,read_only_mode="owned files chmod0444; not a provider immutable lease")

if __name__=="__main__":
    code=1
    for sig in (signal.SIGALRM,signal.SIGTERM,signal.SIGINT):
        signal.signal(sig,deadline)
    try:
        main()
        code=0
    except BaseException as exc:
        R.update(error=repr(exc),traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        R["elapsed_seconds"]=time.monotonic()-START
        u=resource.getrusage(resource.RUSAGE_SELF)
        R["usage"]={"cpu_seconds":u.ru_utime+u.ru_stime,"maxrss_bytes":u.ru_maxrss*1024}
        if OUT is not None:
            try:
                save("asset_receipt.json",R)
            except BaseException as exc:
                R.update(assets_verified=False,publication_error=repr(exc))
                code=1
        print(json.dumps(R,sort_keys=True,allow_nan=False))
    sys.exit(code)
