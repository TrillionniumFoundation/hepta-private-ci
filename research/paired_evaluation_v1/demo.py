"""Deterministic toy data only. Uses a simulated clock and no network."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from trial import Ledger, REQUIRED, digest

def sample(g=1,n=12,k=2):
    token=lambda x:digest([g,x])[:16]
    roles=sorted(REQUIRED)+["candidate"]*k
    now=1000*g
    p=dict(schema="paired-v1",study=digest("synthetic")[:16],horizon=4,generation=g,
           hepta=digest("toy HP")[:40],chain=digest("toy CH")[:40],
           metric_sha=digest("toy metric"),environment_sha=digest("toy runtime"),
           evaluator_sha=digest("toy evaluator"),
           policy=dict(cost_price=2,cluster_budget=10,total_budget=10*n,
                       retention_floor_bps=9500,margin=5,minimum_mean=5,max_drop=25),
           slots={token(["slot",i]):dict(role=role,artifact_sha=digest(["toy version",g,i]))
                  for i,role in enumerate(roles)},
           clusters=[dict(id=token(["cluster",i]),source_sha=digest(["toy source",g,i]),
                          task_sha=digest(["toy pack",g,i]),opens=now+10,due=now+20) for i in range(n)])
    return p

def receipts(plan,pin):
    book={k:plan[k] for k in ("metric_sha","environment_sha","evaluator_sha")}
    book.update(pin=pin,rows=[])
    for c in plan["clusters"]:
        for slot,m in plan["slots"].items():
            q=dict(parent=65,best_expert=70,simple_merge=68,low_cost=67,candidate=90)
            book["rows"].append(dict(cluster=c["id"],slot=slot,task_sha=c["task_sha"],loaded_sha=m["artifact_sha"],
                started_at=c["opens"],finished_at=c["opens"]+1,ack_at=c["opens"]+2,
                receipt_sha=digest(["toy receipt",slot,c["id"]]),status="ok",
                quality=q[m["role"]],costs=dict(training=1,transfer=1,inference=1,evaluation=1),retention_bps=9700))
    return book

def build(path):
    clock=[1000]
    db=Ledger(path,lambda:clock[0])
    plan=sample()
    masked=db.register(plan)
    pin=masked["pin"]
    book=receipts(plan,pin)
    arm=sorted(s for s,v in plan["slots"].items() if v["role"]=="candidate")[-1]
    r=[r for r in book["rows"] if r["slot"]==arm]
    r[0]["retention_bps"]=9200
    r[1]["costs"]["transfer"]=10
    r[2]["quality"]=75
    r[3]["ack_at"]=None
    r[4]["ack_at"]=1021
    book["rows"].remove(r[5])
    clock[0]=1030
    report=db.close(pin,book)
    db.db.close()
    db=Ledger(path,lambda:clock[0])
    if db.replay(pin)!=report:
        raise RuntimeError("replay")
    db.db.close()
    return dict(plan=plan,masked=masked,book=book,report=report)

if __name__=="__main__":
    import argparse
    args=argparse.ArgumentParser()
    args.add_argument("--write",type=Path)
    ns=args.parse_args()
    with TemporaryDirectory() as t:
        runs=build(Path(t)/"trial.db")
    if ns.write:
        ns.write.mkdir(exist_ok=True)
        for name,data in runs.items():
            (ns.write/(name+".json")).write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    else:
        for name,data in runs.items():
            if json.loads((Path(__file__).parent/"toy"/(name+".json")).read_text())!=data:
                raise SystemExit("fixture mismatch "+name)
    for arm,info in runs["report"]["by_candidate"].items():
        print(arm, {k:info[k] for k in ("wins","returned","timely","iid_lower_bps","screen_pass")})
