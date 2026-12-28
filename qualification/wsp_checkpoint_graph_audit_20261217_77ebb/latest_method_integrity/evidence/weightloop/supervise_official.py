"""Transport-only supervisor for the unchanged WeightLoop CPU example and tests."""
from pathlib import Path
import datetime,hashlib,json,math,os,platform,resource,signal,subprocess,sys,time

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/"upstream"
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def dump(path,obj):
    data=(json.dumps(obj,indent=2,allow_nan=False)+"\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(data);stream.flush();os.fsync(stream.fileno())
def check_sources(manifest):
    for row in manifest["files"]:
        raw=(SOURCE/row["path"]).read_bytes()
        assert len(raw)==row["bytes"] and hashlib.sha256(raw).hexdigest()==row["sha256"],row["path"]
        assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()==row["git_blob"],row["path"]
def main():
    p=json.loads((ROOT/"EXECUTION_FROZEN.json").read_text())
    assert p["request_id"]=="wsp77-weightloop-official-cpu-20261217-v1"
    assert sha(__file__)==p["supervisor_sha256"]
    assert sha(ROOT/"SOURCE_MANIFEST.json")==p["source_manifest_sha256"]
    assert sys.executable==p["python_executable"]
    manifest=json.loads((ROOT/"SOURCE_MANIFEST.json").read_text());check_sources(manifest)
    out=ROOT/"run";out.mkdir(exist_ok=False)
    started=time.monotonic();baseline=resource.getrusage(resource.RUSAGE_CHILDREN)
    dump(out/"RUN_CLAIM.json",{"request_id":p["request_id"],"protocol_sha256":sha(ROOT/"EXECUTION_FROZEN.json"),"utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"pid":os.getpid(),"source_verified":True})
    env=os.environ.copy()
    env.update(p["environment"])
    rows=[];failed=False
    for cmd in p["commands"]:
        if failed:break
        used=resource.getrusage(resource.RUSAGE_CHILDREN)
        cpu_used=(used.ru_utime+used.ru_stime)-(baseline.ru_utime+baseline.ru_stime)
        wall_left=p["outer_wall_seconds"]-(time.monotonic()-started)
        cpu_left=math.floor(p["child_cpu_seconds"]-cpu_used)
        if wall_left<=0 or cpu_left<1:
            rows.append({"name":cmd["name"],"status":"budget_exhausted_before_launch"});failed=True;break
        def limits():
            resource.setrlimit(resource.RLIMIT_CPU,(cpu_left,cpu_left))
            resource.setrlimit(resource.RLIMIT_FSIZE,(8*1024*1024,8*1024*1024))
        stdout=out/(cmd["name"]+".stdout.log");stderr=out/(cmd["name"]+".stderr.log")
        t=time.monotonic();u=resource.getrusage(resource.RUSAGE_CHILDREN)
        status="completed"
        with stdout.open("xb") as so,stderr.open("xb") as se:
            proc=subprocess.Popen(cmd["argv"],cwd=SOURCE,env=env,stdout=so,stderr=se,start_new_session=True,preexec_fn=limits)
            try:rc=proc.wait(timeout=wall_left)
            except subprocess.TimeoutExpired:
                status="wall_timeout";os.killpg(proc.pid,signal.SIGKILL);rc=proc.wait()
        v=resource.getrusage(resource.RUSAGE_CHILDREN)
        row={"name":cmd["name"],"argv":cmd["argv"],"cwd":str(SOURCE),"exit_code":rc,"status":status,"wall_seconds":time.monotonic()-t,"child_cpu_seconds":v.ru_utime+v.ru_stime-u.ru_utime-u.ru_stime,"stdout_sha256":sha(stdout),"stderr_sha256":sha(stderr)}
        rows.append(row);dump(out/(cmd["name"]+".receipt.json"),row)
        failed=rc!=0
    check_sources(manifest)
    final_usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt={"schema":"official-cpu-reproduction-v1","request_id":p["request_id"],"finished_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"protocol_sha256":sha(ROOT/"EXECUTION_FROZEN.json"),"source_manifest_sha256":p["source_manifest_sha256"],"all_author_bytes_unmodified_after_run":True,"commands":rows,"wall_seconds":time.monotonic()-started,"child_cpu_seconds":final_usage.ru_utime+final_usage.ru_stime-baseline.ru_utime-baseline.ru_stime,"status":"failed" if failed else "completed","scope":"Author 18 tests and synthetic planted demo; no four native scientific task fits, no Hepta model access, no new Hepta holdout or LLM calls."}
    dump(out/"EXECUTION_RECEIPT.json",receipt)
    print(json.dumps(receipt,indent=2))
    return 1 if failed else 0
if __name__=="__main__":raise SystemExit(main())
