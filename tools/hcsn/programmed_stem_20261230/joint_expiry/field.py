"""A finite active learner. Lapse feedback is a single Boolean per typed probe."""
from dataclasses import dataclass
from hashlib import sha256
import numpy as np

SIZE=2560
START=1024
COUNT=32
SCALE=1<<20
CODES=('retry','done','expired_or_missing','unknown')

def check(ok):
    if not ok:raise ValueError('wrong model, context, generation, response or interval')
def h(b):return sha256(b).hexdigest()

def encode(rows):
    return ((rows[:,None]>>np.arange(28))&1).astype('u1')

def compile_base():
    # Each word addresses a bounded arithmetic operation or a weight in Q20.
    w=np.zeros(SIZE,dtype='i8')
    for u in range(16):
        for l in range(u+1):
            j=l+16*u
            cut=lambda k:3<<(18-k)
            q=(l+u+1)//2
            yes=q+16*u
            no=l+16*(q-1) if l!=u else j
            w[START+j]=q|(yes<<4)|(no<<12)|(int(l!=u)<<20)|(1<<21)
            w[START+256+j]=(cut(l)+cut(u))//2
            w[START+512+j]=cut(l)//2
    # Seven non-negative gains. Signed pulses use separate coordinates.
    w[START+768:START+775]=[SCALE,SCALE,SCALE//2,SCALE//2,SCALE,SCALE,1]
    for c in range(COUNT):w[START+800+c]=(1<<20)|(c<<8)|(15<<4)
    return encode(w)

def identity(bits):
    return h(np.packbits(bits[START:],bitorder='little').tobytes())

@dataclass(frozen=True)
class Probe:
    parent:str
    epoch:int
    context:int
    age:int

class Program:
    def __init__(self,bits,epoch):
        check(type(epoch) is int and epoch>=0)
        check(bits.shape==(SIZE,28) and bits.dtype==np.uint8 and int(bits.max())<=1)
        self.epoch=epoch
        self.bits=np.frombuffer(bits.tobytes(),'u1').reshape(SIZE,28)
        self.version=identity(self.bits)
        words=(self.bits[START:]@(1<<np.arange(28)))
        self.words=np.frombuffer(words.astype('<i8').tobytes(),'<i8')
        for i in range(COUNT):self.index(i)
    def index(self,c):
        check(type(c) is int and 0<=c<COUNT)
        raw=int(self.words[800+c])
        check(raw>>8==4096+c)
        j=raw&255
        check(self.words[j]>>21==1)
        return j
    def ask(self,c):
        code=int(self.words[self.index(c)])
        if not (code>>20)&1:return None
        return Probe(self.version,self.epoch,c,code&15)
    def propose(self,observations):
        check(len(observations)>0)
        changed=set()
        w=self.words.copy()
        for req,alive in observations:
            check(type(req) is Probe and type(alive) is bool)
            c=req.context
            check(all(type(k) is int for k in (req.epoch,c,req.age)))
            check(req==self.ask(c) and c not in changed)
            ident=self.index(c)
            spec=int(self.words[ident])
            nxt=(spec>>(4 if alive else 12))&255
            w[800+c]=(w[800+c]&~255)|nxt
            changed.add(c)
        z=self.bits.copy()
        z[START:]=encode(w)
        return z
    def weights(self,c):
        j=self.index(c)
        gain=self.words[768:772].astype('f4')/np.float32(SCALE)
        return np.array([[gain[0],0,0],[0,gain[1],0],
                     [0,0,self.words[256+j]/SCALE],[gain[2],gain[3],self.words[512+j]/SCALE]],'<f4')

def verify_transition(parent,child,observations):
    # Cross-check without trusting the model's branch table, version, or proposed changed rows.
    check(type(parent) is Program and type(child) is Program and child.epoch==parent.epoch+1)
    allowed={}
    for req,yes in observations:
        check(type(req) is Probe and type(yes) is bool)
        c=req.context
        j=parent.index(c)
        l,u=j%16,j//16
        check(l<u and c not in allowed and req==Probe(parent.version,parent.epoch,c,(l+u+1)//2))
        permitted=(req.age,u) if yes else (l,req.age-1)
        iid=child.index(c)
        check((iid%16,iid//16)==permitted)
        allowed[c]=permitted
    diff=np.flatnonzero((parent.bits!=child.bits).any(1))
    check(bool(allowed) and set(diff)=={START+800+c for c in allowed})
    check(np.array_equal(child.bits[diff,8:],parent.bits[diff,8:]))
    return len(diff)

class Trace:
    """One program and one context per episode. A host must supply explicit receipt events."""
    def __init__(self,p,c,native):
        self.w=p.weights(c).astype('f8')
        self.gains=p.words[772:774]/SCALE
        self.shift=int(p.words[774])
        self.native=native
        self.z=np.zeros(2)
        self.version=p.version,p.epoch,c
    def step(self,p,c,obs,elapsed):
        check(type(c) is int and (p.version,p.epoch,c)==self.version)
        check(type(obs) is int and obs in (-1,0,1))
        check(type(elapsed) is int and 0<=elapsed<=1000000)
        zero=np.zeros(2)
        rate=0. if obs else np.ldexp(1.,-min(self.shift*elapsed,1075))
        drive=np.array([obs<0,obs>0],dtype='f8')*self.gains
        b,_=self.native.step(self.z,zero,dict(db=np.full(2,rate),g=zero,rb=drive,da=zero,ra=zero))
        scores=self.w@np.r_[b,1.]
        check(np.isfinite(scores).all())
        self.z=b
        return int(scores.argmax())
