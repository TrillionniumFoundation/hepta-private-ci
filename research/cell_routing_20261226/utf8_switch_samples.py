"""Next prospective slices for switching. No reuse of the earlier equal-byte panels."""
from collections import defaultdict

from clinc_panel import DATA,extract,normalized,order as border,select
from massive_data import checked
from massive_panel import LANG,digest,order,read,require,tidy


def samples(a,b,trained):
    docs=read(a)
    old=docs[LANG[0]]
    group=defaultdict(list)
    for i,(part,domain,label,t) in old.items():
        group[part,label].append(i)
    def keys(p,start,stop):
        return sorted((i for (q,_),g in group.items() if q==p
                       for i in sorted(g,key=order)[start:stop]),key=order)
    used=keys("test",0,96)+keys("dev",0,18)+keys("train",0,None)
    history={tidy(docs[lang][i][-1]) for lang in LANG for i in used}
    result={}
    for part,lo,hi in (("test",96,112),("dev",18,26)):
        ids=keys(part,lo,hi)
        require(len(set(ids)-set(used))==len(ids)>0,"unused")
        words=[]
        for i in ids:
            for lang in LANG:
                item=docs[lang][i]
                require(item[:3]==old[i][:3] and item[-1].strip(),"aligned")
                words.append(item[-1])
        result[part]=(ids,words,[tidy(w) not in history for w in words],len({old[i][2] for i in ids}))
    d,prev,cal=extract(b)
    source=checked(b/"data_full.json",DATA)["train"]
    truth=[d["actions"].index(y) for _,y in source]
    main,extra=select(truth)
    skip=set(main)|set(extra)
    bins=[[] for _ in range(150)]
    for i in sorted(range(len(truth)),key=border):
        if i not in skip:
            bins[truth[i]].append(i)
    require(min(map(len,bins))>=80,"reserve")
    ids=[i for g in bins for i in g[60:80]]
    past=[i for g in bins for i in g[:60]]
    require(len(set(ids)-(set(past)|skip))==len(ids)==3000,"unused B")
    seen=set(map(normalized,[*prev,*cal,*(source[i][0] for i in past),*trained]))
    words=[source[i][0] for i in ids]
    result["b"]=(ids,words,[normalized(w) not in seen for w in words],150)
    return result
