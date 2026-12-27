"""Compare all chronological implementations including outage and prefix checks."""
from datetime import date,timedelta
from itertools import product
from pathlib import Path
import random
import sys

from spring_prefix import prefix
from spring_speed import queues
from spring_native import NAMES,S,check,fingerprint,load,setup,use,wire,read


def synthetic():
    rng=random.Random(9331)
    table=[0,S]+[rng.randrange(S+1) for _ in range(46)]
    t=date(2015,11,30)
    xs=[]
    for i in range(511):
        if i%65==10:
            t+=timedelta(days=(1,6,7,12,27,54,56,568)[i//65])
        else:
            t+=timedelta(days=1)
        day=[] if i%53==29 else [(h,h+24*(t.weekday()>=5),rng.choice((0,20,21,41,5000)))
                                  for h in range(24) if rng.randrange(6)]
        rng.shuffle(day)
        xs.append((str(t),day))
    plan={str(i):(l,r,(0,1,8,15,16)[i%5]) for i,(l,r) in enumerate(product(NAMES,NAMES))}
    return table,xs,plan


def run(history,pre,test,native):
    keep,op=load(native)
    total=0
    raw=read("spring_score.json")
    items={"sim":synthetic()}
    for s,_,(table,xs,layout,_) in setup(history,pre,test):
        items[s]=(table,xs,layout)
    summary={}
    for s,(table,xs,layout) in items.items():
        wanted=use(table,xs,layout)
        for key,c in layout.items():
            expected=wanted[key]
            if s!="sim":
                check(fingerprint(expected)==raw["sites"][s]["scores"][key]["hash"])
            check(expected==prefix(table,xs,c)==queues(table,xs,c))
            check(expected==prefix(table,xs,c,op)==prefix(table,xs,c,op,True))
            cut=len(xs)//2
            check(prefix(table,xs[:cut],c)==expected[:sum(len(z) for _,z in xs[:cut])])
            total+=len(expected)
        summary[s]=[len(layout),len(next(iter(wanted.values()))),fingerprint(wanted)]
    return dict(summary=summary,pairs=total,ref=fingerprint(raw))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
