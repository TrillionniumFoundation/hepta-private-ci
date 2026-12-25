"""Exact, retrospective lower bounds for selecting a common two-horizon forecast."""
from fractions import Fraction as F
from itertools import combinations
import json
from pathlib import Path
import sys

from event_fit import Q,Targets,ident
from menu_fit import FRESH,load,register
from offspring_core import INPUTS,data,update
from offspring_free import possible
from offspring_rules import load_table
from replay import HERE,read,digest,same
from write_adjoint import forecast


def turn(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def chain(points):
    out=[]
    for p in points:
        while len(out)>=2 and turn(out[-2],out[-1],p)<=0:
            out.pop()
        out.append(p)
    return out


def distance(points):
    # Points are displacements from the true joint target. The nearest
    # point p to zero in a closed convex hull has p dot v >= p dot p.
    pts=sorted(set(points))
    if len(pts)==1:
        x,y=pts[0]
        return F(x*x+y*y),1
    poly=chain(pts)[:-1]+chain(reversed(pts))[:-1]
    edges=list(zip(poly,poly[1:]+poly[:1],strict=True))
    if len(poly)>=3 and all(turn(a,b,(0,0))>=0 for a,b in edges):
        # Independent witness from the barycentric signs in a triangle fan.
        a=poly[0]
        if not any(min(turn(a,b,(0,0)),turn(b,c,(0,0)),turn(c,a,(0,0)))>=0
                   for b,c in edges[1:-1]):
            raise ValueError("outside triangulation")
        return F(),len(poly)
    best=None
    for (x,y),(u,v) in edges:
        dx,dy=u-x,v-y
        d=dx*dx+dy*dy
        h=min(d,max(0,-x*dx-y*dy))
        sx,sy=d*x+h*dx,d*y+h*dy
        sq=sx*sx+sy*sy
        if best is None or sq*best[1]**2<best[0]*d*d:
            best=sq,d,sx,sy
    sq,d,sx,sy=best
    if not all(d*(sx*x+sy*y)>=sq for x,y in pts):
        raise ValueError("invalid supporting normal")
    return F(sq,d*d),len(poly)


def archive(old,new,key):
    if key in FRESH:
        register(key)
        report=read("menu_"+FRESH[key]["batch"]+"_score.json")
        p=new/(key+"_all.json")
        same(digest(p),report["sources"][key]["ceiling"],"future data")
        return load(new,key,"base"),load(new,key,"masks"),json.loads(p.read_bytes())
    return tuple(load_table(old,key,name) for name in ("base","masks","all"))


def row(key,paths,batch):
    raw_old,raw_new,old,new=paths
    base,before,after=archive(old,new,key)
    x,truth,info=data(raw_new if key in FRESH else raw_old,key,"test")
    n,b=info["n"],info["b"]
    target=Targets(truth)
    plan=base["baseline"]["event"]
    _,r,tau=plan["option"]
    scale=F(base["scale"])
    same(target.loss([[v,v] for v in x],0,info["a"]),scale,"normalization")
    # unit squared integer error -> normalized loss, prior to averaging.
    unit=1/(4*scale*(target.d*Q)**2)
    hist=[{} for _ in range(n-b-4)]
    costs=[]
    b_prices=[F(v["bill"]) for v in before["candidates"]]
    for mask,item in enumerate(after["candidates"]):
        m=z=x[0]
        w=0
        points=[]
        flags=[]
        squared=fees=0
        for i in range(1,n-4):
            buy,z,w=update(x[i],m,z,w,x[i-1],tau,r,mask)
            if buy:
                m=x[i]
            if i<b:
                continue
            pred=forecast(x[i],m,z,plan["weights"])
            points.append(pred)
            flags.append(int(buy))
            a=pred[0]*target.d-target.v[i+1]
            c=pred[1]*target.d-target.v[i+4]
            fee=3+2*int(buy)
            values=hist[i-b]
            values[a,c]=min(values.get((a,c),fee),fee)
            squared+=a*a+c*c
            fees+=fee
        same(ident(points),item["prediction"],"forecast")
        same(ident(flags),item["actions"],"writes")
        same(fees,item["calls"],"calls")
        amount=(squared*unit+F(fees,200))/len(hist)
        same(amount,F(item["bill"]),"single rule")
        costs.append(amount)
    same(len(costs),256,"surface")
    # With a common denominator the oracle can compare integer scores.
    factor=unit.numerator*200
    weight=unit.denominator
    best=lower=vertices=unique=0
    for points in hist:
        best+=min((x*x+y*y)*factor+fee*weight for (x,y),fee in points.items())
        squared,count=distance(points)
        lower+=squared
        vertices+=count
        unique+=len(points)
    relaxed=lower*unit/len(hist)
    singles=F(best,weight*200*len(hist))
    prefix="menu_" if key in FRESH else "offspring_"
    state=read(prefix+batch+"_score.json")["sources"][key]
    selected=read(prefix+batch+"_lock.json")["sources"][key]["masks"]["inherit"]
    controls={k:F(v["bill"]) for k,v in state["families"].items()}
    same(costs[0],controls["event"],"reference")
    admitted=[i for i,v in enumerate(b_prices) if i==0 or v<b_prices[0]]
    permitted=min(costs[i] for i in admitted)
    winner=costs[selected]
    if not relaxed<=relaxed+F(3,200)<=singles<=min(costs)<=permitted<=winner:
        raise ValueError("relaxation")
    values=dict(chosen=winner,admitted=permitted,fixed=min(costs),switch=singles,
                convex=relaxed+F(3,200),free=relaxed)
    gaps={k:{label:"win" if v<threshold else "tie" if v==threshold else "loss"
             for label,threshold in dict(**controls,strongest=min(controls.values())).items()}
          for k,v in values.items()}
    differences=[values["chosen"]-permitted,permitted-min(costs),min(costs)-singles,
                 singles-values["convex"],F(3,200),relaxed]
    same(sum(differences),winner,"telescoping")
    record=dict(rows=len(hist),unique=unique,vertices=vertices,selected=selected,
                charged={k:float(v) for k,v in values.items()},controls={k:float(v) for k,v in controls.items()},
                classification=gaps,parts=list(map(float,differences)),
                exact_floor_12={k:int(v*10**12) for k,v in values.items()})
    return record,b_prices,[i for i in admitted if costs[i]<costs[0]]


def run(paths):
    result={}
    for batch in "EFGHIJ":
        registry=FRESH if batch>"G" else read("offspring_inputs.json")
        keys=sorted(k for k,s in registry.items() if s["batch"]==batch)
        same(len(keys),6,"batch size")
        rows,prices,options=zip(*(row(k,paths,batch) for k in keys),strict=True)
        active=[i for i,v in enumerate(options) if v]
        max_wins=0
        for count in range(len(active),0,-1):
            if any(possible(g,options,prices)[0] for g in combinations(active,count)):
                max_wins=count
                break
        counts={k:{label:sum(r["classification"][k][label]=="win" for r in rows)
                   for label in rows[0]["classification"][k]} for k in rows[0]["charged"]}
        same(counts["admitted"]["event"],len(active),"joint wins")
        if batch<="G":
            same(max_wins,read("offspring_free.json")[batch]["max_ordered"],"first study")
        result[batch]=dict(rows=sum(v["rows"] for v in rows),ordered=max_wins,
                           wins=counts,sources=dict(zip(keys,rows,strict=True)))
        print(batch,max_wins,file=sys.stderr,flush=True)
    return dict(batches=result,program=digest(Path(__file__)),plan=digest(HERE/"ENVELOPE_PLAN.md"),
                parts=["selection","B_gate","time_variation","convex_and_cost","base_calls","residual"])


if __name__=="__main__":
    print(json.dumps(run([Path(v).resolve() for v in sys.argv[1:]]),sort_keys=True,indent=2))
