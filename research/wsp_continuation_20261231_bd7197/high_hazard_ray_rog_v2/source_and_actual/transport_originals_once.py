"""One metadata-only download/extraction transaction. No array/JSONL decode."""
import time
ENTRY=time.monotonic()
import resource as _early_resource, signal as _early_signal
def _entry_timeout(_s,_f): raise TimeoutError("Absolute metadata transport deadline")
for _kind,_cap in ((_early_resource.RLIMIT_CPU,10),(_early_resource.RLIMIT_AS,256<<20),
                   (_early_resource.RLIMIT_FSIZE,4<<20),(_early_resource.RLIMIT_CORE,0)):
    _soft,_hard=_early_resource.getrlimit(_kind)
    _lim=min([_cap]+[x for x in (_soft,_hard) if x!=_early_resource.RLIM_INFINITY])
    _early_resource.setrlimit(_kind,(_lim,_lim))
_early_signal.signal(_early_signal.SIGALRM,_entry_timeout)
_early_signal.signal(_early_signal.SIGTERM,_entry_timeout)
_early_signal.setitimer(_early_signal.ITIMER_REAL,max(.001,ENTRY+45-time.monotonic()))
from pathlib import Path
import argparse,base64,hashlib,io,json,os,resource,signal,sys,urllib.request,urllib.error,zipfile
ROOT=Path(__file__).resolve().parent
def need(ok,message):
    if not ok: raise ValueError(message)
def sha(b): return hashlib.sha256(b).hexdigest()
def alarm(_s,_f): raise TimeoutError("Transport wall deadline")
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*_args,**_kwargs):
        raise ValueError("Redirect forbidden")
def verify(b,d):
    need(len(b)==d["bytes"] and sha(b)==d["sha256"],"Pinned byte identity")
    if "git_blob_sha" in d:
        need(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==d["git_blob_sha"],
             "Git original blob identity")
def durable(path,b):
    with path.open("xb") as f:
        f.write(b); f.flush(); os.fsync(f.fileno())
def member(raw,name,expected_bytes=None):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(z.namelist().count(name)==1,"Unique selected archive member")
        item=z.getinfo(name)
        need(not item.is_dir() and 0<=item.file_size<=8<<20,"Bounded selected member")
        if expected_bytes is not None: need(item.file_size==expected_bytes,"Exact member length")
        return z.read(item)
def main():
    for kind,cap in ((resource.RLIMIT_CPU,10),(resource.RLIMIT_AS,256<<20),
                     (resource.RLIMIT_FSIZE,4<<20),(resource.RLIMIT_CORE,0)):
        soft,hard=resource.getrlimit(kind)
        limit=min([cap]+[x for x in (soft,hard) if x!=resource.RLIM_INFINITY])
        resource.setrlimit(kind,(limit,limit))
    signal.signal(signal.SIGALRM,alarm); signal.signal(signal.SIGTERM,alarm)
    signal.setitimer(signal.ITIMER_REAL,max(.001,ENTRY+45-time.monotonic()))
    p=argparse.ArgumentParser()
    p.add_argument("--plan-sha256",required=True)
    p.add_argument("--output-root",required=True)
    p.add_argument("--mode",required=True,choices=("http","cache"))
    p.add_argument("--cache-dir")
    args=p.parse_args()
    plan_raw=(ROOT/"TRANSPORT_PLAN.json").read_bytes()
    need(sha(plan_raw)==args.plan_sha256,"Exact transport plan")
    plan=json.loads(plan_raw)
    need(plan["schema"]=="hepta.posterior-ray-original-byte-transport.v1","Plan schema")
    need(len(plan["objects"])==5 and len(plan["outputs"])==9,"Exactly five objects and nine outputs")
    out=Path(args.output_root)
    need(out.is_absolute(),"Explicit absolute output root")
    out.mkdir(exist_ok=False)
    (out/"objects").mkdir(); (out/"original_inputs").mkdir()
    counts=dict(http_attempts=0,http_completed=0,cache_reads=0,object_bytes=0,
                selected_raw_members=0,restored_files=0,numeric_decodes=0,
                training_json_rows_decoded=0,analysis_calls=0,helper_calls=0,
                candidate_materializations=0,target_native_calls=0)
    durable(out/"INTENT.json",(json.dumps(dict(plan_sha256=args.plan_sha256,mode=args.mode,
              pid=os.getpid(),objects=plan["objects"],scientific_execution_admitted=False),indent=2)+"\n").encode())
    fd=os.open(out,os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)
    objects={}
    try:
        token=os.environ.get("HEPTA_GITHUB_READ_TOKEN","") if args.mode=="http" else ""
        opener=urllib.request.build_opener(NoRedirect())
        for item in plan["objects"]:
            expected_url="https://api.github.com/repos/"+plan["repository"]+"/git/blobs/"+item["git_blob_sha"]
            need(item["api_url"]==expected_url,"Pinned GitHub API endpoint")
            if args.mode=="cache":
                need(args.cache_dir is not None and Path(args.cache_dir).is_absolute(),"Explicit authorized cache")
                path=Path(args.cache_dir)/(item["git_blob_sha"]+".blob")
                need(path.is_file() and not path.is_symlink(),"Regular cached original blob")
                b=path.read_bytes(); counts["cache_reads"]+=1
            else:
                headers={"Accept":"application/vnd.github+json","User-Agent":"Hepta-original-byte-restoration"}
                if token: headers["Authorization"]="Bearer "+token
                request=urllib.request.Request(expected_url,headers=headers)
                counts["http_attempts"]+=1
                remaining=ENTRY+45-time.monotonic()
                need(remaining>0,"Absolute transport time")
                with opener.open(request,timeout=min(10.,remaining)) as response:
                    need(response.geturl()==expected_url and response.status==200,"Exact successful endpoint")
                    encoded=response.read((3<<20)+1)
                need(len(encoded)<=3<<20,"Bounded metadata JSON response")
                result=json.loads(encoded)
                need(result["sha"]==item["git_blob_sha"] and result["size"]==item["bytes"]
                     and result["encoding"]=="base64","Original API blob metadata")
                b=base64.b64decode("".join(result["content"].split()),validate=True)
                counts["http_completed"]+=1
            verify(b,item)
            objects[item["id"]]=b
            counts["object_bytes"]+=len(b)
            durable(out/"objects"/(item["git_blob_sha"]+".blob"),b)
        restored={}
        for item in plan["outputs"]:
            name=item["name"]
            need(Path(name).name==name and name not in restored,"Unique flat output name")
            raw=objects[item["object_id"]]
            path=item["member"]
            if path is None:
                b=raw
            elif "!" in path:
                outer,inner=path.split("!")
                container=member(raw,outer)
                need(sha(container)==item["nested_container_sha256"],"Original nested NPZ identity")
                b=member(container,inner,item["bytes"])
                counts["selected_raw_members"]+=2
            else:
                b=member(raw,path,item["bytes"])
                counts["selected_raw_members"]+=1
            verify(b,item)
            target=out/"original_inputs"/name
            durable(target,b)
            need(target.read_bytes()==b,"Restored raw readback")
            restored[name]=dict(path=str(target.resolve()),bytes=len(b),sha256=sha(b))
            counts["restored_files"]+=1
        summary=dict(schema="hepta.posterior-ray-original-byte-restoration.v1",
            status="restored_exact_original_bytes",plan_sha256=args.plan_sha256,
            mode=args.mode,credential_value_logged=False,counts=counts,data=restored,
            new_locator_binding_requires_new_freeze=True,
            new_environment_binding_required=True,scientific_execution_admitted=False)
        durable(out/"RESTORED_INPUT_BINDINGS.json",(json.dumps(summary,indent=2)+"\n").encode())
        for d in (out/"objects",out/"original_inputs",out):
            fd=os.open(d,os.O_RDONLY)
            try: os.fsync(fd)
            finally: os.close(fd)
        need(time.monotonic()-ENTRY<45,"Final metadata deadline")
        print(json.dumps(dict(status=summary["status"],counts=counts,
                              elapsed_including_fsync_seconds=time.monotonic()-ENTRY)))
        return 0
    except BaseException as e:
        failure=dict(schema="hepta.posterior-ray-transport-failure.v1",status="failed",
            error_type=type(e).__name__,http_status=e.code if isinstance(e,urllib.error.HTTPError) else None,
            counts=counts,automatic_retry=False,scientific_execution_admitted=False)
        try: durable(out/"FAILURE.json",(json.dumps(failure,indent=2)+"\n").encode())
        except BaseException: pass
        print(json.dumps(failure),file=sys.stderr)
        return 1
if __name__=="__main__":
    raise SystemExit(main())
