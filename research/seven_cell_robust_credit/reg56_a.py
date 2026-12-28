"""Lock the two A-conditioned banks and the exact offer for each calendar position. A only."""
from collections import defaultdict
from pathlib import Path
import sys

from lineage_source import GEN,check,digest,wire
from reg55_math import certificate
from reg55_panel import Q,freeze,load
from reg56_source import SITES,calibration,item,manifest,name,values

P=3*Q//4


def groups(registry,part):
    out=defaultdict(list)
    for s in sorted(SITES):
        key=tuple(registry[name(s,g,part)]["normalized"] for g in GEN)
        out[key].append(s)
    return sorted(out.values())


def rowkey(s,g):
    return f"{s}.{g}"


def run(folder,native):
    registry=manifest(folder,"A")
    handles,head,_=load(native)
    expected=certificate()
    check(handles and P==expected["parent"])
    bank=[freeze(head,P,a) for a in range(2)]
    check(bank==expected["q32"])
    rows={}
    n=0
    ready=True
    for s in sorted(SITES):
        for g in GEN:
            x=values(folder,s,g,"A")
            total,t=calibration(x)
            ready&=total>=252
            codes=[]
            offers=[]
            for i in range(168):
                y=item(x,504+i,t)
                if y is None:
                    codes.append("-")
                    continue
                codes.append(str(y))
                offer=freeze(head,P,y)
                check(offer==bank[y])
                offers.append([s,g,i,y,P,offer])
                n+=1
            rows[rowkey(s,g)]=dict(calibration=[total,t],bits="".join(codes),
                                   n=len(offers),frozen=digest(offers))
    clusters=groups(registry,"A")
    return dict(parent=P,panels=bank,registry=registry,clusters=clusters,canonical=[v[0] for v in clusters],
                count=n,eligible=ready,rows=rows)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
