"""Compare atomic and fixed reductions, including direct byte comparisons on the host."""
from fractions import Fraction as Q
import json
import io
import csv
import sys
from sequence.repeat_run import SCHEDULE,build
from sequence.panel_check import D,START,TASKS,check


def report():
    rows=list(map(lambda x:json.loads(x,parse_float=Q),(D/"repeat.jsonl").read_text().splitlines()))
    parts=[]
    for r in rows:
        if "older_files" in r:
            parts.append([])
        parts[-1].append(r)
    assert len(parts)==6
    out=io.StringIO()
    wr=csv.writer(out,lineterminator="\n")
    wr.writerow("task,method,mode,seed,changed_words,max_error,at_a,at_b,changed_dev,changed_scores,test_a,test_b,ms_a,ms_b".split(","))
    baseline={}
    for (task,method),(meta,job,*rr) in zip(SCHEDULE,parts,strict=True):
        modes=next(s[2] for s in TASKS if s[0]==task)
        base,device,*old=list(map(json.loads,(D/("panel_"+task+".jsonl")).read_text().splitlines()))
        assert meta["source"]==build(task,method)[2]
        assert dict(meta,source=base["source"])==base and job==dict(device,steps=800)
        sizes={r["mode"]:r["bytes"] for r in old if "seed" in r}
        assert len(rr)==2*(2*len(modes)-int(task=="transfer"))
        m=len(rr)//2
        arms=[check(g,job,task,meta["data"],modes,[START[task]],800,sizes) for g in [rr[:m],rr[m:]]]
        grads=[r for r in rr if "checks" in r]
        if method=="atomic":
            baseline[task]=grads
        else:
            n=len(grads)//2
            assert grads[:n]==grads[n:]
            for orig,ordered in zip(baseline[task],grads,strict=True):
                assert orig["mode"]==ordered["mode"]
                for (x,f),(y,g) in zip(orig["checks"],ordered["checks"],strict=True):
                    assert f==g and abs(x-y)<Q("3.48e-10")
        for mode in modes:
            a,b=[q[mode][0] for q in arms]
            assert a["trial"]==0 and b["trial"]==1 and a["changed_words"]==a["max_error"]==0
            assert 0<=b["changed_words"]<=job["parameters"]
            cd=sum(x!=y for x,y in zip(a["dev_bpb"],b["dev_bpb"],strict=True))
            cs=sum(x!=y for x,y in zip(a["files"],b["files"],strict=True))
            assert (b["changed_words"]==0)==(a["best_fnv"]==b["best_fnv"])
            if method=="fixed":
                assert cd==cs==b["changed_words"]==0
            if b["changed_words"]==0:
                assert cs==b["max_error"]==0
            wr.writerow([task,method,mode,START[task],b["changed_words"],float(b["max_error"]),
                         a["at"],b["at"],cd,cs,float(a["test_bpb"]),float(b["test_bpb"]),
                         float(a["ms"]),float(b["ms"])])
    return out.getvalue()


if __name__=="__main__":
    assert __debug__
    result=report()
    name=D/"repeat.csv"
    if "--write" in sys.argv:
        name.write_text(result)
    assert name.read_text()==result and len(result.splitlines())==33
    print("Checked 64 fits, 32 checkpoint comparisons, 660 gradient directions including four controls.")
