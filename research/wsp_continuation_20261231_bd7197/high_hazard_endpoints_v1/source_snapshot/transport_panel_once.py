"""Metadata-only: one exact saved-panel Git blob, no compressed-row decode."""
import time
ENTRY=time.monotonic()
import resource,signal
def alarm(_s,_f):raise TimeoutError("One panel transport deadline")
for k,c in ((resource.RLIMIT_CPU,5),(resource.RLIMIT_AS,128<<20),(resource.RLIMIT_FSIZE,4<<20),(resource.RLIMIT_CORE,0)):
    a,b=resource.getrlimit(k);v=min([c]+[x for x in (a,b) if x!=resource.RLIM_INFINITY]);resource.setrlimit(k,(v,v))
signal.signal(signal.SIGALRM,alarm);signal.signal(signal.SIGTERM,alarm)
signal.setitimer(signal.ITIMER_REAL,max(.001,ENTRY+20-time.monotonic()))
from pathlib import Path
import argparse,base64,hashlib,json,os,sys,urllib.request,urllib.error
ROOT=Path(__file__).resolve().parent
def need(v,m):
    if not v:raise ValueError(m)
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*_a,**_kw):raise ValueError("Redirect forbidden")
def durable(p,b):
    with p.open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def main():
    p=argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--plan-sha256",required=True);args=p.parse_args()
    raw=(ROOT/"PANEL_TRANSPORT_PLAN.json").read_bytes()
    need(hashlib.sha256(raw).hexdigest()==args.plan_sha256,"Exact one-object plan")
    plan=json.loads(raw);item=plan["object"]
    url="https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/e36867fc249cfdc686ff599a23a0b8da9e42d333"
    need(item["api_url"]==url and item["bytes"]==1366475 and item["sha256"]==
        "0066ad620e94aff521319cbc0094d19edf20bb35522255b1c88ff3ee4fb7dd44","Original fixed saved panel")
    out=ROOT/"panel_transport_once";out.mkdir(exist_ok=False)
    inputs=ROOT/"inputs";inputs.mkdir(exist_ok=False)
    counts=dict(http_attempts=0,http_completed=0,compressed_panel_bytes=0,
        numeric_decodes=0,exposed_rows_decoded=0,target_native_loads=0,target_native_calls=0)
    durable(out/"INTENT.json",(json.dumps(dict(plan_sha256=args.plan_sha256,object=item,
        automatic_retry=False,scientific_execution_admitted=False),indent=2)+"\n").encode())
    fd=os.open(out,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    try:
        headers={"Accept":"application/vnd.github+json","User-Agent":"Hepta-exact-saved-panel-restoration"}
        token=os.environ.get("HEPTA_GITHUB_READ_TOKEN","")
        if token:headers["Authorization"]="Bearer "+token
        request=urllib.request.Request(url,headers=headers)
        counts["http_attempts"]+=1
        with urllib.request.build_opener(NoRedirect()).open(request,timeout=min(12,max(.01,ENTRY+20-time.monotonic()))) as r:
            need(r.status==200 and r.geturl()==url,"Exact successful endpoint")
            encoded=r.read((3<<20)+1)
        need(len(encoded)<=3<<20,"Bounded API response")
        meta=json.loads(encoded)
        need(meta["sha"]==item["git_blob_sha"] and meta["size"]==item["bytes"] and
             meta["encoding"]=="base64","Original Git blob metadata")
        b=base64.b64decode("".join(meta["content"].split()),validate=True)
        need(len(b)==item["bytes"] and hashlib.sha256(b).hexdigest()==item["sha256"],"Exact original bytes")
        need(hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()==item["git_blob_sha"],"Git byte identity")
        counts["http_completed"]+=1;counts["compressed_panel_bytes"]=len(b)
        target=inputs/"EPISODES.jsonl.gz";durable(target,b)
        need(target.read_bytes()==b,"Original saved bytes read back")
        result=dict(schema="hepta.posterior-ray-endpoint.panel-transport.v1",status="restored_original_bytes",
            source=item,output=dict(path=str(target),bytes=len(b),sha256=item["sha256"]),
            counts=counts,credential_value_logged=False,scientific_execution_admitted=False)
        durable(out/"RESULT.json",(json.dumps(result,indent=2)+"\n").encode())
        for d in (out,inputs,ROOT):
            fd=os.open(d,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
        need(time.monotonic()-ENTRY<20,"Transport including final fsync")
        print(json.dumps(dict(status=result["status"],counts=counts,elapsed_including_fsync_seconds=time.monotonic()-ENTRY)))
        return 0
    except BaseException as exc:
        fail=dict(status="failed",error_type=type(exc).__name__,http_status=exc.code if isinstance(exc,urllib.error.HTTPError) else None,
                  counts=counts,automatic_retry=False,scientific_execution_admitted=False)
        try:durable(out/"FAILURE.json",(json.dumps(fail,indent=2)+"\n").encode())
        except BaseException:pass
        print(json.dumps(fail),file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
