"""HIA memory writes with a frozen context veto. No learner has effect rights."""
import csv
import ctypes as ct
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
from candidate_image import Candidate,Streams
from event_data import Q,H,fixed
from event_kernel import Pair
from event_fit import Targets,ident
from fused_step import INVALID,unpack
from pair_peer import image
from replay import HERE,digest,read,same
from write_adjoint import forecast,sign

BASE=1<<29
LIB="b18b66890f185622b9b729101a8593476fbd4991a897c34c034ade82bd226bde"
INPUTS=read("offspring_inputs.json")
WAVES=("E","F","G")
MODES=("direct","every","periodic","event")


def data(root,key,phase):
    r=INPUTS[key]
    path=root/r["package"]/(key+".csv")
    same(digest(path),r["raw"],"pinned source")
    lines=path.read_bytes().splitlines()
    same(len(lines)-1,r["rows"],"source length")
    n=min(r["rows"],640)
    a,b=2*n//5,7*n//10
    stop={"fit":b,"test":n}[phase]
    raw=[F(row[r["field"]]) for row in csv.DictReader(s.decode() for s in lines[:stop+1])]
    same(len(raw),stop,"observations")
    low=min(raw[:a])
    span=max(raw[:a])-low
    if span<=0:
        raise ValueError("constant A")
    truth=[(v-low)/span-F(1,2) for v in raw]
    values=[fixed(y.numerator*Q,y.denominator) for y in truth]
    x=[min(H,max(-H,v)) for v in values]
    return x,truth,dict(n=n,a=a,b=b,period=r["period"],clipped=sum(v!=w for v,w in zip(values,x)))


class Native(Streams):
    def __init__(self,package,extension):
        parent=Candidate(package)
        super().__init__(parent)
        self.owner=parent
        same((extension/"manifest.json").read_bytes(),(HERE/"offspring_kernel.json").read_bytes(),"manifest")
        item=read("offspring_kernel.json")["artifacts"]["offspring_step"]
        same(item["elf"],LIB,"extension")
        same(item["source_sha256"],digest(HERE/"offspring_step.hepta"),"HIA source")
        self.fn=image(extension/"offspring_step.so",item,"offspring_step",parent.owned)
        self.fn.argtypes=[ct.c_uint64]*6
        self.count.append(0)

    def advance(self,x,m,z,w,p,tau,radius,mask):
        self.count[4]+=1
        ret=self.fn(x+H,m+H,z+H,w+H+BASE*(p+H),tau,radius+BASE*mask)
        return unpack(ret)


def category(x,m,z,p,radius):
    diff=x-m
    return int(abs(diff)>2*radius)+2*int(diff*(x-p)<=0)+4*int(diff*(z-m)>0)


def update(x,m,z,w,p,tau,radius,mask):
    eligible=abs(x-m)>radius
    buy=eligible and not ((mask>>category(x,m,z,p,radius))&1)
    n=tau*z+(x if buy else m)
    k=tau*w+z
    return buy,sign(n)*(abs(n)//(tau+1)),sign(k)*(abs(k)//(tau+1))


def bounds(api):
    n=bad=0
    seen=set()
    grid=(-H,-1,0,1,H)
    for x,m,z,p,tau,r in product(grid,grid,grid,grid,(1,3,7,15),(0,1,H//2,H,2*H)):
        w=-z
        index=category(x,m,z,p,r)
        if abs(x-m)>r:
            seen.add(index)
        for mask in (0,255,1<<index,255^(1<<index)):
            actual=api.advance(x,m,z,w,p,tau,r,mask)
            same(actual,update(x,m,z,w,p,tau,r,mask),"context and clock")
            if not mask:
                same(actual,unpack(api.joint(x+H,m+H,z+H,w+H,tau,r)),"original gate")
            n+=1
    same(seen,set(range(8)),"classes")
    out=2*H+1
    for i,options in enumerate([[out,INVALID]]*3+[[out,BASE*out,INVALID],[0,16,INVALID],[out,256*BASE,INVALID]]):
        for test in options:
            args=[0,0,0,0,1,0]
            args[i]=test
            same(api.fn(*args),INVALID,"invalid field")
            bad+=1
    return dict(valid=n,invalid=bad,old=n//4)


def run(api,x,plan,mask):
    _,r,tau=plan["option"]
    regs=Pair(api)
    m=z=regs.advance(True,x[0])
    w=0
    rows=[(m,z,w,1)]
    for i,v in enumerate(x[1:],1):
        action=api.advance(v,m,z,w,x[i-1],tau,r,mask)
        same(action,update(v,m,z,w,x[i-1],tau,r,mask),"native update")
        buy,z,w=action
        expected=v if buy else m
        m=regs.advance(buy,v)
        same(m,expected,"authoritative memory")
        rows.append((m,z,w,int(buy)))
    pred=[forecast(v,m,z,plan["weights"]) for v,(m,z,_,_) in zip(x,rows,strict=True)]
    return rows,pred,regs.history.hexdigest()


def rate(target,pred,calls,scale,start,end):
    positions=end-start-4
    loss=target.loss(pred,start,end)/scale
    total=loss+F(calls,200*positions)
    return dict(loss=str(loss),bill=str(total),calls=calls,prediction=ident(pred[start:end-4]))


def score(target,pred,rows,scale,start,end):
    flags=[row[3] for row in rows[start:end-4]]
    return dict(**rate(target,pred,3*len(flags)+2*sum(flags),scale,start,end),
                writes=sum(flags),actions=ident(flags))


if __name__=="__main__":
    import sys
    print(json.dumps(bounds(Native(*(Path(p).resolve() for p in sys.argv[1:]))),sort_keys=True))
