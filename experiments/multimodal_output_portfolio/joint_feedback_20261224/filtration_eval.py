"""Transfer the pre-input provider and the contingent gate without re-solving on any new data."""
from filtration import (os,Path,time,json,np,PRICES,N,KEYS,decode,references,check_sources,read,digest,
                         require,prepare,outcomes,apply,evaluate,U,V,BASE)
from grid_stream import panels
from tree_policy_eval import lookup
from tariff_eval import NAMES,weights,individual

COLUMNS=("ce","payment_rate","used","traded","acquisition","production","text","image","audio","video")


def transport(s,freeze,rules):
    link,missing=lookup(freeze["codes"],s.codes)
    plans={}
    for k in KEYS:
        a=decode(freeze["orders"][k],len(freeze["codes"][0]))
        back=np.eye(3)[rules][:,:,None,:]
        idx=[-1 if x is None else x for x in link[0]]
        plans[k]=np.concatenate((a,back),2)[:,:,idx]
    require(np.array_equal(plans["static"],np.broadcast_to(back,plans["static"].shape)),"fallback")
    return plans,list(map(len,missing))


def assess(key,ids,rules,frozen,freeze,train,raw,group,code,states,old):
    s,y,e,c,d=outcomes(code,train,states,raw)
    controls,lost=apply(frozen,s)
    plans,miss=transport(s,freeze,rules)
    require(lost==miss,"history")
    w,people=weights(group)
    u=evaluate(s,y,w,ids,controls,plans)
    individuals=[evaluate(s,y,v,ids,controls,plans)for v in people]
    contrasts={}
    summary={}
    for k,policy in plans.items():
        price=V(u[k],BASE)
        stats=[]
        for j,fee in enumerate(PRICES):
            h=ids[:,j]
            a=policy[:,j,s.g[2]]
            send=controls[j]["optional"][1][h][:,s.r[2]]
            pay=a[:,:,1]+a[:,:,2]
            use=a[:,:,1]+a[:,:,2]*send
            active=use@w
            exercise=pay@w
            change=(use*d[h])@w
            cost=c[h]@w
            loss=np.einsum("mij,i->mj",(1.-use[:,:,None])*e[0,h]+use[:,:,None]*e[1,h],w)
            stats.append(np.column_stack((exercise,active,change,exercise*fee/512.,cost,loss)))
        summary[k]=np.column_stack((price,np.mean(stats,axis=0))).tolist()
        for l in KEYS:
            if k==l:
                continue
            v=np.stack([V(a[k],BASE)-V(a[l],BASE)for a in individuals])
            contrasts[k+"_"+l]=individual(v.mean(1))
    error=0.
    for m,r in enumerate(old["reports"]):
        target=np.array(r["top"]["2"]["static"])
        error=max(error,float(np.max(np.abs(target-summary["static"][m]))))
        if key=="train":
            for k in KEYS:
                d0=freeze["reports"][m][k+"_full"]
                error=max(error,abs(float(u[k][m]-u["static"][m])-d0))
                d1=freeze["reports"][m][k+"_vertex"]
                error=max(error,abs(float(min(v[k][m]-v["static"][m] for v in individuals))-d1))
    require(error<3.e-11 and len(raw)==old["n"] and len(people)==old["groups"],"base")
    return dict(n=len(raw),groups=len(people),unknown=miss,error=error,summary=summary,contrasts=contrasts)


def run(root):
    t=time.monotonic()
    out=Path("filtration-evaluation.json")
    require(not out.exists(),"new")
    src=("filtration_eval.py","filtration.py","filtration-orders.json","tariff-evaluation.json",
         "demand_eval.py","tariff_eval.py","tree_exit_eval.py","tree_policy_eval.py","grid_stream.py")
    hashes={k:digest(k)for k in src}
    ids,rules,frozen=references()
    code,train,states=prepare()
    freeze=read(src[2])
    old=read(src[3])
    check_sources(freeze)
    check_sources(old)
    require(np.array_equal(ids,freeze["ids"]) and np.array_equal(rules,freeze["rules"]),"providers")
    source=panels(root)
    result={}
    for k in NAMES:
        v=assess(k,ids,rules,frozen,freeze,train,*source[k],code,states,old["panels"][k])
        result[k]=v
        print(k,v["contrasts"]["robust_static"],v["error"],time.monotonic()-t,flush=True)
    require(all(digest(k)==v for k,v in hashes.items()),"sources")
    with out.open("x")as f:
        json.dump(dict(sources=hashes,columns=COLUMNS,panels=result,seconds=time.monotonic()-t),
                  f,sort_keys=True,indent=2,allow_nan=False)
        print(file=f)


if __name__=="__main__":
    run(Path(os.environ["GRID_ROOT"]))
