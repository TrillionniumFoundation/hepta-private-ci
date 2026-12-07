"""One retained native experiment; source freeze required before invocation."""
import base64,gzip,hashlib,json,platform,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
RUST=Path("/Users/qianqi/.rustup/toolchains/1.96.0-aarch64-apple-darwin/bin")
def execute(name,command,timeout=240):
    started=time.time()
    result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=timeout)
    (ROOT/(name+".stdout.log")).write_text(result.stdout)
    (ROOT/(name+".stderr.log")).write_text(result.stderr)
    receipt={"argv":command,"exit_code":result.returncode,"wall_seconds":time.time()-started,
        "stdout_sha256":hashlib.sha256(result.stdout.encode()).hexdigest(),
        "stderr_sha256":hashlib.sha256(result.stderr.encode()).hexdigest()}
    (ROOT/(name+".command.json")).write_text(json.dumps(receipt,indent=2)+"\n")
    print(json.dumps({"name":name,**receipt}),flush=True)
    if result.returncode:raise SystemExit(result.returncode)
def main():
    commit=(ROOT/"FROZEN_SOURCE_COMMIT.txt").read_text().strip()
    assert len(commit)==40 and all(c in "0123456789abcdef" for c in commit)
    if (ROOT/"SOURCE_MANIFEST.json").exists():raise SystemExit("attempt already started; no in-place rerun")
    manifest={"source_commit":commit,"platform":platform.platform(),"python":sys.version,"files":{}}
    for p in sorted(ROOT.iterdir()):
        if p.suffix in (".rs",".py") or p.name=="PROTOCOL.json":
            raw=p.read_bytes();manifest["files"][p.name]={"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),
                "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
    assert manifest["files"]["native_baseline.rs"]["git_blob"]=="908c1139c2ea63806400596bea9eb122740a37ca"
    (ROOT/"SOURCE_MANIFEST.json").write_text(json.dumps(manifest,indent=2)+"\n")
    execute("compile",[str(RUST/"rustc"),"--edition=2024","-C","opt-level=3","qualify.rs","-o","qualify"])
    execute("run",[str(ROOT/"qualify")])
    execute("oracle",[sys.executable,str(ROOT/"oracle.py")])
    records=[json.loads(line) for line in (ROOT/"run.stdout.log").read_text().splitlines()]
    timing=[]
    for p in (4,15,65):
        values={r["mode"]:r["seconds"] for r in records if r["kind"]=="timing" and r["p"]==p}
        medians={mode:sorted(v)[len(v)//2] for mode,v in values.items()}
        timing.append({"p":p,"batch_solves":64,"median_seconds":medians,"native_div_certificate":medians[0]/medians[1]})
    observed={"schema":"hepta.native-ridge-general-certificate.observed.v1",
        "records":[r for r in records if r["kind"]!="timing"],"timing":timing,
        "native_product_integrated":False,"exact_unrounded_ridge_solution_certified":False,
        "authority_or_pouw_granted":False,"end_to_end_training_speedup":False}
    (ROOT/"OBSERVED.json").write_text(json.dumps(observed,indent=2)+"\n")
    traces={}
    for p in sorted(ROOT.glob("trace-p*-n*.json")):
        raw=p.read_bytes();packed=gzip.compress(raw,mtime=0);encoded=base64.b64encode(packed).decode()
        p.with_suffix(".json.gz").write_bytes(packed)
        parts=[]
        for i in range(0,len(encoded),48000):
            name=p.name+f".gz.base64.part{i//48000:02d}";(ROOT/name).write_text(encoded[i:i+48000]);parts.append(name)
        traces[p.name]={"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),
            "gzip_sha256":hashlib.sha256(packed).hexdigest(),"gzip_bytes":len(packed),"base64_parts":parts}
    (ROOT/"TRACE_MANIFEST.json").write_text(json.dumps(traces,indent=2)+"\n")
    print(json.dumps(observed),flush=True)
if __name__=="__main__":main()
