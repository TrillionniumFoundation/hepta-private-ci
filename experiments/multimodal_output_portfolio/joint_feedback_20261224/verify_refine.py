"""Check coverage, witnesses, monotonic brackets and original tolerance accounting."""
from verify_spoken import require,read,sources
from verify_mixture import word
from verify_provider import check
from verify_fluid import near


def single(old,items,both,provider,rate,abs_gap):
    v={key:dict(q)for key,q in old.items()}
    keys=set()
    for item in items:
        i=item["parent"]
        k=i if provider else (i,item["variant"])
        require(k not in keys and k in old)
        keys.add(k)
        ref=old[k]
        require(not ref["resolved"] and item["initial"]==[ref["lower"],ref["upper"]])
        lo,hi=item["initial"]
        t=full=gains=0
        for j,l,u,rad,n,f in item["trace"]:
            require(t<j<=240 and l>=lo-1.e-14 and hi+1.e-14>=u>=l-1.e-9 and
                    0<rad<=1. and full<=n<=j and gains<=f<=j)
            lo,hi,t,full,gains=l,u,j,n,f
        near(item["gap"],hi-lo)
        near(item["lower"],lo)
        near(item["upper"],hi)
        require(item["resolved"]==(hi-lo<=max(abs_gap,rate*hi)) and item["post"]>=lo-2.e-12)
        word(item["words"])
        if provider:
            check(dict(**item,rates=None),False)
        if not item["resolved"]:
            require(t==240)
        v[k]=item
    if both:
        require(keys=={k for k,r in old.items()if not r["resolved"]})
    return v


def verify():
    a,b,c,d,e=map(read,("provider-training.json","provider-refinement.json","level-training.json",
                         "level-partial.json","level-refinement.json"))
    for r in (a,b,c,d,e):
        sources(r)
    joint={t["parent"]:dict(t["joint"],resolved=t["joint"]["gap"]<max(2.e-9,.01*t["joint"]["upper"]))
           for t in a["reports"]}
    result=single(joint,b["reports"],True,True,.01,2.e-9)
    first={(i,k):u for i,t in enumerate(c["reports"])for k,u in t.items()}
    partial=single(first,d["reports"],False,False,.02,5.e-9)
    done=single(partial,[x for x in e["reports"]if not partial[x["parent"],x["variant"]]["resolved"]],
                True,False,.02,5.e-9)
    require(len(d["reports"])==8 and len(e["reports"])==31)
    for x in e["reports"]:
        require(done[x["parent"],x["variant"]]==x)
    for v in (result,done):
        print(sum(x["resolved"]for x in v.values()),len(v),
              max((x["upper"]-x["lower"])/x["upper"]for x in v.values()))


if __name__=="__main__":
    verify()
