"""Reproduce deployment and count whole public episodes as well as step matches."""
from collections import Counter
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

import swap_fit as sw
from swap_fit import GRAPHS,V,check,data,mask
from swap_data import HERE,tape

TAGS = ("start","swap","blind","own","full","coord","free")
NO_GRAPH = (-1,-1,-1,-1)


def layouts(lock,seed):
    per = [GRAPHS[p[seed][-1]] for p in lock["paths"]]
    fixed = [GRAPHS[seed]]*4
    blind = [per[4]]*4
    opt = [GRAPHS[j] for j in lock["opt"]]
    free = [tuple(map(int,q)) for q in lock["free"]]
    return dict(start=fixed,swap=per[:4],blind=blind,own=[tuple(V)]*4,
                full=[NO_GRAPH]*4,coord=opt,free=free)


def serving(graphs):
    return [[15 if v==-1 else mask(i,v) for i,v in enumerate(g)] for g in graphs]


def score(eps,lock):
    count = Counter()
    details = []
    for seed in range(9):
        routes = {k:serving(g) for k,g in layouts(lock,seed).items()}
        delta = Q()
        for j,ep in enumerate(eps):
            i = j%4
            base = tuple(data.hit(v,routes["start"][v&3][i]) for v in ep)
            for k in TAGS:
                pred = tuple(data.hit(v,routes[k][v&3][i]) for v in ep)
                hits = sum(pred)
                count[k,"trials"] += int(hits==len(ep))
                count[k,"hits"] += hits
                count[k,"score"] += Q(hits,len(ep))
                if k=="swap":
                    better = sum(a and not b for a,b in zip(pred,base,strict=True))
                    worse = sum(b and not a for a,b in zip(pred,base,strict=True))
                    count[k,"up"] += better
                    count[k,"down"] += worse
                    count[k,"full_up"] += int(all(pred) and not all(base))
                    count[k,"full_down"] += int(all(base) and not all(pred))
                    delta += Q(hits-sum(base),len(ep))
        details.append(str(delta/len(eps)))
    rows = {k:[str(count[k,"score"]/(9*len(eps))),count[k,"hits"],count[k,"trials"]]
            for k in TAGS}
    changes = [count["swap",k] for k in ("up","down","full_up","full_down")]
    check(changes[0]-changes[1]==rows["swap"][1]-rows["start"][1],"actions")
    check(changes[2]-changes[3]==rows["swap"][2]-rows["start"][2],"trials")
    check(Q(rows["swap"][0])-Q(rows["start"][0])==sum(map(Q,details))/9,"initialization")
    return dict(n=len(eps),steps=sum(map(len,eps)),initial=details,values=rows,
                changes=changes,source=data.digest(eps))


def sizes(locks):
    counts = Counter()
    out = []
    for lock in locks:
        tally = Counter()
        for seed in range(9):
            policies = layouts(lock,seed)
            sizes = []
            for k in ("swap","start","blind","coord","free"):
                graphs = policies[k]
                used = serving(graphs)
                for g in graphs:
                    counts[k,"max_in",max(Counter(g).values())] += 1
                count = len({v for row in used for v in row})
                counts[k,"cached",count] += 1
                if k=="swap":
                    sizes.extend(len({u[i] for u in used}) for i in V)
            for size in sizes:
                tally[size] += 1
        out.append([tally[i] for i in (1,2,3)])
    return dict(in_degree={k:[counts[k,"max_in",i] for i in (1,2,3)]
                           for k in ("swap","free","coord")},
                cached={k:[counts[k,"cached",i] for i in range(2,7)]
                        for k in ("start","blind","swap","coord","free")},local=out)


def summary(test):
    vectors = []
    for fold in range(6):
        rows = [test[str(fold)+c] for c in "abcd"]
        mean = {k:sum(Q(r["values"][k][0]) for r in rows)/4 for k in TAGS}
        passed = all(mean["swap"]>mean[k] for k in ("start","blind","own","full"))
        starts = [sum(Q(r["initial"][j]) for r in rows)/4 for j in range(9)]
        vectors.append(dict(mean={k:str(v) for k,v in mean.items()},passed=passed,
                            positive=sum(v>0 for v in starts),negative=sum(v<0 for v in starts)))
    return vectors


def run(root,cache=None):
    models = data.cells(root)
    locks = json.loads((HERE/"swap_lock.json").read_bytes())
    dev,test = {},{}
    for block in (1,2):
        for fold,c,episodes in data.stream(root,models,block):
            tag = str(fold)+c
            if block==1:
                check(sw.freeze(episodes)==locks[fold],"unchanged calibration")
            if cache is not None:
                path = cache/("block"+str(block)+tag)
                raw = tape.pack(episodes)
                if path.exists():
                    check(path.read_text()==raw,"same data")
                else:
                    path.write_text(raw)
            value = score(episodes,locks[fold])
            if block==1:
                check(all(Q(x)>=0 for x in value["initial"]),"local improvement")
            (dev if block==1 else test)[tag] = value
    result = summary(test)
    return dict(development=dev,test=test,groups=result,structure=sizes(locks),
                passed=all(r["passed"] for r in result),production=False)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,separators=(",",":")))
