"""Post hoc attribution of two frozen checkpoints using the exact predictive factors."""
from collections import defaultdict
from math import fsum,log2
from pathlib import Path
import sys

from byte_cell import ALPHABET,TOTAL,events,merge,prob
from byte_trial import ROOT,cells,groups,read
from massive_data import checked
from massive_panel import body,require

PIN="79a1fa5bf3778cb2d4ccbde083209d66971f122624157eeab198032b52054560"


def factors(table,keys,y):
    prior=1/len(ALPHABET)
    root=long=gain=0.
    for key in keys:
        row=table.get(key)
        if row is None:
            break
        n,c=row[TOTAL],row.get(y,0)
        cost=log2(1+n/8)
        if key:
            long+=cost
        else:
            root=cost
        if c:
            gain+=log2(1+c/(8*prior))
        prior=(c+8*prior)/(n+8)
    b=-log2(prob(table,keys,y))
    require(abs(log2(len(ALPHABET))+root+long-gain-b)<1.e-11,"attribution")
    return b,root,long,gain


def run(path):
    report=checked(ROOT/"byte_report.json",PIN)
    _,data=read(path)
    small,big=[merge(cells(data["train"],n)) for n in (22,178)]
    out={}
    for group,rows in groups(data["test"]):
        parts=defaultdict(list)
        for _,_,_,_,word in rows:
            for keys,y in events(word):
                part="retained" if small[b""][y] else "added" if big[b""][y] else "absent"
                a=factors(small,keys,y)
                b=factors(big,keys,y)
                if part=="absent":
                    require(a[3]==b[3]==0 and b[0]>a[0],"unseen monotonicity")
                parts[part].append((a,b))
        info={}
        total=sum(map(len,parts.values()))
        for name,pairs in sorted(parts.items()):
            before,after=([fsum(xs) for xs in zip(*row,strict=True)] for row in zip(*pairs,strict=True))
            delta=[(y-x)/total for x,y in zip(before,after,strict=True)]
            require(abs(delta[0]-(delta[1]+delta[2]-delta[3]))<1.e-10,"aggregate")
            info[name]=dict(count=len(pairs),bits=[before[0],after[0]],contribution=delta)
        for j,n in enumerate(("22","178")):
            base=report["scales"][n]["all"][group]
            expect=base["bits_per_symbol"]["full"]
            require(total==base["symbols"] and abs(sum(q["bits"][j] for q in info.values())/total-expect)<1.e-10,
                    "frozen score")
        out[group]=info
    return dict(source=PIN,groups=out)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(Path(sys.argv[1])))+b"\n")
