"""Joint Q24 clock and event action. Register readback still controls publication."""
import ctypes as ct
from itertools import product
from pathlib import Path
import sys

from artifact_set import build_pinned
from event_kernel import H,Native,Pair
from pair_peer import image,check
from replay import HERE,read,same

LIB="d1dcc6cd1900c07c5de86e6b9048f3d32647087d728e8cf87a25b2ebf5c0dd13"
ALWAYS=2*H+1
MASK=(1<<29)-1
INVALID=(1<<64)-1


class Joined(Native):
    def __init__(self,reg,time,gate,merged):
        super().__init__(reg,time,gate)
        same((merged/"manifest.json").read_bytes(),(HERE/"event_fused.json").read_bytes(),"manifest")
        meta=read("event_fused.json")["artifacts"]["event_step"]
        same(meta["elf"],LIB,"joint kernel")
        self.joint=image(merged/"event_step.so",meta,"event_step",self.fds)
        self.joint.argtypes=[ct.c_uint64]*6
        self.count.append(0)
        self.text+=meta["text_bytes"]


def unpack(out):
    check(out<1<<59 and (out&MASK)<=2*H and ((out>>29)&MASK)<=2*H,"packed output")
    return bool(out>>58),(out&MASK)-H,((out>>29)&MASK)-H


def boundaries(api):
    points=(-H,1-H,-1,0,1,H-1,H)
    total=bad=0
    for x,m,z,w,t,r in product(points,points,points,points,(1,2,3,7,14,15),(0,1,H-1,H,2*H-1,2*H,ALWAYS)):
        actual=unpack(api.joint(x+H,m+H,z+H,w+H,t,r))
        write=(r==ALWAYS) or api.event(x,m,r)
        same(actual,(write,api.trace(z,x if write else m,t),api.trace(w,z,t)),"joint boundaries")
        total+=1
    for i,values in enumerate([[2*H+1,INVALID]]*4+[[0,16,INVALID],[ALWAYS+1,INVALID]]):
        for v in values:
            args=[0,0,0,0,1,0]
            args[i]=v
            same(api.joint(*args),INVALID,"invalid input")
            bad+=1
    return total,bad


def run(api,x,choice,joint):
    mode,opt,tau=choice
    check(mode in ("every","event","periodic"),"mode")
    pair=Pair(api)
    history=[]
    z=w=0
    for i,v in enumerate(x):
        if not i:
            z=pair.advance(True,v)
            history.append((z,z,0,1,5))
            continue
        event=mode=="event"
        scheduled=mode=="every" or (mode=="periodic" and i%opt==0)
        if joint:
            radius=opt if event else ALWAYS if scheduled else 2*H
            write,next_z,next_w=unpack(api.joint(v+H,pair.latest+H,z+H,w+H,tau,radius))
            projected=v if write else pair.latest
            latest=pair.advance(write,v)
            same(latest,projected,"observed value")
            z,w=next_z,next_w
        else:
            write=bool(api.gate(v+H,pair.latest+H,opt)) if event else scheduled
            latest=pair.advance(write,v)
            z,w=api.temporal(z+H,latest+H,tau,1)-H,api.temporal(w+H,z+H,tau,1)-H
        calls=(3 if joint else 4+event)+2*int(write)
        history.append((latest,z,w,int(write),calls))
    return history,pair.history.hexdigest()


if __name__=="__main__":
    compiler,folder=[Path(arg).resolve() for arg in sys.argv[1:]]
    info=build_pinned(compiler,folder,{"event_step":"event_step"},{"event_step":6},{"event_step":LIB})
    print(info["artifacts"]["event_step"]["text_bytes"])
