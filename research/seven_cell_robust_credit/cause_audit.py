"""Recompute two new nested controls and check all older issued controls unchanged."""
import json
from pathlib import Path
import sys

from branch_menu import Policy
from branching import Program as Branch
from cause_sources import MODE,PLAN,WARM,fixed,records
from overlap import GRID,Overlap,Program,Q
from prune_study import events
from sense_prepare import HERE,check,digest
from station_data import START
from traffic_judge import observations,specialists
from traffic_policy import WIRE
from transfer_judge import Evidence,REFERENCES,row_score
from transfer_policy import DETAIL
from transfer_tree import Account

PRIMARY = ("parent","leader_budget","wide","root")
OTHER = ("motion","retain_minus_simple")


def assign(product,threshold):
    # Only the threshold changes from the earlier independent integer replay.
    v = Evidence(product)
    v.obj = Overlap(product,threshold)
    return v


def direction(totals,m,prior,span,split):
    def gap(g):
        sums = totals.copy()
        if prior is not None:
            sums[prior] += g
        if not split:
            return sum(sums)
        rest = sum(max(0,x) for i,x in enumerate(sums) if i!=m)-1088
        return max(sum(sums),sums[m]+rest)-max(0,rest)
    lo,hi = sorted((gap(-64-span),gap(-64+span)))
    skip = max(0,hi+960)-max(0,hi)
    buy = 1088+max(0,lo-1088)-max(0,lo)
    return int(buy<skip)


def lesson(engine,tests,x,meta,item,file,train,record):
    details = list(DETAIL.iter_unpack(file.with_suffix(".choices").read_bytes()))
    original = list(WIRE.iter_unpack(file.read_bytes()))
    states,_ = observations(x)
    wide = specialists(states,train)[:,8].tolist()
    cut = 2*len(x)//5
    p = {"root":Policy(engine,(),1088),"motion":Policy(engine,(1,),1088)}
    ref = {k:Account() for k in p}
    history = [0]*4
    pending = None
    position = 0
    score = {k:0 for k in ("parent","leader_budget","wide","move_first","keep",*p)}
    for (state,b),span,g,keep in events(meta,x,item,file):
        m,v,u = state
        local = v,m,u
        if span is None:
            for learner in p.values():
                learner.seed(local,g)
            history[m] += g
            continue
        i = cut-START+position
        raw = original[i]
        check(raw[2]==b and details[i][0]==span,"barrier")
        vals = dict(move_first=details[i][11],keep=keep,parent=b,wide=wide[i],leader_budget=raw[5])
        for name,agent in p.items():
            demand = direction(history,m,None if pending is None else pending[0],span,name=="motion")
            actual,want,_ = agent.propose(local,b,span)
            got = ref[name].settle(demand,b,g)
            check((actual["risk"],want["risk"])==(got,demand),"two independent controls")
            vals[name] = got
        if pending:
            j,last = pending
            history[j] += last
            for agent in p.values():
                agent.settle(last)
        pending = m,g
        for k,z in vals.items():
            score[k] += z*g
        for k in (*PRIMARY,"motion"):
            tests[k].add(g*(vals["move_first"]-vals[k]))
        tests["retain_minus_simple"].add(g*(keep-vals["move_first"]))
        position += 1
    check(position==record["n"],"length")
    for k,agent in p.items():
        agent.settle(pending[1])
        result = agent.finish()
        check(result["risk"]==score[k] and result["risk_vetoes"]==ref[k].blocks,"totals")
        record["scores"][k] = dict(net=ref[k].net,buys=ref[k].count,changed=ref[k].changed,
                                   low=ref[k].worst,blocked=ref[k].blocks)
    check(all(record["scores"][k]["net"]==v for k,v in score.items()),"matched")


def run(mode,repo,train,folder,source,maker,product):
    book = json.loads(source.read_bytes())
    check(book["mode"]==mode and book["code"]==fixed() and book["plan"]==PLAN,"pinned")
    earlier = {k:Evidence(product) for k in REFERENCES}
    tests = {k:assign(product,200 if k in PRIMARY else 400) for k in PRIMARY+OTHER}
    rows = []
    for i,((meta,x),item) in enumerate(zip(records(mode,repo),book["rows"],strict=True)):
        file = folder/str(i)
        record = row_score(meta,x,item,file,train,earlier)
        lesson(maker,tests,x,meta,item,file,train,record)
        rows.append(record)
    evidence = {k:v.audit() for k,v in tests.items()}
    for v in earlier.values():
        v.audit()
    sums = {k:sum(r["scores"][k]["net"] for r in rows) for k in rows[0]["scores"]}
    def delta(r,k):
        scores = r["scores"]
        if k=="retain_minus_simple":
            return scores["keep"]["net"]-scores["move_first"]["net"]
        return scores["move_first"]["net"]-scores[k]["net"]
    wins = {k:sum(delta(row,k)>0 for row in rows) for k in tests}
    check(all(v["net"]==sum(delta(r,k) for r in rows) for k,v in evidence.items()),"difference")
    result = {k:v["net"]>0 and v["passed"] for k,v in evidence.items()}
    active = all(result[k] for k in PRIMARY) and wins["parent"]>=4
    if mode==WARM:
        old = json.loads((HERE/"transfer_judge_realTraffic.json").read_bytes())
        check(all(sums[k]==v["net"] for k,v in old["totals"].items()),"stable")
        manual = json.loads((HERE/"branch_realTraffic.json").read_bytes())
        check(all(sums[k]==manual["totals"][k]["risk"] for k in ("root","motion","move_first")),"past")
    return dict(mode=mode,n=sum(r["n"] for r in rows),series=rows,totals=sums,wins=wins,
                frozen=digest(source),plan=PLAN,denominator=GRID*len(Q),evidence=evidence,checks=result,
                eligible=active if mode==MODE else None,
                alternatives={k:result[k] and active for k in OTHER} if mode==MODE else None)


if __name__=="__main__":
    maker,product = Branch(Path(sys.argv[6])),Program(Path(sys.argv[7]))
    try:
        result = run(sys.argv[1],*map(Path,sys.argv[2:6]),maker,product)
        print(json.dumps(result,sort_keys=True,indent=2))
    finally:
        maker.close()
        product.close()
