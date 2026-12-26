"""Exact attainable hits at each rank breadth under the original independent per-example constraints."""
from collections import Counter
import json
from pathlib import Path
import sys
from itertools import combinations
from sense_prepare import HERE,digest,check

BOOK="BookRestaurant"


def analyze(folder,name):
    ticket=HERE/f"mixed_{name}_c_orders.json"
    score=HERE/f"mixed_{name}_c.json"
    test=HERE/f"mixed_{name}_test.json"
    t=json.loads(ticket.read_bytes())
    s=json.loads(score.read_bytes())
    labels=t["vocabulary"]
    m=len(labels)
    pred=folder/name/"C.bin"
    judge=folder/name/"test/judge/items"
    check(t["proposals"]==digest(pred) and s["ticket"]==digest(ticket),"original C")
    check(digest(test)==s["original"] and digest(judge)==json.loads(test.read_bytes())["judge"],"judging inputs")
    cuts=Counter()
    exact=Counter()
    surface=Counter()
    available=0
    for a,b in zip(pred.open("rb"),judge.open("rb"),strict=True):
        i,p,arms,_,_=json.loads(a)
        j,r=json.loads(b)
        check(i==j and len(r)<=3,"agreed target domain")
        y=frozenset(r)
        old=frozenset(arms["base"])
        ranking=sorted(labels,key=lambda x:(-p[labels.index(x)],x))
        known=y<=set(labels)
        free=len(old)<2 and BOOK not in y-old
        miss=y!=frozenset(arms["safe"])
        if not miss:
            cuts["hit"]+=1
        elif not known:
            cuts["unknown"]+=1
        elif not free:
            cuts["veto_ordered" if set(ranking[:len(r)])==y else "veto_unordered"]+=1
        else:
            cuts["open"]+=1
        for g in range(m):
            end=min(m,len(y)+g)
            attainable=y==old or (free and y<=set(ranking[:end]))
            if g<=3 or g==m-1:
                check(attainable==(y==old or (free and any(frozenset(c)==y for c in combinations(ranking[:end],len(y))))),
                      "enumeration")
            exact[g]+=int(attainable)
            if old!=y and not free:
                surface[g]+=int(known and y<=set(ranking[:end]))
        if free and old!=y and known:
            available+=1
    old_hits=s["summary"]["base"]["correct"]
    safe=s["summary"]["safe"]["correct"]
    check(cuts["hit"]==safe and cuts["open"]+safe==old_hits+available==exact[m-1],"upper endpoint")
    check(exact[0]>=safe and all(exact[j]<=exact[j+1] for j in range(m-1)),"nested choices")
    return dict(judged=digest(score),loss_partition=cuts,ceiling=exact,extra_if_veto_removed=surface,
                headroom=exact[m-1]-safe,additional_over_prefix=exact[m-1]-exact[0])


if __name__=="__main__":
    print(json.dumps(dict(code=digest(Path(__file__)),uses_test_truth=True,
                          results={d:analyze(Path(sys.argv[1]),d) for d in ("MixATIS","MixSNIPS")}),
                     sort_keys=True,indent=2))
