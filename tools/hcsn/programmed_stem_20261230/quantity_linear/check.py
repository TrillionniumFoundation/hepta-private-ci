"""Check prior preservation, exact inversion, algebraic failures and final-graph rejection."""
from pathlib import Path
from collections import Counter,defaultdict
from copy import deepcopy
from hashlib import sha256
import argparse,json,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from linear_cell import G,LinearCell
from synthetic import family,edge_cases
from independent import scalar
from audit_fields import projected
from fixtures import single,paths,cases

def sha(data):return sha256(data).hexdigest()
def digest(obj):return sha(json.dumps(obj,separators=(",",":"),sort_keys=True).encode())

def prior(h):
    raw=(G/"RESULTS.json").read_bytes()
    assert sha(raw)=="1605929067eedd426cf73ced2b52281d5107d6087f340451f685ddbb16e3bf36"
    samples=[*single()]+[t[1:] for t in paths()]+list(cases().values())
    base=[]
    result=[]
    for args,old,reason in samples:
        got=h.solve(*args)
        state=h.trace[0]["status"]
        base.append((got if state=="ok" else None,state))
        assert base[-1]==(old,reason)
        if old is not None:assert h.path=="direct" and got==old
        result.append((got,h.last_status))
    pin=digest(base)
    assert pin==json.loads(raw)["graph"]["record_sha"]
    fixed=[]
    for name,(args,old,reason) in cases().items():
        got=h.solve(*args)
        if got is not None and old is None:fixed.append((name,got))
    assert fixed==[("cycle_wait",("7",(0,)*6)),("same_blank",("3",(0,)*6))]
    return dict(graphs=len(samples),direct_sha=pin,old_ok=sum(t is not None for t,_ in base),
        retained=sum(t is not None and t==g for (t,_),(g,_) in zip(base,result)),
        now_ok=sum(g is not None for g,_ in result),now_sha=digest(result),improved=fixed)

def examples(h):
    rows=[]
    initial=Counter()
    totals=defaultdict(Counter)
    checks=0
    checked_facts=0
    pending=Counter()
    counts=Counter()
    for label,args,reference,status in family():
        c=deepcopy(args)
        scalar_ref=scalar(*args)
        assert scalar_ref==(None if reference is None else reference[0],status)
        answer=h.solve(*args)
        assert c==args and (answer,h.last_status)==(reference,status)
        initial[h.trace[0]["status"]]+=1
        assert h.path=="linear"
        totals[label][status]+=1
        if status=="ok":
            assert h.trace[-1]==dict(phase="verify",status="ok",checked=len(args[1]))
            checks+=1
            checked_facts+=len(args[1])
        if status=="undefined":assert h.trace[-1]["phase"]=="verify"
        pending[label]+=h.ops
        counts[label]+=1
        rows.append([answer,h.last_status,h.rank,h.ops,h.trace])
    return dict(graphs=len(rows),oracle_agreements=len(rows),final_accepted=checks,
        accepted_facts=checked_facts,direct=initial,groups=dict(totals),row_operations=pending,
        samples=counts,trace_sha=digest(rows))

def edges(h):
    report={}
    for name,(args,expected,status) in edge_cases().items():
        answer=h.solve(*args)
        assert (answer,h.last_status)==(expected,status),(name,answer,h.last_status)
        report[name]=dict(answer=answer,reason=status,path=h.path,rank=h.rank,operations=h.ops)
        if name in ("coupled","crossed_zero","exponent","rank_target_known"):
            report[name]["trace"]=h.trace
    return report

def faults(h):
    args,expected,_=edge_cases()["coupled"]
    saved=h._eliminate
    failures=[]
    for bad in ("value","unit"):
        def corrupt(*a):
            candidate=saved(*a)
            s,d=candidate[0]
            candidate[0]=("8",d) if bad=="value" else (s,(0,)*6)
            return candidate
        try:
            h._eliminate=corrupt
            assert h.solve(*args) is None and h.trace[-1]["phase"]=="verify"
            failures.append(h.last_status)
        finally:del h._eliminate
    assert failures==["conflict","unit_mismatch"]
    assert h.solve(*args)==expected
    return dict(reasons=failures,restored=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    a=p.parse_args()
    w=a.work.resolve()
    out={"schema":"quantity-linear-v1","machines":[]}
    for t in ("05","10"):
        c,u,info=projected(w,t)
        with LinearCell(w/"deps",c,u,checkpoint=w/"tiers/1B" if t=="10" else None) as h:
            data=dict(previous=prior(h),systems=examples(h),boundary=edges(h),faults=faults(h),stats=h.stats())
            if t=="05":out["report"]=data
            else:assert out["report"]==data
            out["machines"].append(dict(inputs=info,identity=h.identity,replay=digest(data)))
        try:h.solve({},[],0)
        except RuntimeError:pass
        else:raise AssertionError("closed")
    print(json.dumps(out,sort_keys=True,indent=1))

if __name__=="__main__":main()
