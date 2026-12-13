"""Development only. Reprioritize automatic rejection if a single known class is well separated."""
from ensemble import *


def candidates(data,repo):
    names,texts,z,w,ranks,caps,lift,base,scores=data
    a,p=base["original"]
    center=max(lift-base["pair_rank"][1],key=lambda i:(scores["nearest"][i],ranks[i]))
    pool={i for i,t in enumerate(ranks)if t<1220 and i not in p}
    s=training_scores(texts,gen.project(repo)[2],pool,z,w)
    by_z={c:sorted([i for i in pool-{center}if z[i]==c],key=ranks.__getitem__)for c in names}
    for cosine in range(4,15):
        for margin in range(0,9):
            for boost in [1,2,3,4,5,6,8,10,20]:
                order=lambda i:(round(float(s["nearest"][i])+.5*ranks[i]/1220+
                        (boost/10 if s["nearest"][i]>=cosine/10 and s["margin"][i]>=margin/20 else 0.),11),ranks[i])
                automatic=set()
                for c,idx in by_z.items():
                    automatic.update(sorted(idx,key=order)[:caps[c]])
                assert not automatic&p and not(Counter(z[i]for i in automatic)-Counter(caps))
                yield f"{cosine}_{margin}_{boost}",(automatic,p)


def run(repo):
    data=inputs(repo)
    names,texts,z,w,ranks,caps,lift,base,scores=data
    options=dict(candidates(data,repo))
    labels=truth(repo,texts)
    logs=answers(names,base)
    info,grid=grade(options,names,caps,labels,logs,base)
    write("support.csv",grid)
    valid=[v for v in grid if v["pass_count"]==4]
    best=min(valid,key=lambda x:(x["worst_single"],x["worst_missed"],x["worst_denied"],x["auto_out"]+x["auto_in"]))
    result=dict(total=len(grid),unique=len({frozenset(a) for a,p in options.values()}),passed=len(valid),best=best,
                lower_met=sum(v["worst_single"]==8 for v in valid),outcomes=[])
    A,P=options[best["plan"]]
    for tag in OLD:
        kept,h=info[(best["plan"],tag,None)]
        flips=sum(not evaluate_mix(A,P,kept^{i},labels,names,caps) for i in P)
        result["outcomes"].append(dict(record=tag,missed=1000-h["oos"],denied=sum(h[c]for c in names),
                 saturated=[c for c in names if h[c]==caps[c]],flips=flips))
    Path("support.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))


if __name__=="__main__":run(sys.argv[1])
