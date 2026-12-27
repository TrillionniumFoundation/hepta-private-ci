"""Retrospective matched support gates on fixed fourth-batch and earlier readouts."""
from pathlib import Path
import json
import sys
import numpy as np
import protected_fourth as f
import stream_control as sc
p,m,check = f.p,f.m,f.check


def gated(parent,pred,allowed):
    return np.where(allowed[parent]&allowed[pred],pred,parent)


def counts(choices,truth,keep,allow):
    parent = choices["parent"]
    fresh = (np.arange(len(parent))%10>=4)&keep
    seen = ~fresh&keep
    parent_hit = (parent==truth)&fresh
    summary = {}
    for k,y in choices.items():
        z = gated(parent,y,allow)
        ok = (z==truth)&fresh
        outside = ~allow[truth]
        check(np.array_equal((z==truth)[outside],(parent==truth)[outside]))
        summary[k] = [int(ok.sum()),int(((z==truth)&seen).sum()),int((ok&~parent_hit).sum()),
                      int((parent_hit&~ok).sum()),int(((y!=z)&fresh).sum())]
    return summary


def run(base,supp,more,fourth):
    x,y,old,prior,panels = p.setup(base,supp,more)
    first = p.r.t.inputs(base,supp)["massive_panel"]
    q4,info = f.read_panel(first,more,fourth)
    panels["f"] = (q4,np.repeat([j for _,j in info["selection"]],10),np.tile(np.arange(10),f.N))
    q = np.vstack([old,*[v[0] for v in panels.values()]])
    acts,detail = f.predict(x,y,old,prior,q)
    allow = np.zeros(60,bool)
    allow[y] = True
    check(detail["kept"] and detail["match"])
    base_old = acts["parent"][:len(old)]
    changes = {}
    for k,h in acts.items():
        a = h[:len(old)]
        changes[k] = [int((a!=base_old).sum()),int((gated(base_old,a,allow)!=base_old).sum())]
    check(changes["solve"]==changes["bp"]==[0,0])
    pin = json.loads((m.HOME/"protected.json").read_bytes())["scores"]
    fourth_pin = json.loads((m.HOME/"protected_fourth.json").read_bytes())
    pin["f"] = fourth_pin["all"]["rows"]
    offset = len(old)
    rows,groups = {},[]
    for name,(u,t,lang) in panels.items():
        check(np.array_equal(lang,np.tile(np.arange(10),len(u)//10)))
        selected = {k:a[offset:offset+len(u)] for k,a in acts.items()}
        offset += len(u)
        for k,a in selected.items():
            check(np.bincount(lang[a==t],minlength=10).tolist()==pin[name][k]["lang"])
        if name=="f":
            check(m.digest({k:a.tolist() for k,a in selected.items()})==fourth_pin["sha256"])
            no_match = counts(selected,t,np.array([i=="0" for i in info["normalized"]]),allow)
        rows[name] = counts(selected,t,np.ones(len(u),bool),allow)
        right = lambda k: (gated(selected["parent"],selected[k],allow)==t).astype(int)
        diff = (right("solve")-right("B16")).reshape(-1,10)[:,4:]
        groups.extend(diff.sum(axis=1).tolist())
    check(offset==len(q))
    check(rows["f"]["B16"][:2]==[595,447] and no_match["B16"][0]==585)
    check(rows["f"]["linear"][:2]==[568,444] and no_match["linear"][0]==557)
    total = {k:np.sum([row[k] for row in rows.values()],axis=0).tolist() for k in acts}
    paired = sc.resilience(groups)
    check(total["solve"]==total["bp"] and paired["net"]==total["solve"][0]-total["B16"][0])
    return dict(support_size=int(allow.sum()),old_changes_before_after=changes,
                order=["fresh","seen","rescue","break","fresh_reversions"],by_panel=rows,
                fourth_no_prior_match=no_match,total=total,solve_vs_B16=paired,
                retrospective=True,production=False)


if __name__=="__main__":
    print(m.encode(run(*map(Path,sys.argv[1:]))).decode())
