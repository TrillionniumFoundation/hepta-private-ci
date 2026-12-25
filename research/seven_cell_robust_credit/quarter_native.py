"""HIA checks for a phase-dependent acquisition score, strict threshold and action receipt."""
from collections import Counter
from fractions import Fraction as F
import json
from pathlib import Path
import random
import sys

from artifact_set import sealed_load
from quarter_prepare import FEE,HERE,check,digest,pin
from sense_native import Engine,INVALID,packed

CODE="2c8bef8d3967e39392e6672de4931c8fc2bd3093bec874dc3810fdaecc2f4089"
STRENGTH=(0,1,2,4,8,16,32,64,65)
BASE=1088
LEVELS=2050
ORIGIN=BASE+1


def shrink(pop,part,k):
    mean=F(pop>>7,pop%128)-BASE
    if k==65:
        return mean
    m=part%128
    return (F(part>>7)-BASE*m+k*mean)/(m+k)


class Machine(Engine):
    def __init__(self,old,new):
        super().__init__(old)
        raw=(new/"manifest.json").read_bytes()
        check(pin(raw)==CODE and raw==(HERE/"quarter_kernel.json").read_bytes(),"Q kernel")
        config=json.loads(raw)
        item=config["artifacts"]["quarter_cells"]
        check(digest(HERE/item["source"])==item["source_sha256"],"Q HIA")
        f=sealed_load(new/"quarter_cells.so",item,self.fds,config["arguments_u64"])
        self.functions.update({k[8:]:v for k,v in f.items()})

    def cut(self,g,p,j):
        value=self.call("cut",g,p,STRENGTH[j])
        check(value<=2048,"ceiling")
        return value

    def buy(self,cut,t):
        bit=self.call("buy",cut,t+ORIGIN)
        check(bit==int(cut>=t+ORIGIN),"strict")
        return bit

    def receipt(self,base,actual,route,count):
        net=self.call("receipt",base,actual,route,count)-BASE
        check(net==base-actual-FEE*(route==3),"credit")
        return net


def test(api):
    rng=random.Random(98279)
    interior=ties=0
    for m in range(1,12):
        for item in range(96):
            def draw(n):
                return rng.choice([0,BASE*n,2048*n,rng.randint(0,n*2048)])
            v=draw(m)
            p=packed(m,v)
            g=packed(4*m,v+draw(3*m))
            check(api.call("day",g)==int(shrink(g,p,65)>-F(1096,21)),"transfer")
            for j,k in enumerate(STRENGTH):
                q=shrink(g,p,k)
                val=api.cut(g,p,j)
                cut=val-BASE
                check(cut-1<q<=cut,"ceiling")
                ties+=int(cut==q)
                interior+=int(cut!=q)
                for t in (-1089,cut-1,cut,0,960):
                    check(api.buy(val,t)==int(q>t),"action")
    # The exact daily transfer tie is also representable at a count of 21.
    for d in (-1,0,1):
        check(api.call("day",packed(21,21752+d))==int(d>0),"transfer tie")
    for v in range(2049):
        for idx in sorted({0,v,v+1,2049}):
            api.buy(v,idx-ORIGIN)
    for a in (0,1,64,1023,1024):
        for b in (0,1,64,1023,1024):
            for r in range(4):
                api.receipt(a,b if r else a,r,8*int(r==3))
    small=packed(1,0)
    g=packed(4,0)
    bad=dict(cut=[(0,0,0),(g,0,0),(g,small,66),(g,packed(1,1),0),(packed(4,6145),small,0),
                   (packed(4,2049),packed(1,2049),0),(g,packed(2,0),0),(packed(48,0),packed(12,0),0),
                   (INVALID,INVALID,INVALID),(INVALID,small,0),(g,INVALID,0)],
             day=[(0,),(packed(45,0),),(packed(1,2049),),(INVALID,)],
             buy=[(2049,0),(0,2050),(INVALID,2049)],
             receipt=[(0,0,4,0),(0,0,3,0),(0,0,2,8),(0,1,0,0),(1025,0,1,0),(0,1025,1,0),(0,0,3,9)])
    for name,items in bad.items():
        check(all(api.functions[name](*ar)==INVALID for ar in items),"reject "+name)
    return dict(valid=sum(api.calls.values()),calls=dict(api.calls),invalid=sum(len(v) for v in bad.values()),
                fractional=interior,integer=ties,manifest=CODE,source=digest(Path(__file__)))


if __name__=="__main__":
    machine=Machine(*map(Path,sys.argv[1:]))
    try:
        print(json.dumps(test(machine),sort_keys=True,indent=2))
    finally:
        machine.close()
