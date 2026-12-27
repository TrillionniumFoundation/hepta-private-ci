"""Localize repeatability differences to parameter directions and selection steps."""
from collections import Counter
from statistics import median
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parent


def drift():
    direct=Counter()
    deltas=[]
    shift=[]
    changed=Counter()
    for family in ("transfer","quote","root"):
        def load(prefix):
            arr=list(map(json.loads,(ROOT/(prefix+family+".jsonl")).read_text().splitlines()))[2:]
            return {(r["mode"],r.get("seed")):r for r in arr}
        old=load("")
        new=load("fresh_")
        assert old.keys()==new.keys()
        for key,a in old.items():
            b=new[key]
            if "checks" in a:
                for i,((ga,fa),(gb,fb)) in enumerate(zip(a["checks"],b["checks"],strict=True)):
                    assert fa==fb
                    if ga!=gb:
                        direct[i]+=1
                    deltas.append(abs(ga-gb))
            else:
                if a["at"]!=b["at"]:
                    changed[a["at"],b["at"]]+=1
                shift.append([abs(x-y) for x,y in zip(a["dev_bpb"],b["dev_bpb"],strict=True)])
    assert len(deltas)==165 and direct=={0:15,10:13}
    assert len(shift)==92 and all(any(v) for v in shift)
    assert changed=={(2400,2100):6,(2100,2400):4}
    n=sum(x>0 for v in shift for x in v)
    assert n==685
    return dict(gradient=dict(direct),max_derivative=max(deltas),curves=len(shift),changed=n,
                first=median(v[0] for v in shift),last=median(v[-1] for v in shift),
                maximum=max(map(max,shift)))


if __name__=="__main__":
    assert __debug__
    print(drift())
