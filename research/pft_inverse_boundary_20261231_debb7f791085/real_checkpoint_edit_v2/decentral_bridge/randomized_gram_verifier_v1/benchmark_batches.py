"""Fixed 64-call batches to resolve zero CPU readings; no new random draws."""
import hashlib,json,os,resource,signal,statistics,sys,time,traceback,types
from pathlib import Path
REPEAT,SAMPLES=64,3
STATE={"phase":"entry","probe_attempts":0,"probe_returns":0,"direct_attempts":0,"direct_returns":0}
def need(ok,msg):
    if not ok: raise ValueError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def pinned(spec,cap):
    with Path(spec["path"]).open("rb") as f: b=f.read(cap+1)
    need(len(b)<=cap and len(b)==spec["bytes"] and sha(b)==spec["sha256"],"input pin")
    return b
def module(name,spec,cap):
    raw=pinned(spec,cap);v=types.ModuleType(name);v.__file__=spec["path"];sys.modules[name]=v
    exec(compile(raw,spec["path"],"exec"),v.__dict__)
    return v
def batch(k,c,v,kind):
    w,t=time.perf_counter(),time.process_time()
    for _ in range(REPEAT):
        STATE[kind+"_attempts"]+=1
        if kind=="probe":
            r=k._probe_prepared(c,v);STATE[kind+"_returns"]+=1
            need(r["arithmetic_pass"],"probe disagreement")
        else:
            r,_=k._recompute_prepared(c);STATE[kind+"_returns"]+=1
            need(r==c.upper,"direct disagreement")
    return {"repetitions":REPEAT,"cpu_seconds":time.process_time()-t,
            "wall_seconds":time.perf_counter()-w}
def run(path):
    raw=Path(path).read_bytes();need(len(raw)<16384,"protocol size");p=json.loads(raw)
    need(p["schema"]=="pft.random-gram-batched-cost.protocol.v1","schema")
    need(sys.version.split()[0]==p["python_version"],"Python version")
    need(sha(Path(__file__).read_bytes())==p["benchmark_sha256"],"benchmark source")
    k=module("cost_gram_kernel",p["kernel"],16384)
    decoder=module("cost_gram_decoder",p["checker"],32768)
    old=json.loads(pinned(p["previous_result"],65536))
    need(old["passed"] is True and old["schema"]=="pft.random-gram-probe.result.v1","previous result")
    need(old["payload_sha256"]==p["payload"]["sha256"] and old["kernel_sha256"]==p["kernel"]["sha256"]
         and old["checker_sha256"]==p["checker"]["sha256"],"previous identities")
    rows=decoder.decode_payload(pinned(p["payload"],262144))
    r={"schema":"pft.random-gram-batched-cost.result.v1","passed":False,
       "protocol_sha256":sha(raw),"benchmark_sha256":p["benchmark_sha256"],
       "kernel_sha256":p["kernel"]["sha256"],"previous_result_sha256":p["previous_result"]["sha256"],
       "parents":{},"samples":SAMPLES,"repetitions_per_sample_per_method":REPEAT,
       "fresh_random_draws":0,"new_probabilistic_admissions":0,"new_model_forwards":0,
       "native_hia_calls":0,"physical_workers":0,"probability_estimated":False,
       "timing_scope":"Same admitted integers; each method includes returned-result equality. No wire, admission or network."}
    for parent,(n,z,g,ident,_) in rows.items():
        STATE["phase"]="prepare:"+parent;c=k.prepare(n,z,g,ident)
        need(c.claim_sha256==old["parents"][parent]["fresh"]["claim_sha256"],"old claim")
        rv=bytes.fromhex(old["parents"][parent]["fresh"]["challenge_hex_little_endian"])
        need(len(rv)==16*c.k,"vector size")
        v=tuple(int.from_bytes(rv[16*j:16*(j+1)],"little") for j in range(c.k))
        samples=[]
        for i in range(SAMPLES):
            order=("probe","direct") if i%2==0 else ("direct","probe")
            item={"sample":i,"order":order}
            for kind in order:
                STATE["phase"]=parent+":"+str(i)+":"+kind
                item[kind]=batch(k,c,v,kind)
            samples.append(item)
        pm=statistics.median(x["probe"]["cpu_seconds"] for x in samples)
        dm=statistics.median(x["direct"]["cpu_seconds"] for x in samples)
        pw=statistics.median(x["probe"]["wall_seconds"] for x in samples)
        dw=statistics.median(x["direct"]["wall_seconds"] for x in samples)
        r["parents"][parent]={"claim_sha256":c.claim_sha256,"challenge_sha256":sha(rv),
            "reused_challenge_from_completed_probe":True,"samples":samples,
            "median_probe_batch_cpu_seconds":pm,"median_direct_batch_cpu_seconds":dm,
            "median_probe_cpu_seconds_per_call":pm/REPEAT,"median_direct_cpu_seconds_per_call":dm/REPEAT,
            "direct_over_probe_cpu_ratio":dm/pm if pm>0 else None,
            "median_probe_wall_seconds_per_call":pw/REPEAT,"median_direct_wall_seconds_per_call":dw/REPEAT,
            "direct_over_probe_wall_ratio":dw/pw if pw>0 else None,
            "positive_cpu_resolution_observed":pm>0 and dm>0,
            "probe_multiplications_per_call":2965,"direct_multiplications_per_call":16632}
    need(STATE["probe_returns"]==STATE["direct_returns"]==384,"completion count")
    need(all(x["positive_cpu_resolution_observed"] for x in r["parents"].values()),"CPU unresolved")
    need("numpy" not in sys.modules and "torch" not in sys.modules,"framework imported")
    r["passed"]=True;STATE["phase"]="complete"
    return r
def main():
    need(len(sys.argv)==3,"usage: benchmark protocol result")
    for key,value in [(resource.RLIMIT_CPU,(15,16)),(resource.RLIMIT_AS,(512*1024**2,)*2),
                      (resource.RLIMIT_FSIZE,(4*1024**2,)*2),(resource.RLIMIT_CORE,(0,0))]:
        resource.setrlimit(key,value)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError("wall60")))
    signal.alarm(60);w,t=time.perf_counter(),time.process_time();code=0
    try: r=run(sys.argv[1])
    except BaseException as error:
        code=1;r={"schema":"pft.random-gram-batched-cost.failure.v1","passed":False,
                  "error_type":type(error).__name__,"error":str(error)[:1024],
                  "traceback":traceback.format_exc()[-8192:]}
    r["observed_counts"]=dict(STATE)
    r["total_cost"]={"wall_seconds":time.perf_counter()-w,"cpu_seconds":time.process_time()-t,
                    "peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024}
    r["limits"]={n:list(resource.getrlimit(getattr(resource,n))) for n in
                 ("RLIMIT_CPU","RLIMIT_AS","RLIMIT_FSIZE","RLIMIT_CORE")}
    r["affinity"]=sorted(os.sched_getaffinity(0))
    with Path(sys.argv[2]).open("xb") as f:f.write((json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
    signal.alarm(0);print(json.dumps({"passed":r["passed"],"counts":STATE,"total_cost":r["total_cost"]}))
    return code
if __name__=="__main__": raise SystemExit(main())
