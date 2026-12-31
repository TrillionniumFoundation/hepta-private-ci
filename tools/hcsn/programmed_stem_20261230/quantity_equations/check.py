"""Reproducible finite bit checks and whole-equation tests. Inputs are local synthetic witnesses."""
import argparse,json,sys
from pathlib import Path
from collections import Counter,defaultdict
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from equation_cell import EquationCell,NAMES
from equation_fields import sha
from fixtures import single,paths,cases
from audit_fields import projected,audit,corruption
from reference import closure,coupled

def digest(obj):return sha(json.dumps(obj,separators=(",",":"),sort_keys=True).encode())

def queries():
    for t in single():yield "single",*t
    yield from paths()

def run(h):
    totals=defaultdict(Counter)
    control=Counter()
    forward=defaultdict(Counter)
    records=[]
    traces=[]
    def solve(args,expected,why):
        before=deepcopy(args)
        answer=h.solve(*args)
        assert before==args
        assert (answer,h.last_status)==(expected,why),(args,answer,h.last_status,expected,why)
        records.append((answer,h.last_status))
        traces.append(digest(h.trace))
        control.update((r["phase"],r["key"]) for r in h.trace)
        if answer is not None:
            proofs=[r for r in h.trace if r["phase"]=="number" and r["status"]=="check"]
            assert sorted(r["index"] for r in proofs)==list(range(len(args[1])))
            assert h.dimensions[args[2]]==answer[1]
        else:assert not h.dimensions
    for name,args,expected,why in queries():
        solve(args,expected,why)
        assert closure(*args)==(expected,why)
        totals[name][why]+=1
        a,s=closure(*args,forward=True)
        forward[name]["same" if (a,s)==(expected,why) else "paused" if a is None else "wrong"]+=1
    manual={}
    stronger={}
    details={}
    for name,(args,expected,why) in cases().items():
        solve(args,expected,why)
        manual[name]=dict(status=why,answer=expected)
        if name in ("same_blank","cycle_wait"):stronger[name]=coupled(*args)
        if name in ("zero_identity","two_paths","disagree","negative_ratio","cycle_wait"):
            details[name]=list(h.trace)
    assert stronger=={"same_blank":"3","cycle_wait":"7"}
    coverage={k:len({i for p,i in control if p==k}) for k in ("number","unit")}
    coverage["either"]=len({i for p,i in control})
    return dict(direct_equal=sum(sum(t.values()) for t in totals.values()),solved=totals,
                forward=forward,residual=manual,coupled=stronger,examples=details,distinct_keys=coverage,
                record_sha=digest(records),trace_sha=digest(traces),stats=h.stats())

def main():
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("--target-only",action="store_true")
    a=p.parse_args()
    work=a.work.resolve()
    out={"schema":"quantity-equations-v1","mapping":NAMES,"binding":corruption(),"runs":[]}
    for tag in (("logic",) if a.target_only else ("logic","05","10")):
        ctrl,units,source=(None,None,{"tier":"logic"}) if tag=="logic" else projected(work,tag)
        checkpoint=None if tag!="10" else work/"tiers/1B"
        with EquationCell(work/"deps",ctrl,units,checkpoint) as h:
            finite=audit(h._field,h._q._units)
            result=run(h)
            if tag=="logic":
                out["finite"]=finite
                out["graph"]=result
            else:
                assert finite==out["finite"] and result==out["graph"]
            out["runs"].append(dict(input=source,identity=h.identity,answers=result["record_sha"],
                                    traces=result["trace_sha"]))
        try:h.solve({},[],0)
        except RuntimeError:pass
        else:raise AssertionError("closed solver")
    print(json.dumps(out,indent=1,sort_keys=True))

if __name__=="__main__":main()
