"""No held-out truth or reviewer transcripts are read here. Use only pre-existing route features."""
from state import *


def policies(repo):
    names,texts,z,w,ranks,caps,lift,base,scores=inputs(repo)
    truth_free = gen.project(repo)[2]
    a,p=base["original"]
    pa,pq=base["pair_rank"]
    idx=lambda x,v: sorted(x,key=lambda i:(-v[i],-ranks[i]))
    nearest=scores["nearest"]
    chosen=idx(lift-pq,nearest)[0]
    released=idx(pq&p,nearest)[0]
    selected=(pa-{chosen},(pq-{released})|{chosen})
    rules={"nearest_partial1":selected,
           "paired_direct":(pa-{chosen},pq),
           "original_direct":(a-{chosen},p)}
    # Maintain exactly the original review queue.
    pool={i for i,t in enumerate(ranks) if t<1220 and i not in p}
    by_z=defaultdict(set)
    for i in pool:
        by_z[z[i]].add(i)
    evidence=training_scores(texts,truth_free,pool,z,w)
    for k in (2,3,4,5,6,8,10):
        safe=set(idx(lift-pq,nearest)[:k])
        rules[f"direct_{k}"]=(a-safe,p)
    for metric,vals in evidence.items():
        for k in (1,2,3,4,5,6,8,10,15,20,30,50,80,120):
            drop=set(idx(a-{chosen},vals)[:k])
            rules[f"only_{metric}_{k}"]=(a-{chosen}-drop,p)
        for weight in (0.,.10,.20,.35,.50,.75,1.,1.5,2.,4.,8.,16.):
            price={i:vals[i]+weight*ranks[i]/1220 for i in pool}
            planned=set()
            for key,items in by_z.items():
                shortlist=sorted(items-{chosen},key=lambda i:(price[i],ranks[i]))
                planned.update(shortlist[:caps[key]])
            rules[f"swap_{metric}_{weight:g}"]=(planned,p)
        # Replace only original auto positions with greater training support than a reserve.
        pairs=[]
        for key,items in by_z.items():
            remove=idx((a&items)-{chosen},vals)
            replace=sorted(items-a,key=lambda i:(vals[i],ranks[i]))
            pairs.extend((vals[i]-vals[j],i,j) for i,j in zip(remove,replace) if vals[i]>vals[j])
        pairs=sorted(pairs,reverse=True)
        for k in (1,2,3,4,5,6,8,10,15,20,30,50):
            switch=set(a)-{chosen}
            for _,i,j in pairs[:k]:
                switch.remove(i)
                switch.add(j)
            rules[f"pair_{metric}_{k}"]=(switch,p)
    for label,(A,P) in rules.items():
        assert max(ranks[i]for i in A)<1220
        assert not A&P and len(P)==549
        assert not Counter(z[i]for i in A)-Counter(caps)
    return (names,texts,z,w,ranks,caps,lift,base,scores),rules,chosen,released
