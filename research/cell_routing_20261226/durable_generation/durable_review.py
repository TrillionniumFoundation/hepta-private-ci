"""Independent reconstruction of per-step accounting and cold-recovery equality."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
PHASES={"reference":0,"cut":43,"resume":0,"rollback-plain":41,"rollback-alternate":41,"failure-review":0}
SOURCES=("DURABLE_PLAN.md","durable_trial.py","durable_review.py","shared_tokens.py","carry_host.py")
KEYS=("dense_macs","neural_calls","events","output_bytes")
MODES=("plain","alternate")


def check(x):
    if not x:
        raise ValueError("durable checkpoint evidence")


def encode(x):
    return json.dumps(x,allow_nan=False,sort_keys=True,separators=(",",":"))


def digest(x):
    return sha256(encode(x).encode()).hexdigest()


def inputs():
    return {p:sha256((HERE/p if (HERE/p).exists() else HERE.parent/p).read_bytes()).hexdigest()
            for p in SOURCES}


def charges(mode,start,stop,n):
    values=[]
    for i in range(start,stop):
        use=int(mode=="alternate" and not i%2)
        values.append(dict(zip(KEYS,[(n if not i else 1)*(16384+6144*use),1+use,1,1],strict=True)))
    return values


def total(rows):
    return {k:sum(row[k] for row in rows) for k in KEYS}


def collect(root):
    check((root/"exits.txt").read_text().splitlines()==[f"{s} {v}" for s,v in PHASES.items()])
    def read(k):
        return json.loads((root/(k+".json")).read_bytes())
    original,first,second,aborted=map(read,("reference","cut","resume","failure-review"))
    check(original.keys()==first.keys()==second.keys() and set(aborted)==set(MODES))
    records=[]
    for label,row in sorted(original.items()):
        mode=row["mode"]
        n=row["prompt_bytes"]
        a=first[label]
        r=second[label]
        b=r["rows"]
        check(r["boundary"]==a[-1]["state"] and r["version"]==[1,8])
        check(len(a)==len(b)==8 and a+b==row["rows"])
        trace=a+b
        projection=r["projection"]
        check(len(projection)==16 and 0<r["stored"]<=4*1024*1024)
        costs=charges(mode,0,16,n)
        for i,(t,p,c) in enumerate(zip(trace,projection,costs,strict=True)):
            use=mode=="alternate" and i%2==0
            check(type(t["byte"]) is int and 0<=t["byte"]<=255)
            check(t["measured"]==p["reserved_cost"]==c and p["process_id"]=="worker" and
                  p["operation_id"]==f"next-{i:02}" and p["outcome"]=="succeeded")
            check(p["result_digest"]==t["state"] and p["action"]==("MEMORY" if use else "BASE"))
            check((t["memory"] is None)==(mode=="plain") and len(t["fast"])==len(t["logits"])==64)
        check(trace[-1]["remaining"]==0)
        records.append(dict(case=label,n=n,mode=mode,seed=row["seed"],charged=total(costs),
                            reference=digest(row["rows"]),recovered=digest(trace),
                            states=digest([t["state"] for t in trace]),boundary=r["boundary"],
                            last=trace[-1]["state"],bytes=digest([t["byte"] for t in trace]),
                            snapshot=r["stored"],reservation=digest(projection)))
    for mode in MODES:
        f=aborted[mode]
        found=original[f"s2963p0-{mode}"]
        check(f["last"]==found["rows"][6]["state"] and f["committed"]==7 and f["admitted"]==8 and
              f["phase"]=="failed" and f["retained_charge"]==total(charges(mode,0,8,found["prompt_bytes"])))
    names=["reference.json","cut.json","resume.json","failure-review.json","exits.txt"]
    return dict(version=1,entries=records,errors=aborted,retained_consumers=0,owner_hosts=1,
                trace_files={p:sha256((root/p).read_bytes()).hexdigest() for p in names},
                sources=inputs(),exits=PHASES)


def review(raw):
    check(raw["version"]==1 and raw["sources"]==inputs() and raw["exits"]==PHASES)
    check(raw["owner_hosts"]==1 and raw["retained_consumers"]==0)
    entries=raw["entries"]
    k,left=divmod(len(entries),len(MODES)*3)
    check(k and not left)
    lookup={r["case"]:r for r in entries}
    check(len(lookup)==len(entries))
    for seed in (2963,2965,2967):
        for i in range(k):
            for m in MODES:
                r=lookup[f"s{seed}p{i}-{m}"]
                check(r["seed"]==seed and r["mode"]==m and r["reference"]==r["recovered"])
                check(r["charged"]==total(charges(m,0,16,r["n"])) and 0<r["snapshot"]<=4*1024*1024)
                for key in ("reference","states","boundary","last","bytes","reservation"):
                    check(len(bytes.fromhex(r[key]))==32)
    for m in MODES:
        f=raw["errors"][m]
        n=lookup["s2963p0-"+m]["n"]
        check(f["retained_charge"]==total(charges(m,0,8,n)) and
              f["committed"]==7 and f["admitted"]==8 and f["phase"]=="failed")
    return dict(count=len(entries),prompts=k,successful=total([r["charged"] for r in entries]),
                interrupted=total([f["retained_charge"] for f in raw["errors"].values()]),
                min_bytes=min(r["snapshot"] for r in entries),max_bytes=max(r["snapshot"] for r in entries))


if __name__=="__main__":
    root=Path(sys.argv[1])
    if root.is_dir():
        report=collect(root)
        review(report)
        print(encode(report))
    else:
        print(encode(review(json.loads(root.read_bytes()))))
