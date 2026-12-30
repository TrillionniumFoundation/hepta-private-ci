"""Conditional action disagreements and response changes on the already inspected panels."""
from pathlib import Path
import json,sys
import numpy as np
from . import alarm_cell as c, alarm_eval as a, massive_cell as m
from .scale_replay import require


def four(x):
    return np.select([x==v for v in c.INDEX],[0,1,2],default=3)


def compare(y,x,v):
    t=np.bincount(four(y)*16+four(x)*4+four(v),minlength=64).reshape(4,4,4)
    def score(q):
        return np.where(q<0,0,np.where(q==y,1,-6))
    diff=score(v)-score(x)
    return dict(tensor=t.tolist(),delta=int(diff.sum()),changed=int((x!=v).sum()),
            histogram={str(z):int((diff==z).sum()) for z in (-7,-6,-1,0,1,6,7)})


def run(root):
    old=json.loads((m.HERE/"alarm_results.json").read_bytes())
    cfg=json.loads((m.HERE/"bind_plan.json").read_bytes())["settings"]
    w=m.content()[1]
    result={}
    for k in a.PANELS:
        lang,text,raw,_=a.read(root,k)
        out,seal=a.predict(lang,text,cfg,w,json.loads((m.HERE/"alarm_physical.json").read_bytes()))
        require(seal==old["panels"][k]["seals"],"prediction changed")
        y,sub,roots=a.gold(raw)
        rule,model=out["rules"],out["guard_main"]
        merged=np.where(rule>=0,rule,model)
        agreement=np.where(rule==model,rule,-1)
        t=compare(y,rule,model)
        traced=np.array(t["tensor"])
        require(np.array_equal(traced.sum(axis=2),old["panels"][k]["all"]["scores"]["rules"]["table"])
            and np.array_equal(traced.sum(axis=1),old["panels"][k]["all"]["scores"]["guard_main"]["table"]),"trace")
        byroot={}
        for name in ("CREATE_ALARM","GET_ALARM","DELETE_ALARM","SILENCE_ALARM","SNOOZE_ALARM","UPDATE_ALARM","UNSUPPORTED_ALARM"):
            use=np.array([r[1].strip().startswith("[IN:"+name+" ") or r[1].strip()=="[IN:"+name+"]" for r in raw])
            if name not in roots:
                continue
            if int(use.sum())!=roots[name]:
                import re
                use=np.array([re.match(r"^\s*\[\s*IN:([A-Za-z0-9_]+)",r[1]).group(1).upper()==name for r in raw])
            require(int(use.sum())==roots[name],"bad split")
            byroot[name]={n:np.bincount(four(z[use]),minlength=4).tolist() for n,z in
                          (("rule",rule),("model",model))}
        result[k]=dict(**t,roots=byroot,consensus=a.outcome(y,sub,agreement),fallback=a.outcome(y,sub,merged))
    return result


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True))
