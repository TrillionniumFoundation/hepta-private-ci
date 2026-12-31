"""Stateless raw-text interface. The model process has no evaluation or destination argument."""
from pathlib import Path
from time import perf_counter_ns
import hashlib,json,os,subprocess,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from policy import PRIMARY,ARMS,canonical

def packed(data):
    return json.dumps(data,separators=(",",":"),sort_keys=True,ensure_ascii=False).encode("utf8")

def sha(raw):return hashlib.sha256(raw).hexdigest()

def lock():
    data=(D/"MODEL.sha256").read_bytes()
    for row in data.decode().splitlines():
        digest,name=row.split()
        if sha((D/name).read_bytes())!=digest:raise ValueError("model version")
    return sha(data)

def assess(work,requests):
    if not __debug__:raise RuntimeError("checks required")
    if type(requests) is not list or any(type(s) is not str for s in requests):
        raise ValueError("expected a raw string array")
    pin=lock()
    raw=packed(requests)
    t=perf_counter_ns()
    env=dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
    result=subprocess.run([sys.executable,"-IB",str(D/"fusion_exec.py"),str(Path(work).resolve())],
                input=raw,capture_output=True,check=True,env=env)
    elapsed=perf_counter_ns()-t
    data=json.loads(result.stdout)
    out=data["answers"]
    if set(out)!=set(ARMS):raise ValueError("arm mismatch")
    report=dict(primary=PRIMARY,model=pin,source=sha(raw),count=len(requests),
                summary=data["summary"],time_ns=dict(data["time_ns"],subprocess=elapsed),runs={})
    for name in ARMS:
        values=out[name]
        if type(values) is not list or len(values)!=len(requests) or any(canonical(s)!=s for s in values):
            raise ValueError("answer contract")
        report["runs"][name]=dict(answer=sha(packed(values)),count=len(values),
                                  issued=sum(v is not None for v in values))
    return out,report

def predict_batch(work,requests,mode=PRIMARY):
    if mode not in ARMS:raise ValueError("unknown arm")
    return assess(work,requests)[0][mode]

def run(work,raw,dest):
    dest=Path(dest)
    if dest.exists():raise FileExistsError("destination exists")
    requests=json.loads(raw.decode("utf8"))
    out,report=assess(work,requests)
    report["canonical_source"]=report["source"]
    report["source"]=sha(raw)
    dest.mkdir(exist_ok=False)
    for name in ARMS:
        with (dest/(name+".json")).open("xb") as f:f.write(packed(out[name]))
    with (dest/"SEALED.json").open("xb") as f:f.write(packed(report))
    return report

if __name__=="__main__":
    work,source,dest=map(Path,sys.argv[1:])
    run(work,source.read_bytes(),dest)
