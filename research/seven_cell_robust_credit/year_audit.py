"""Retrospective assessment. Never supplies a replacement B or edits the locked decisions."""
import json
from math import log, sqrt
from pathlib import Path
import sys
import numpy as np
from sense_prepare import HERE,check,digest
from year_clock import read_past
from year_data import TOTAL,group
from year_fit import records

TEST = "508572e15a79803ab55a2349585f12938ec5707bb21fa321a57de9721dd8261c"


def breakdown(diff,g):
    out = {}
    for sign,name in [(1,"more"),(-1,"fewer")]:
        rows = g[diff==sign]
        raw = sign*int(rows.sum()+64*rows.size)
        charge = 64*sign*rows.size
        out[name] = dict(n=rows.size,gross=raw,fees=charge,net=raw-charge,
                         wins=int((sign*rows>0).sum()),losses=int((sign*rows<0).sum()))
    return out


def robustness(total):
    # Removing a series also removes its denominator share. The sign only depends on the sum.
    margin = int(total.sum())
    if margin==0:
        return dict(remove=0,prior=0,after=0)
    ordered = np.sort((1 if margin>0 else -1)*total)[::-1].clip(min=0)
    left = abs(margin)-np.r_[0,ordered.cumsum()]
    j = int(np.flatnonzero(left<=0)[0])
    check(j>0 and left[j-1]>0,"minimal")
    return dict(remove=j,prior=int(left[j-1]),after=int(left[j]))


def inspect(diff,g,margin):
    check(np.all(np.abs(diff)<=1),"actions")
    pair = g*diff
    x = pair.sum(axis=1)
    n,m = pair.shape
    check(int(x.sum())==margin,"margin")
    pos = x>0
    report = breakdown(diff,g)
    check(sum(item["net"] for item in report.values())==margin,"components")
    # Conditional on a fixed A. One-sided empirical Bernstein diagnostic for six potential
    # parents and three strata. No calendar transfer assumption is made here.
    L = log(36/0.05)
    span = 2176*m
    se = float(x.std(ddof=1)/sqrt(n))
    penalty = sqrt(2*L)*se+7*span*L/(3*(n-1))
    return dict(n=n,points=n*m,margin=margin,changed=int((diff!=0).sum()),parts=report,
                changes_by_step=(diff!=0).sum(axis=0).tolist(),margin_by_step=pair.sum(axis=0).tolist(),
                even_odd=[int(r.sum()) for r in (x[::2],x[1::2])],wins=int(pos.sum()),ties=int((x==0).sum()),
                losses=int((x<0).sum()),sensitivity=robustness(x),mean=margin/n,se=se,
                empirical_penalty=penalty,lower=margin/n-penalty,
                max_abs=int(np.abs(x).max()),sumsq=int(x@x))


def review(train,trial):
    check(digest(HERE/"year_test.json")==TEST,"no new C")
    c = json.loads((HERE/"year_test.json").read_bytes())
    check(c["ticket"]==digest(HERE/"year_validate.json"),"B")
    b = json.loads((HERE/"year_validate.json").read_bytes())
    check(b["actions"]==digest(train/"actions"),"B actions")
    data = json.loads((HERE/"year_data.json").read_bytes())
    check(data["files"]["past"]==digest(train/"past"),"past")
    gb = records(train/"B",data)[:,2].astype(np.int64).reshape(TOTAL,4)
    check(digest(trial/"cost")==c["scores"],"C gains")
    gc = np.fromfile(trial/"cost",dtype="<i8").reshape(5,TOTAL,3)[:,:,2].T
    ab = np.fromfile(train/"actions",dtype=np.uint8).reshape(TOTAL,4,-1).astype(np.int64)
    ac = []
    for t,f in enumerate(c["online"]["frames"]):
        file = trial/("order_"+str(t))
        check(digest(file)==f["actions"],"C orders")
        ac.append(np.fromfile(file,dtype=np.uint8).reshape(TOTAL,-1))
    ac = np.stack(ac,axis=1).astype(np.int64)
    layer = np.array([group(len(x)) for _,x,_ in read_past(train/"past")])
    results = []
    for rec,reference in zip(b["decisions"],c["layers"],strict=True):
        take = layer==rec["group"]
        x = rec["parent"]
        def difference(a,order):
            return a[take,:,order.index("dual")]-a[take,:,order.index(x)]
        db = difference(ab,b["order"])
        dc = difference(ac,c["online"]["order"])
        p = reference["policies"]
        y = inspect(db,gb[take],rec["margin"])
        z = inspect(dc,gc[take],p["dual"]["gain"]-p[x]["gain"])
        # Reselection and retuning are explicitly excluded.
        joint = (db*gb[take]).sum(axis=1)
        future = (dc*gc[take]).sum(axis=1)
        migration = [[int(((np.sign(joint)==a)&(np.sign(future)==k)).sum()) for k in [-1,0,1]] for a in [-1,0,1]]
        check(sum(map(sum,migration))==y["n"]==z["n"],"pairs")
        results.append(dict(group=rec["group"],parent=x,issued=rec["selected"],B=y,C=z,migration=migration,
                            new_changes=int((~db.any(axis=1)&dc.any(axis=1)).sum()),
                            new_net=int(future[~db.any(axis=1)].sum())))
    check(sum(v["C"]["margin"] for v in results if v["issued"]=="dual")==
          c["aggregate"]["policies"]["issued"]["gain"]-c["aggregate"]["policies"]["parent"]["gain"],"book")
    return dict(trial=TEST,code=digest(Path(__file__)),groups=results)


if __name__=="__main__":
    print(json.dumps(review(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
