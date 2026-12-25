"""Eight HIA scalar functions. All state is owned by the caller."""
from collections import Counter
from fractions import Fraction as F
from itertools import product
import json
import os
from pathlib import Path
import random
import sys

from artifact_set import sealed_load
from sense_prepare import HERE,BIAS,digest,pin,check

ORIGIN=1<<33
INVALID=2**64-1
CODE="cb1257075a49556d21fea3c8678946be12ca3c1ff60e3bb3e5c14f644cb4831f"


def metric(error,scale):
    return min(1024,5376*error**2//scale)


def sign(x):
    return 1+int(x>0)-int(x<0)


def packed(n,total):
    return n+128*total


def public_score(x,y,z,a,b):
    def mean(state):
        return F(state>>7,state%128)-1088
    g=mean(x)
    return 4*g+a*(mean(y)-g)+b*(mean(z)-g)


class Engine:
    def __init__(self,folder):
        raw=(folder/"manifest.json").read_bytes()
        check(pin(raw)==CODE and (HERE/"sense_kernel.json").read_bytes()==raw,"kernel registration")
        lock=json.loads(raw)
        item=lock["artifacts"]["sense_cells"]
        check(digest(HERE/item["source"])==item["source_sha256"],"source")
        self.fds=[]
        f=sealed_load(folder/"sense_cells.so",item,self.fds,lock["arguments_u64"])
        self.functions={name[6:]:v for name,v in f.items()}
        self.calls=Counter()

    def close(self):
        for fd in self.fds:
            os.close(fd)
        self.fds.clear()

    def call(self,op,*args):
        self.calls[op]+=1
        ret=self.functions[op](*args)
        check(ret!=INVALID,op)
        return ret

    def context(self,values,t,scale):
        first=values[t-2]-values[t-3]
        second=values[t-1]-values[t-2]
        risk=metric(second,scale)
        actual=self.call("context",risk,sign(first),sign(second))
        check(actual==int(first*second>0)+2*int(risk>=256),"context")
        return actual

    def score(self,states,phase,event,a,b):
        g=states[0]
        p=states[1+phase]
        c=states[8+event] or g
        raw=self.call("predict",g,p,c,a,b)
        bit=self.call("control",raw)
        return bit

    def credit(self,values,t,scale):
        free=metric(values[t+1]-values[t-1],scale)
        charged=metric(values[t+1]-values[t],scale)
        code=self.call("credit",free,charged)
        check(code==free-charged+1024,"credit")
        return code

    def add(self,states,t,event,code):
        for i in (0,1+t%7,8+event):
            prior=states[i]
            updated=self.call("memory",prior,code)
            check(updated==prior+1+128*code,"memory")
            states[i]=updated

    def choose(self,values,first):
        champion=first
        for k,v in enumerate(values):
            margin=self.call("pick",values[champion]+(1<<29),v+(1<<29))
            check(margin==int(v>values[champion]),"strict gain")
            if margin:
                champion=k
        check(values[champion]==max(values),"champion")
        return champion

    def action(self,last,packet):
        flag=int(packet is not None)
        paid=0 if packet is None else int.from_bytes(packet,"little",signed=True)+BIAS
        actual=self.call("action",last+BIAS,paid,flag)
        check(actual==(paid if flag else last+BIAS),"ACT")
        return actual-BIAS

    def verify(self,prior,acted,order,received):
        gain=self.call("verify",prior,acted,order,received)-1088
        check(gain==prior-acted-64*order,"VERIFY")
        return gain


def test(api):
    rng=random.Random(891127)
    boundary=[0,1,2,127,255,256,257,512,960,1023,1024]
    for cost,x,y in product(boundary,range(3),range(3)):
        check(api.call("context",cost,x,y)==int((x-1)*(y-1)>0)+2*(cost>=256),"perceive")
    for a,b in product(boundary,boundary):
        check(api.call("credit",a,b)==1024+a-b,"credit")
        api.verify(a,b,1,8)
        api.verify(a,a,0,0)
    for n in range(63):
        for total in {0,2048*n,n,1024*n}:
            for code in [0,1,1024,1088,2048]:
                check(api.call("memory",packed(n,total),code)==packed(n+1,total+code),"state")
    for _ in range(2500):
        def draw():
            n=rng.randrange(1,64)
            tot=rng.choice([0,2048*n,1088*n,rng.randint(0,2048*n)])
            return packed(n,tot)
        g,p,c=draw(),draw(),draw()
        for a,b in product(range(5),repeat=2):
            score=public_score(g,p,c,a,b)
            desired=score*(g%128)*(p%128)*(c%128)
            value=api.call("predict",g,p,c,a,b)
            check(value-ORIGIN==desired and api.call("control",value)==int(score>0),"signed margins")
    for x,y in product([-BIAS,0,BIAS],repeat=2):
        check(api.action(x,None)==x and api.action(x,y.to_bytes(8,"little",signed=True))==y,"delivery")
    for i in range(16):
        check(api.choose([1]*16,i)==i,"retain ties")
    good=packed(1,1024)
    invalid={"predict":[(0,good,good,0,0),(good,good,good,5,4),(good,64,good,0,0),
                        (good,good,packed(1,2049),1,2),(INVALID,good,good,0,0)],
             "control":[(2*ORIGIN+1,)],"context":[(1025,0,0),(0,3,0)],"memory":[(63,1),(0,2049),(128,0)],
             "pick":[(0,2**30+1)],"action":[(1,1,0),(1,2*BIAS+1,1),(0,0,2)],
             "verify":[(0,0,1,0),(0,0,0,8),(1,0,0,0)],"credit":[(1025,0),(0,INVALID)]}
    for key,items in invalid.items():
        check(all(api.functions[key](*item)==INVALID for item in items),"domain "+key)
    return dict(calls=dict(api.calls),valid=sum(api.calls.values()),invalid=sum(map(len,invalid.values())),
                source=digest(Path(__file__)),manifest=CODE)


if __name__=="__main__":
    machine=Engine(Path(sys.argv[1]).resolve())
    try:
        print(json.dumps(test(machine),sort_keys=True,indent=2))
    finally:
        machine.close()
