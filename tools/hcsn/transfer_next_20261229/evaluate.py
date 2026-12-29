"""Prequential transfer experiment. No network, GPU, model search or target access."""
import os
for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[k]="1"

from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
import time
from tempfile import TemporaryDirectory

from judge import PIN,must
from program import ARMS,Control,Trial,FEES,digest
from writer import Worker

HERE = Path(__file__).resolve().parent
FROZEN = "bcb37669909fb8e36afe46909087d57c78b62bf79ede4d67c6cc86bb874e6f9b"
FIXED = ("A","AB","ABC","ABCD")


def files():
    return {p.name:sha256(p.read_bytes()).hexdigest() for p in sorted(HERE.glob("*.py"))}


def save(path,obj):
    with path.open("xb") as f:
        f.write((json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode())
        f.flush()
        os.fsync(f.fileno())


def outcomes(row):
    return row[-1][2],sum(FEES[j] for j,p,y in row)


def aggregate(rows):
    results=[outcomes(t) for t in rows]
    n = len(results)
    done = sum(x for x,y in results)
    spent = sum(y for x,y in results)
    ev = 16*done-spent
    ce = -math.log(math.fsum(math.exp(y/16.-x) for x,y in results)/n)
    calls = Counter(j for row in rows for j,p,y in row)
    hits = Counter(j for row in rows for j,p,y in row if y)
    must(sum(hits.values())==done and sum(v*FEES[k] for k,v in calls.items())==spent,"account")
    return dict(n=n,done=done,spent=spent,net_ticks=ev,net=ev/(16*n),ce=ce,
                calls=[calls[i] for i in range(4)],hits=[hits[i] for i in range(4)])


def compare(a,b):
    plus=minus=more=less=changed=answer_change=0
    for x,y in zip(a,b,strict=True):
        l,cost=outcomes(x)
        r,old=outcomes(y)
        plus+=int(l>r)
        minus+=int(l<r)
        more+=max(0,cost-old)
        less+=max(0,old-cost)
        changed+=int(x!=y)
        answer_change+=int(any(p!=q for p,q in zip(x,y)))
    return dict(extra=plus,lost=minus,extra_spend=more,saved=less,
                changed=changed,different_common_prefix=answer_change,
                net_tick_difference=16*(plus-minus)+less-more)


def computed(groups):
    metrics={k:aggregate(v) for k,v in groups.items()}
    compare_main={k:compare(groups["main"],v) for k,v in groups.items() if k!="main"}
    for k,row in compare_main.items():
        must(metrics["main"]["net_ticks"]-metrics[k]["net_ticks"]==row["net_tick_difference"],"contrast")
    return dict(summary=metrics,main_minus=compare_main)


def conditions(held,combined):
    a,b=held["summary"],combined["summary"]
    result={}
    for k in a:
        if k=="main":
            continue
        result[k]=dict(held_net=a["main"]["net_ticks"]>a[k]["net_ticks"],
                       held_ce=a["main"]["ce"]>a[k]["ce"],
                       total_net=b["main"]["net_ticks"]>b[k]["net_ticks"])
    return dict(vs=result, expand=all(all(q.values()) for k,q in result.items() if k!="compact"),
                physical_gain=all(result["compact"].values()),
                compact_equal=combined["main_minus"]["compact"]["changed"]==0)


def audit(repo,kit,source,out,tmp):
    c=Control(repo,tmp)
    w=Worker(kit,tmp)
    input_pin="unit-only" if source=="--synthetic" else PIN
    identity=dict(freeze=FROZEN,files=files(),input=input_pin,weights=w.report,control=c.info)
    root = digest(identity)
    active=[]
    clocks={}
    logs={}
    groups={}
    keys={}
    pools={}
    for phase in ("adapt","held"):
        logs[phase]={}
        clocks[phase]={}
        groups[phase]={}
        for k in ARMS:
            initial = c.empty if phase=="adapt" else pools[k]
            t=time.process_time_ns()
            run=Trial(c,k,phase,initial,root).run(source,w)
            clocks[phase][k]=dict(worker_ns=run.cpu,host_and_worker_ns=time.process_time_ns()-t)
            must(run.keys==keys.setdefault(phase,run.keys),"group assignment")
            logs[phase][k]=run.describe()
            groups[phase][k]=run.rows
            if phase=="adapt":
                pools[k]=run.state
        if phase=="held":
            must(not keys["held"]&keys["adapt"],"no test overlap")
        report=dict(root=root,phase=phase,group=run.group,size=len(run.keys),
                    active=logs[phase],sealed_bank_digest={k:sha256(v).hexdigest() for k,v in pools.items()})
        payload = digest(report)
        save(out/(phase+".json"),report)
        must(digest(json.loads((out/(phase+".json")).read_bytes()))==payload,"sealed phase")
        root=payload
        active.append(payload)
    # Only after both append-only reports exist may alternate actions be examined.
    extra={}
    solos={}
    for phase in ("adapt","held"):
        extra[phase]={}
        solos[phase]={}
        for arm in ("full","soloA","soloB","soloC","soloD"):
            t=time.process_time_ns()
            run=Trial(c,arm,phase,c.empty,root).run(source,w)
            clocks[phase][arm]=dict(worker_ns=run.cpu,host_and_worker_ns=time.process_time_ns()-t)
            must(run.keys==keys[phase],"posthoc sample drift")
            extra[phase][arm]=run.describe()
            if arm=="full":
                for k in ("main","pooled","smooth","probe","cautious"):
                    must(all(x==y[:len(x)] for x,y in zip(groups[phase][k],run.rows,strict=True)),
                         "alternative information entered a task")
                for k in FIXED:
                    groups[phase][k]=[row[:len(k)] for row in run.rows]
            else:
                solos[phase][arm[-1]]=aggregate(run.rows)
        must(all(x==y[:len(x)] for x,y in zip(groups[phase]["A"],groups[phase]["main"],strict=True)),
             "first action")
    stats={p:computed(g) for p,g in groups.items()}
    together={k:v+groups["held"][k] for k,v in groups["adapt"].items()}
    stats["combined"]=computed(together)
    decision=conditions(stats["held"],stats["combined"])
    states={k:[list(c.b.column(pools[k],j)) for j in range(12)] for k in ARMS}
    return dict(protocol=identity,locks=active,posthoc=extra,solo=solos,stages=stats,decision=decision,
                banks=states,source_unique=sum(len(k) for k in keys.values()),overlap=0),clocks


def main():
    must(len(sys.argv)==6,"command: evaluate.py MODE REPO KIT DOCS OUTPUT")
    op=sys.argv[1]
    repo,kit,docs,out=[Path(x).resolve() for x in sys.argv[2:]]
    must(op in ("evaluate","selftest"),"action")
    must(sha256((docs/"FREEZE.md").read_bytes()).hexdigest()==FROZEN,"frozen plan")
    if op=="evaluate":
        lock=json.loads((docs/"CODE.json").read_bytes())
        must(lock==files(),"source changed after freeze")
        from importlib.util import find_spec
        source=Path(find_spec("sklearn").origin).parent/"datasets/data/digits.csv.gz"
    else:
        source="--synthetic"
    out.mkdir(mode=0o700)
    with TemporaryDirectory(dir=out) as folder:
        result,clocks=audit(repo,kit,source,out,Path(folder))
    save(out/"summary.json",result)
    save(out/"timing.json",clocks)
    print(json.dumps(dict(type=op,unique=result["source_unique"],digest=digest(result),
                          decision=result["decision"]),sort_keys=True))


if __name__=="__main__":
    main()
