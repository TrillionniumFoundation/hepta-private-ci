"""Bounded month-level HIA state. Three manifest-verified libraries, no ML dependencies."""
from fractions import Fraction as Q
from itertools import product
import json
from pathlib import Path
import random
import sys

from quarter_bare import Machine,mapped
from month_prepare import HERE,check,digest

CODE="a2fc7e3577d57f3137bbcb0b36389c07845dabc6e4f98d5e4319d3a140df5f27"
BIAS=65536
INVALID=2**64-1


class Month(Machine):
    def __init__(self,old,q,folder):
        super().__init__(old,q)
        try:
            self.f.update(mapped(folder,CODE,"month",self.fds))
        except Exception:
            self.close()
            raise

    def step(self,name,*args):
        self.calls[name]+=1
        result=self.f[name](*args)
        check(result!=INVALID,name)
        return result


def leave(s,l,u,v):
    all_scores=(0,s,l)
    rest=(0,s-u,l-v)
    section=(0,u,v)
    full=all_scores.index(max(all_scores))
    sliced=rest.index(max(rest))
    diff=section[full]-section[sliced]
    check(diff>=0,"optimism")
    return 16*diff+4*full+sliced


def test(a):
    rng=random.Random(71731)
    extreme=(-49152,-1,0,1,49152)
    for s,l,u,v in product(extreme,extreme,(-12288,-1,0,1,12288),(-12288,-1,0,1,12288)):
        check(a.step("month_leave",s+BIAS,l+BIAS,u+BIAS,v+BIAS)==leave(s,l,u,v),"held cycle")
    seen=set()
    for paid,free,gap in product((-52224,-49152,-2,-1,0,1,2,46080),(0,1,2,49152),(0,1,2,3,49152,98304)):
        value=a.step("month_gate",paid+BIAS,free,gap)
        expected=sum((1<<j)*int(2*(paid-free)+j*gap>0) for j in range(3))
        check(value==expected and value in (0,4,6,7),"strict adoption")
        seen.add(value)
    check(len(seen)==4,"all thresholds")
    for m in range(1,13):
        for z in range(120):
            vals=[rng.choice((0,1052,1088,2048))*m if z<8 else rng.randint(0,2048*m) for _ in range(12)]
            if z<4:
                vals=[(0,1052,1088,2048)[z]*m]*12
            states=[128*v+m for v in vals]
            key=0
            for point in states:
                key=a.step("month_gather",key,point)
            check(key==256*sum(vals)+12*m,"whole state")
            mean=Q(sum(vals),12*m)-1088
            for v,part in zip(vals,states,strict=True):
                p=Q(v,m)-1088
                choice=(p*m+4*mean)/(m+4)
                value=a.step("month_buy",key,part)
                check(value==int(choice>-36)+2*int(mean>0)+4*int(p>0),"phase control")
    bad={"month_buy":[(0,0),(12,0),(12,129),(144,13),(144+256*294913,12),(12,1+128*2049),
                      (12+256*22529,1),(INVALID,INVALID)],
         "month_gather":[(0,0),(0,13),(144,1),(0,1+128*2049),(256,1),(INVALID,1)],
         "month_gate":[(13311,0,0),(111617,0,0),(BIAS,49153,0),(BIAS,0,98305)],
         "month_leave":[(16383,BIAS,BIAS,BIAS),(BIAS,114689,BIAS,BIAS),
                        (BIAS,BIAS,53247,BIAS),(BIAS,BIAS,BIAS,77825)]}
    for k,rows in bad.items():
        check(all(a.f[k](*v)==INVALID for v in rows),"rejection")
    return dict(calls=dict(a.calls),valid=sum(a.calls.values()),invalid=sum(map(len,bad.values())),
                manifest=CODE,source=digest(Path(__file__)))


if __name__=="__main__":
    machine=Month(*map(Path,sys.argv[1:]))
    try:
        print(json.dumps(test(machine),sort_keys=True,indent=2))
    finally:
        machine.close()
