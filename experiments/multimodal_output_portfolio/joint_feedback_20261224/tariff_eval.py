"""Transfer before seeing input. Rebuild per-person conditional prices without training or selecting."""
from pathlib import Path
import time
import os

from tariff import (np,prepare,outcomes,sample,read,check_sources,require,digest,dump,apply,readout,
                    score,flatten,U,V,BASE,PRICES,ACTIONS)
from grid_stream import panels
from tree_exit_eval import NAMES,weights


METHODS=("fixed","static","static_switch","switch","flex","robust")


def merged(rows):
    x=rows.mean(0)
    x[0]=V(U(rows[:,0],BASE).mean(),BASE)
    return x


def vector(a,plan):
    t=readout(a,plan["route"])
    return merged(t)


def individual(v):
    return [float(v.mean()),float(v.min()),float(v.max()),int((v>1.e-12).sum()),int((v<-1.e-12).sum())]


def panel(code,train,states,data,frozen,plans,key):
    raw,g=data
    s,y,*_=outcomes(code,train,states,raw)
    controls,lost=apply(frozen,s)
    w,people=weights(g)
    v=read("demand-"+key+".json")
    check_sources(v)
    require(v["missing"]==lost and v["n"]==len(raw),"records")
    known={k:np.asarray(v["values"][k])for k in ACTIONS}
    source=np.stack([flatten(known,m)for m in range(12)])
    price=sample(s,y,w,controls)
    gap=float(abs(price-source[:,:,:,0]).max())
    require(gap<2.e-12,"base")
    scores=U(np.stack([sample(s,y,q,controls)for q in people],-1),BASE)
    results=[]
    here={}
    for m,r in enumerate(plans["reports"]):
        def choice(x):
            return vector(source[m],x).tolist()
        options={mask:{k:choice(z)for k,z in t.items()}for mask,t in r["subsets"].items()}
        top={}
        for a,row in r["top"].items():
            top[a]={}
            for k in METHODS:
                policy=row[k]
                result=choice(policy)
                top[a][k]=result
                person=V(readout(scores[m],policy["route"]).mean(0),BASE)
                here.setdefault((a,k),[]).append(person)
                if key=="train":
                    gap=max(gap,float(abs(U(result[0],BASE)-policy["value"])))
        results.append(dict(subsets=options,top=top))
    require(gap<2.e-12,"group")
    comparisons={}
    for size in ("1","2","3"):
        for k in ("flex","switch","robust","fixed","static_switch"):
            for other in ("static","flex"):
                if k==other:
                    continue
                comparisons[size+"-"+k+"-"+other]=individual(
                    np.mean(here[size,k],0)-np.mean(here[size,other],0))
        if size!="1":
            for k in METHODS:
                comparisons[size+"-"+k+"-additional"]=individual(
                    np.mean(here[size,k],0)-np.mean(here[str(int(size)-1),k],0))
    return dict(n=len(g),groups=len(people),error=gap,reports=results,comparisons=comparisons)


def run(root):
    out=Path("tariff-evaluation.json")
    require(not out.exists(),"new")
    paths=("tariff-plans.json","tariff.py","tariff_eval.py","demand-plans.json","grid_stream.py",
           "demand_plans.py","demand_eval.py","tree_exit_eval.py",*["demand-"+k+".json"for k in NAMES])
    hashes={k:digest(k)for k in paths}
    frozen=read("demand-plans.json")
    plans=read("tariff-plans.json")
    for v in (plans,frozen):
        check_sources(v)
    start=time.monotonic()
    code,train,states=prepare()
    parts=panels(root)
    r={}
    for k in NAMES:
        r[k]=panel(code,train,states,parts[k],frozen,plans,k)
        print(k,r[k]["error"],r[k]["comparisons"]["2-flex-static"],time.monotonic()-start,flush=True)
    require(all(digest(k)==v for k,v in hashes.items()),"sources")
    import json
    with out.open("x")as stream:
        json.dump(dict(sources=hashes,panels=r,seconds=time.monotonic()-start),stream,
                  sort_keys=True,separators=(",",":"),allow_nan=False)


if __name__=="__main__":
    run(Path(os.environ["GRID_ROOT"]))
