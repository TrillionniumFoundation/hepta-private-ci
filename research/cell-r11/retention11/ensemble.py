"""Exhaustive development sweep for fixed-review, no-answer-modification policies."""
from audit import *


def candidates(state,repo):
    names,texts,z,w,rank,caps,lift,base,scores=state
    a,p=base["original"]
    pq=base["pair_rank"][1]
    selected=max(lift-pq,key=lambda i:(scores["nearest"][i],rank[i]))
    pool={i for i,t in enumerate(rank)if t<1220 and i not in p}
    support=training_scores(texts,gen.project(repo)[2],pool,z,w)
    by_z={c:[i for i in sorted(pool-{selected})if z[i]==c]for c in names}
    order=["nearest","three","contrast","margin"]
    for weights in product(range(5),repeat=4):
        if sum(weights)!=4: continue
        value={i:sum(w*float(support[k][i]) for k,w in zip(order,weights))/4 for i in pool}
        for j in range(31):
            result=set()
            for c,items in by_z.items():
                rejects=sorted(items,key=lambda i:(round(value[i]+(j/20)*rank[i]/1220,11),rank[i]))
                result.update(rejects[:caps[c]])
            assert not(result&p) and not(Counter(z[i]for i in result)-Counter(caps))
            yield "_".join(map(str,weights+(j,))),(result,p)


def run(repo):
    state=inputs(repo)
    names,texts,z,w,rank,caps,lift,base,scores=state
    options=dict(candidates(state,repo))
    assert len(options)==1085
    labels=truth(repo,texts)
    records=answers(names,base)
    info,grid=grade(options,names,caps,labels,records,base)
    write("mixtures.csv",grid)
    valid=[row for row in grid if row["pass_count"]==4]
    best=min(valid,key=lambda x:(x["worst_single"],x["worst_missed"],x["worst_denied"],x["auto_out"]+x["auto_in"]))
    key=best["plan"]
    a,p=base["original"]
    A,P=options[key]
    outcome=[]
    for tag in OLD:
        kept,h=info[(key,tag,None)]
        pivot=[i for i in sorted(P) if not evaluate_mix(A,P,kept^{i},labels,names,caps)]
        outcome.append(dict(tag=tag,missed=1000-h["oos"],denied=sum(h[c]for c in names),
                        saturated=[c for c in names if h[c]==caps[c]],failed_flips=len(pivot)))
    result=dict(total=len(grid),valid=len(valid),unique=len({frozenset(x) for x,_ in options.values()}),
                best=best,outcomes=outcome,
                touch_lower=sum(r["worst_single"]==8 for r in valid),
                queue=gen.sha(gen.payload(texts,P)),
                auto_sha256=gen.sha(json.dumps(sorted(A)).encode()))
    Path("mixtures.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))


def evaluate_mix(A,P,kept,labels,names,caps):
    h=Counter(labels[i]for i in A|(P-kept))
    return h["oos"]>=752 and all(h[c]<=caps[c]for c in names)


if __name__=="__main__":
    run(sys.argv[1])
