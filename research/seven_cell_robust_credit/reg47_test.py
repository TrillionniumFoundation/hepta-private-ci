"""Direct exact checks on fabricated histories, calendars and response maps before C."""
from datetime import timedelta
from fractions import Fraction
from pathlib import Path
import random
import sys

from lineage_rule import D,GRID
from lineage_source import check,digest,wire
import metro_mix as mix
from metro_codec import lookup,seal
from reg47_lock import distributions
from reg47_source import START,events
from nyc_update import panel


def reject(f,*args):
    try:
        f(*args)
    except ValueError:
        return 1
    raise ValueError("expected rejection")


def test_calendar():
    hours={START+timedelta(hours=i):i//168 for i in range(11*168)}
    mask=set(hours)
    mask.remove(START+timedelta(hours=35*24+17))
    phase,keys=events((START,hours,mask,(336,1)),False,False,True)
    check([len(keys[n]) for n in "ABC"]==[336,504,504])
    check(not any(y for part in phase.values() for d in part for h,w,x,z,y in d))
    shadow,present=events((START,hours,mask,(336,0)),True,False,True)
    check(all(x==z==y==1 for part in shadow.values() for d in part for h,w,x,z,y in d))
    absent=set(sum(keys.values(),[]))-set(sum(present.values(),[]))
    check(absent=={24*d+17 for d in (35,42,49,56)})
    check(events((START,hours,mask,(336,1)),False,False)[0]=={k:phase[k] for k in "AB"})
    return sorted(absent)


def run(native):
    keep,weight,rounding=mix.load(native)
    check(keep)
    mix.edges(weight,rounding)
    refuse=0
    rng=random.Random(492361)
    frames=[]
    archive=[]
    for j in range(24):
        rows=[[([rng.randrange(1025) for h in range(6)],rng.randrange(2)) for x in range(1+j)]
              for h in range(10)]
        if j%8==0:
            rows[3]=[]
        if j%8==1:
            rows=[[([512]*6,0)] for i in range(10)]
        item=panel(rows)
        idx=item["used"].tolist()
        history=tuple(rng.randrange(576*D**2+1) for h in GRID)
        if j==0:
            history=(0,)+(576*D**2,)*461
        values=distributions(history,mix.ZERO,idx,weight)
        check(values["previous"]==values["reset"])
        a=mix.validate(history,mix.distribute(history,weight),idx,rows,item["trace"])
        if item["empty"]:
            check(mix.advance(history,item)==history)
        else:
            full=0
            for p,y in sum(rows[6:],[]):
                err=sum(v*x for v,x in zip(p,a["b"],strict=True))-D*y*a["w"]
                full+=err*err
            check(a["validation"]==full)
        heads=[[rng.randrange(1025) for h in range(6)] for t in mix.SUPPORT]
        for name,(b,w) in values.items():
            h=mix.ZERO if name in ("previous","reset") else history
            delta=[x-min(h) for x in h]
            mass=[int(Fraction(1<<20,1)/(1+Fraction(v,D*D))) for v in delta]
            order=range(462) if name!="shuffle" else [GRID.index(q[1:]+q[:1]) for q in GRID]
            matrix=[GRID[idx[k]] for k in order]
            truth=[sum(v*q[i] for v,q in zip(mass,matrix,strict=True)) for i in range(6)]
            check(sum(mass)==w and truth==list(b))
            values2=mix.evaluate(heads,b,w,rounding)
            for ps,q in zip(heads,values2,strict=True):
                numer=sum(x*y for x,y in zip(ps,truth,strict=True))
                check(q==int(Fraction(numer,w)+Fraction(1,2)))
            root,data=seal(values2)
            archive.append(((root,data),values2))
            refuse+=reject(lookup,(root,data[:-1]+bytes([data[-1]^1])))
            refuse+=reject(lookup,(root,data[:-1]))
            frames.append([root,digest(a)])
    for packet,v in reversed(archive):
        check(list(lookup(packet))==v)
    refuse+=reject(seal,[0]*191)
    refuse+=reject(seal,[D+1]*192)
    return dict(calendars=test_calendar(),rejections=refuse,groups=24,records=len(archive),
                values=192*len(archive),digest=digest(frames))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
