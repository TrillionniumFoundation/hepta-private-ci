"""Reconcile mainline hinge certificates, step size effects and source observation bounds."""
from fractions import Fraction as F
from itertools import product
import json
import sys
from .changes1115 import changes,need,HERE


def hinge(doc):
    need(doc["source_sha256"]=="94a54808d6969ad5ac5ecffa1322bb3690dccd516ba5b5d667d5c885e6067cb7")
    b = [F(1,2),F(-1,4),F(1)]
    w = [F(1,4),F(1,2),F(1,4)]
    lam = F(1,8)
    def primal(x,y):
        v = [x,y,x-y]
        return (lam*(x*x+y*y)+sum(m*max(F(0),t-u)**2 for m,t,u in zip(w,b,v,strict=True)))/2
    def dual(p,q,r,s):
        base = sum(t*z-z*z/(2*m) for t,z,m in zip(b,(p,q,r),w,strict=True))
        return base-F(s,2)-((p+r)**2+(q-r)**2)/(2*(lam+s))
    high = [primal(F(i,2),F(j,2)) for i,j in product(range(-2,3),repeat=2) if i*i+j*j<=4]
    low = [dual(p,q,r,s) for p,q,r in product((0,F(1,4),F(1,2),1),repeat=3)
           for s in (0,F(1,4),1,4)]
    need(len(low)*len(high)==doc["exhaustive_primal_dual_pairs"]==3328)
    x,y = F(15,31),F(-9,31)
    p,q,r = F(1,248),F(5,248),F(14,248)
    f = primal(x,y)
    need(x*x+y*y<1 and f==dual(p,q,r,0) and max(low)<=f<=min(high))
    return dict(lower_grid=str(max(low)),upper_grid=str(min(high)),optimum=str(f),
                optimum_parameters=list(map(str,(x,y))),multipliers=list(map(str,(p,q,r))))


def recursive(rec):
    need(rec["source_sha256"]=="7233dac2fe4906c30c9bead8d60845a1911d4da3e2f7cadc2704d824ef8d936e")
    data = rec["finite_euler"]
    # Effective coefficients for independent axes on (1,0),(-1,0),(0,2),(0,-2).
    count = 0
    for r in data["two_driver_nonstandard_scale_cases"]:
        x,y = map(F,r["bz"])
        z = F(r["ay"])
        weights = [(1+(z+t)/4)/4 for t in (2*x,-2*x,y,-y)]
        need(weights==list(map(F,r["coefficients"])))
        count += sum(sum(u*v for u,v in zip(weights,q,strict=True))>=0
                     for q in product((0,1,0),repeat=4))
    need(count==729)
    out = {}
    for j,step in [("nonmonotone_counterexample",1),("shorter_step_example",F(1,4))]:
        a = data[j]
        need(step*step==F(a["covariance"])==F(a["dt"]))
        pair = (F(1,2)-step,F(1,2)+step)
        need(pair==tuple(map(F,a["effective_weights"])) and pair[0]==F(a["candidate_root"]))
        out[j] = str(pair[0])
    return dict(**out,ordered=count,largest_ordered_step="1/4")


def pooled(doc,receipt):
    need(not any(receipt[t] for t in ("settlement","consumer")))
    sizes = list(map(sum,zip(*doc["sizes"],strict=True)))
    need(sizes==[1136,63,850,645])
    joined = {}
    for name,r in doc["views"].items():
        a,b = sizes[2:]
        n = choices = active = better = 0
        for count,group in r["effects"]:
            maxima = tuple(max(sum(d[j] for d in alt) for alt in group) for j in (1,2))
            # Check existence of a common maximizer that loses no owner on either metric.
            need(any(all(min(h,f)>=0 and 0<=i<144 for i,h,f in alt)
                     and tuple(sum(d[j] for d in alt) for j in (1,2))==maxima for alt in group))
            n += count
            active += count*(len(group)>1)
            choices += len(group)*count
            better += count*(sum(maxima)>0)
            a += count*maxima[0]
            b += count*maxima[1]
        row = dict(states=n,scores=choices,active=active,improvable=better,instance=a,instance_full=b)
        need(row==receipt["joint"][name])
        need(all(r["stats"][k]==v for k,v in row.items() if k!="improvable"))
        joined[name] = row
    return joined


def prefill(doc):
    groups = doc["generic_runs"]
    need(len(groups)==8 and not any(doc[k] for k in ("gradients","training_runs","production_changes")))
    traces = []
    for group in groups:
        rows = group["runs"]
        need(len(rows)==5 and all(r["generated_ids"]==rows[0]["generated_ids"] and
             r["task_check"]==rows[0]["task_check"] for r in rows))
        traces.append([r["trace"] for r in rows])
    def stat(k,fn):
        return [fn(row[k] for row in column) for column in zip(*traces,strict=True)]
    return dict(generated_runs=40,calls=stat("forward_calls",sum),
                peak_score_bytes=stat("max_score_bytes",max))


def main(hepta,chain):
    refs = json.loads((HERE/"changes1338_refs.json").read_bytes())
    h,data = changes(hepta,refs["hepta"],"224b2952")
    c,public = changes(chain,refs["chain"],"bcd4f925")
    def one(k,name):
        table = data if k in h else public
        value, = [v for (key,p),v in table.items() if key==k and p.endswith("/"+name+".json")]
        return value
    key = "6a14dd1c"
    return dict(hepta=h,chain=c,hinge=hinge(one(key,"HINGE_DUAL_QUALIFICATION")),
                steps=recursive(one(key,"RECURSIVE_NDU_QUALIFICATION")),
                decoding=prefill(one(key,"RESULT.public")),
                attainability=pooled(one("d99883e0","observation_effects"),one("ac969d9f","observation")))


if __name__=="__main__":
    print(json.dumps(main(*sys.argv[1:]),sort_keys=True,indent=2))
