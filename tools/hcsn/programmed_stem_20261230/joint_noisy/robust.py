"""Install and use a one-error selector as additional rows of the same layer."""
import sys
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_expiry')]
from policy import build
from field import Program,START,COUNT,encode,check,Probe
CONTROL=832
CELLS=1260
SLOTS=800
def cover(z,o):
    possible=z|o
    check(0<possible<65536)
    return ((possible&-possible).bit_length()-1)+16*(possible.bit_length()-1)

def extend(base):
    bits=base.bits.copy()
    check(not bits[START+CONTROL:].any())
    words=base.words.copy()
    r,nodes=build()
    check(r==8 and len(nodes)==135 and CONTROL+3*len(nodes)<CELLS)
    for i,(z,o,k,no,yes,r) in enumerate(nodes):
        s=CONTROL+3*i
        words[s:s+3]=[k|((no+1)<<4)|((yes+1)<<12)|(r<<20),z,o]
    for c in range(COUNT):
        words[CELLS+c]=(1<<24)|(c<<8)
        words[SLOTS+c]=(int(words[SLOTS+c])&~255)|240
    bits[START:]=encode(words)
    return bits

class Robust(Program):
    def state(self,c):
        check(type(c) is int and 0<=c<COUNT)
        a=int(self.words[CELLS+c])
        check(a>>8==65536+c)
        i=a&255
        check(i<135)
        off=CONTROL+3*i
        control,z,o=map(int,self.words[off:off+3])
        check(not z&o and self.index(c)==cover(z,o))
        return control,z,o
    def ask(self,c):
        code,z,o=self.state(c)
        k=code&15
        if not k:
            check((z|o).bit_count()==1)
            return None
        return Probe(self.version,self.epoch,c,k)
    def propose(self,feedback):
        check(len(feedback)>0)
        slots=set()
        w=self.words.copy()
        for req,bit in feedback:
            check(type(req) is Probe and type(bit) is bool)
            c=req.context
            check(all(type(v) is int for v in (c,req.age,req.epoch)))
            check(c not in slots and self.ask(c)==req)
            slots.add(c)
            command=self.state(c)[0]
            nx=((command>>(12 if bit else 4))&255)-1
            check(0<=nx<135)
            w[CELLS+c]=(w[CELLS+c]&~255)|nx
            off=CONTROL+3*nx
            w[SLOTS+c]=(w[SLOTS+c]&~255)|cover(int(w[off+1]),int(w[off+2]))
        new=self.bits.copy()
        new[START:]=encode(w)
        return new

def evolve(p,observations):
    # Independently enumerate the posterior from the current state. Only allow typed slots.
    new=Robust(p.propose(observations),p.epoch+1)
    touched={q.context for q,_ in observations}
    allowed={START+j+c for c in touched for j in (CELLS,SLOTS)}
    delta=np.flatnonzero((new.bits!=p.bits).any(1))
    check(set(delta)<=allowed and np.array_equal(p.bits[:,8:],new.bits[:,8:]))
    for req,bit in observations:
        c=req.context
        command,z,o=p.state(c)
        target=[0,0]
        for d in range(16):
            previous=0 if (z>>d)&1 else 1 if (o>>d)&1 else 2
            loss=previous+int((d>=req.age)!=bit)
            if loss<2:target[loss]|=1<<d
        after,u,v=new.state(c)
        check(target==[u,v] and command>>20==(after>>20)+1)
    return new
