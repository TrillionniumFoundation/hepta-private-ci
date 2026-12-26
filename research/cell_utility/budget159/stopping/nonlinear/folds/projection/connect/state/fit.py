"""Train three-source context heads without scoring the held-out rows."""
import sys
import json
from pathlib import Path
import numpy as np
from couple import stats,solve,predict,aggregate,need
from visible import bounded,BLOCK

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from learn import bp,memory,assignment,bytes_sent,fingerprint,sha,tick,write
from trial import load_data,verified

ARMS = ("old","no_reply","shared","independent","main","separate","bp")
PINS = ("PLAN.md","couple.py","visible.py","fit.py","score.py","../learn.py","../circuit.py",
        "../../../train.py","../../../../inputs.json")


def panel(root,domain):
    from prefix import WIDTHS
    t = tick()
    raw,n,_ = load_data(root,domain)
    p = raw.subset(raw.success)
    bits = p.x[:,1:1+sum(WIDTHS)]
    ref = np.column_stack((p.source,p.group,p.trial))
    group = np.unique(ref,axis=0,return_inverse=True)[1].ravel()
    old = memory(bits,ref)
    r = bits[:,sum(WIDTHS[:2]):sum(WIDTHS[:2])+2]
    need(np.all(r.sum(axis=1)==1))
    role = r[:,1]
    old_end = tick()
    extra = bounded(root,domain,p,bits)
    x = np.column_stack((old,extra))
    need(x.shape==(len(p.y),425))
    return p,n,x,role,group,dict(original=(old_end-t).tolist(),memory=(tick()-old_end).tolist())


def select(x,name):
    if name=="old":
        return x[:,:218]
    if name=="no_reply":
        return x[:,:-BLOCK]
    return x


def train_head(x,role,y,src,name):
    t = tick()
    need(set(src)=={0,1,2})
    parts = [stats(x[src==i],role[src==i],y[src==i]) for i in range(3)]
    g,r = aggregate(parts)
    merged = tick()
    mode = name if name in ("shared","independent") else "coupled"
    if name=="separate":
        w = np.mean([solve(a,b,mode) for a,b in parts],axis=0)
    else:
        w = solve(g,r,mode)
    end = tick()
    timing = dict(combine=(merged-t).tolist(),solve=(end-merged).tolist(),training=(end-t).tolist())
    rec = dict(digest=fingerprint(w),width=x.shape[1],bytes=2*bytes_sent(x.shape[1],y.shape[1]))
    if name=="main":
        explicit = solve(g,r,"explicit")
        rec["error"] = float(np.max(np.abs(explicit-w)))
        need(rec["error"]<1.e-8)
        rec["minus"] = []
        for i,(a,b) in enumerate(parts):
            m = src!=i
            c,d = stats(x[m],role[m],y[m])
            need(np.array_equal(g-a,c) and np.array_equal(r-b,d))
            rec["minus"].append(fingerprint(solve(c,d,mode)))
        timing["audit"] = (tick()-end).tolist()
    return w,rec,timing


def run(root,reverse):
    verified(root)
    from prefix import DOMAINS
    report = dict(pins={k:sha(HERE/k) for k in PINS})
    clock,held = {},{}
    for domain in DOMAINS:
        p,n,x,role,groups,common = panel(root,domain)
        y = np.eye(p.actions)[p.y]
        report[domain] = dict(input=fingerprint(x),role=fingerprint(role),folds=[])
        clock[domain] = dict(common=common,folds=[])
        fits = []
        for i in range(5):
            phase = assignment(n,i)[p.group]
            tr,dev = [(phase==j)&(p.source<3) for j in (0,1)]
            train,src = x[tr],p.source[tr]
            items,records,times = {},{},{}
            for arm in ARMS[::-1] if (i+int(reverse))%2 else ARMS:
                if arm=="bp":
                    result = bp(train.astype(float),y[tr],src,(x[dev].astype(float),p.y[dev]))
                else:
                    result = train_head(select(train,arm),role[tr],y[tr],src,arm)
                items[arm],records[arm],times[arm] = result
            report[domain]["folds"].append(records)
            clock[domain]["folds"].append(times)
            if reverse:
                fits.append((phase==2,items))
            print(domain,i,records["main"]["error"],records["bp"]["chosen"],flush=True)
        if reverse:
            held[domain] = (p,x,role,groups,fits)
    return report,clock,held


if __name__=="__main__":
    root = Path(sys.argv[1]).resolve()
    doc,clock,_ = run(root,False)
    write(root/"state30.json",doc)
    write(root/"state30_time.json",clock)
