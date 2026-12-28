"""Exact common two-weight support test with target-specific leave-one bounds."""
from collections import Counter
from pathlib import Path
import json
import sys

from lineage_source import check,digest,wire
from reg50_score import PEERS
from reg51_exact import floors
from reg52_check import empty,rebuild
from reg52_planes import boundary,challenger,dot,score
from reg51_exact import polynomial
from lineage_rule import GRID


def intersect(items):
    # All requested actions must be optimal under a single pair of ratios.
    rows=[(0,1,0),(0,0,1)]
    notes=[("axis",0),("axis",1)]
    w=1,0,0
    while True:
        for s,j,t,bank in items:
            best,a,b=challenger(bank,w)
            v=score(bank[j],t)
            if best<dot(v,w):
                break
            check(best==dot(v,w))
        else:
            return w,[]
        rival=score(bank[a],b)
        row=tuple(x-y for x,y in zip(rival,v,strict=True))
        check(dot(row,w)<0)
        candidate,subset=boundary(row,rows)
        note=(s,a,b)
        if candidate is None:
            verify=[rows[i] for i in subset]+[row]
            check(empty(verify))
            return None,[notes[i] for i in subset]+[note]
        w=candidate
        notes.append(note)
        rows.append(row)


def prepare(s,data,limit):
    v=data["path"]
    base=tuple(sum(GRID[k][i] for k in v) for i in range(6))
    terms={j:[polynomial(row,base,j,False) for row in data["moments"]] for j in sorted(set(v))}
    costs,values=rebuild(data)
    accepted=[]
    negative=[]
    for (j,t),c in costs.items():
        check(values[j,t]==score(terms[j],t))
        d=data["reset"]-c
        if d<=limit:
            continue
        w,bad=intersect([(s,j,t,terms)])
        if w is None:
            negative.append([j,t,bad])
        else:
            accepted.append((d,j,t,w))
    return terms,sorted(accepted,reverse=True),dict(limit=limit,banned=len(negative),
            pool=len(accepted),improve=sum(a>0 for a,j,t,w in accepted),hash=digest([accepted,negative]))


def run(root):
    inp=json.loads((root/"reg52_source.json").read_bytes())
    maxima=json.loads((root/"reg52_planes.json").read_bytes())
    check(digest(inp)=="3de46f73526aa2b1793686ce86ca75637414b59cbfcfa19e949262204ecf8a97")
    check(digest(maxima)=="16e1831c1cfca3aa2eedece55ad0173f77df6d6e415f29018022856269aa3073")
    limits={s:-floors([maxima[k]["gain"] for k in PEERS if k!=s]) for s in PEERS}
    banks={}
    choices={}
    meta={}
    for s in PEERS:
        banks[s],choices[s],meta[s]=prepare(s,inp[s],limits[s])
    order=sorted(PEERS,key=lambda k:len(choices[k]))
    hist=Counter()
    audit=[]
    best=0
    point=None

    def search(i,prefix,deltas):
        nonlocal point,best
        if i==len(order):
            return
        s=order[i]
        for d,j,t,w in choices[s]:
            margins=deltas+[d]
            optimistic=floors(margins+[maxima[k]["gain"] for k in order[i+1:]])
            if optimistic<=best:
                hist["cut"+str(i)]+=1
                break
            bundle=prefix+[(s,j,t,banks[s])]
            weight,bad=intersect(bundle)
            audit.append([[(k,x,y) for k,x,y,z in bundle],weight,bad])
            if weight is None:
                hist["incompatible"+str(i)]+=1
            elif i+1==len(order):
                hist["positive"]+=1
                best=optimistic
                point=[weight,margins,[(k,x,y) for k,x,y,z in bundle]]
            else:
                hist["expand"+str(i)]+=1
                search(i+1,bundle,margins)

    search(0,[],[])
    return dict(meta=meta,order=order,visits=len(audit),maximum=best,proof=digest(audit),
                first=point,cases=hist)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
