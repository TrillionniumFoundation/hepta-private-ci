"""Single bounded management run of two fixed saved-data posthocs."""
from pathlib import Path
import argparse,ast,hashlib,json,os,platform,subprocess,sys,time,traceback
def sha(raw):return hashlib.sha256(raw).hexdigest()
def need(ok,label):
    if not ok:raise ValueError(label)
def save(path,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
def resource_snapshot():
    base=Path("/sys/fs/cgroup").resolve()
    rows=Path("/proc/self/cgroup").read_text().splitlines()
    relative=next((x.split("::",1)[1] for x in rows if x.startswith("0::")),None)
    need(relative is not None,"cgroup v2 resource evidence")
    current=(base/relative.lstrip("/")).resolve()
    need(current.is_relative_to(base),"contained cgroup path")
    trace=[];cpu=[];memory=[]
    while True:
        row={"path":str(current)}
        f=current/"cpu.max"
        if f.is_file():
            words=f.read_text().strip().split();row["cpu.max"]=" ".join(words)
            need(len(words)==2 and int(words[1])>0,"valid CPU quota")
            if words[0]!="max":cpu.append((int(words[0]),int(words[1])))
        f=current/"memory.max"
        if f.is_file():
            text=f.read_text().strip();row["memory.max"]=text
            if text!="max":memory.append(int(text))
        trace.append(row)
        if current==base:break
        current=current.parent
    need(cpu and any(0<quota<=period for quota,period in cpu),"actual inherited CPU quota <=100 percent")
    need(memory and 0<min(memory)<=536870912,"actual inherited MemoryMax <=512MiB")
    return {"pid":os.getpid(),"pgid":os.getpgrp(),"sid":os.getsid(0),"cgroup_trace":trace,
            "effective_memory_max_upper_bytes":min(memory),"cpu_ratio_upper":min(q/p for q,p in cpu),
            "child_inheritance":"subprocess.run creates no new session or process group; same cgroup inherited"}
def main():
    p=argparse.ArgumentParser();p.add_argument("--protocol-sha256",required=True);p.add_argument("--out",required=True);a=p.parse_args()
    source=Path(__file__).resolve().parent;root=source.parent
    raw=(root/"PROTOCOL_FROZEN.json").read_bytes();need(sha(raw)==a.protocol_sha256,"protocol pin")
    protocol=json.loads(raw);out=Path(a.out).resolve()
    need(str(out)==protocol["output_root"],"fixed create-only output")
    out.mkdir(parents=True,exist_ok=False);start=time.perf_counter();runs=[];code=1
    try:
        for name,pin in protocol["source_pins"].items():
            b=(source/name).read_bytes();need(sha(b)==pin,"source identity "+name);ast.parse(b)
        for row in protocol["external_identity_files"]:
            b=Path(row["path"]).read_bytes();need(sha(b)==row["sha256"],"input manifest or completed audit identity")
        for k,v in protocol["thread_environment"].items():need(os.environ.get(k)==v,"thread environment")
        actual_resources=resource_snapshot()
        import numpy as np
        need(platform.python_version()==protocol["python_version"] and np.__version__==protocol["numpy_version"],"fixed numerical versions")
        save(out/"ENTRY.json",{"protocol_sha256":a.protocol_sha256,"source_pins":protocol["source_pins"],
             "python":sys.executable,"python_version":platform.python_version(),"numpy_version":np.__version__,"start_unix":time.time(),"actual_resources":actual_resources})
        for name,subdir in protocol["fixed_scripts"]:
            before=time.perf_counter()
            with (out/(subdir+".stdout")).open("xb") as so,(out/(subdir+".stderr")).open("xb") as se:
                try:
                    r=subprocess.run([sys.executable,str(source/name),"--out",str(out/subdir)],stdout=so,stderr=se,
                                     timeout=protocol["child_timeout_seconds"],check=False)
                    row={"script":name,"returncode":r.returncode,"timed_out":False}
                except subprocess.TimeoutExpired:
                    row={"script":name,"returncode":None,"timed_out":True}
            row["wall_seconds"]=time.perf_counter()-before;runs.append(row)
            save(out/(subdir+".PROCESS_RECEIPT.json"),row)
        for name,pin in protocol["source_pins"].items():need(sha((source/name).read_bytes())==pin,"source unchanged")
        for row in protocol["external_identity_files"]:need(sha(Path(row["path"]).read_bytes())==row["sha256"],"manifest/audit unchanged")
        code=0 if all(r["returncode"]==0 and not r["timed_out"] for r in runs) else 1
        result={"status":"COMPLETED_POSTHOC" if code==0 else "INCOMPLETE_POSTHOC","runs":runs,"source_and_identity_pins_unchanged":True}
    except BaseException as e:
        result={"status":"FAILED_PREFLIGHT_OR_MANAGEMENT","runs":runs,"error":repr(e),"traceback":traceback.format_exc()}
    result["wall_seconds"]=time.perf_counter()-start
    result["scope"]="Completion is not a model acceptance or a claim that all cross constraints passed"
    save(out/"RUN_RECEIPT.json",result);print(json.dumps(result,sort_keys=True),flush=True);return code
if __name__=="__main__":raise SystemExit(main())
