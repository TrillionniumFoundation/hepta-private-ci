"""Explore use of quantiles within predicted classes, with no heldout response for route generation."""
from ensemble import *

def plans(data,repo):
    names,texts,z,w,rank,caps,lift,base,orig=data
    a,p=base["original"]
    chosen=max(lift-base["pair_rank"][1],key=lambda i:(orig["nearest"][i],rank[i]))
    pool={i for i,t in enumerate(rank) if t<1220 and i not in p}
    s=training_scores(texts,gen.project(repo)[2],pool,z,w)
    group={c:sorted([i for i in pool-{chosen} if z[i]==c],key=rank.__getitem__)for c in names}
    varying={c:r for c,r in group.items()if len(r)>caps[c]}
    core=set().union(*(set(r) for c,r in group.items()if len(r)<=caps[c]))
    for key in ("nearest","three","contrast","margin"):
        for op in ("global","within","quartile","square","root","consensus","split","gap","plain"):
            for power in (1,2,3):
                for j in range(0,51):
                    A=set(core)
                    for c,idx in varying.items():
                        def score(k):
                            i=idx[k]; t=rank[i]/1220
                            m={"global":t,"within":k/(len(idx)-1),"quartile":int(4*t)/4,
                               "square":t*t,"root":t**.5,"consensus":t*(z[i]!=w[i]),
                               "split":t*(z[i]==w[i]),"gap":(k>=caps[c]),"plain":(-1 if z[i]!=w[i] else 0)}[op]
                            return round(float(s[key][i])**power + m*(j/25),11)
                        use=sorted(range(len(idx)),key=score)[:caps[c]]
                        A.update(idx[k]for k in use)
                    yield f"{key}_{op}_{power}_{j}",A

def run(repo):
    data=inputs(repo)
    names,texts,z,w,rank,caps,lift,base,orig=data
    a,p=base["original"]
    files=[]; catalog={}; nameset=[]
    for label,A in plans(data,repo):
        key=frozenset(A)
        if key not in catalog:
            catalog[key]=len(catalog)
            nameset.append(label)
        files.append((label,catalog[key]))
    print(len(files),len(catalog),flush=True)
    records=answers(names,base)
    labels=truth(repo,texts)
    info,grid=grade({tag:(set(A),p) for tag,A in zip(nameset,catalog)},names,caps,labels,records,base)
    valid=[r for r in grid if r["pass_count"]==4]
    best=min(valid,key=lambda x:(x["worst_single"],x["worst_missed"],x["worst_denied"],x["auto_out"]+x["auto_in"]))
    write("rank_search.csv",grid)
    result=dict(configurations=len(files),unique=len(grid),passed=len(valid),best=best,
                exact_min=sum(x["worst_single"]==8 for x in valid),records=[])
    sel=next(A for A,k in catalog.items() if nameset[k]==best["plan"])
    for tag in OLD:
        kept,t=info[(best["plan"],tag,None)]
        flip=sum(not evaluate_mix(sel,p,kept^{i},labels,names,caps)for i in p)
        result["records"].append(dict(record=tag,missed=1000-t["oos"],denied=sum(t[c]for c in names),
                 saturated=[c for c in names if t[c]==caps[c]],flips=flip))
    # Hindsight feasibility of the exact lower bound at the fixed review queue.
    gold={i for i in a if labels[i]=="oos"}
    for tag in OLD:
        assert evaluate_mix(gold,p,records[tag],labels,names,caps)
        assert sum(not evaluate_mix(gold,p,records[tag]^{i},labels,names,caps) for i in p)==8
    result["oracle_fixed_queue"]=dict(count=len(gold),single_flips=8)
    print(json.dumps(result,indent=2))
    Path("rank_search.json").write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__":run(sys.argv[1])
