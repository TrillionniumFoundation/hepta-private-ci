"""Fixed-table add/remove experiment. Only mechanism output is public for nonpublic inputs."""
import os
for v in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']:os.environ[v]='1'
from fractions import Fraction as F
from pathlib import Path
from itertools import product
import hashlib,json,math,secrets
import numpy as np

D=Path(__file__).resolve().parent
R=D.parent if (D.parent/'channel').is_dir() else D.parent/'r20'
MAX=64
SLOTS=4
DEN=(128,64,32)
RADIX=148*1024*14+1
assert not (RADIX**3>=2**64 or RADIX**2*148*1024>=2**63)
def load():
    raw=(R/'channel/balanced.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='d683dc1ed658550803e55411eeb7c2d9762ae1650f0b34dc57d4da363fcf413f'
    j=json.loads(raw)
    assert j['radix']==RADIX
    return np.asarray(j['counts'],dtype=np.int64),j

def validate(c):
    # The finite simulation rejects invalid fixtures. For private use, enforce the
    # domain locally and silently map out-of-domain contributions to the empty slot.
    assert c.shape==(SLOTS,6,6) and c.dtype==np.int64
    assert np.all(c>=0) and np.all(c<=MAX) and np.all(c.sum((1,2))<=MAX)

def partitions(k):
    if k==1:yield (0,);return
    for p in partitions(k-1):
        for j in range(max(p)+2):yield p+(j,)
BOOK=np.array([p for p in partitions(6) if max(p)==3])
MASKS=((BOOK[:,:,None]==np.arange(4)[None,None,:]).astype('int64')*2**np.arange(6)[None,:,None]).sum(1)
MEMBERS=((np.arange(64)[:,None]>>np.arange(6))&1)
assert BOOK.shape==(65,6)
def weight(c):
    """Original row normalization and stable largest remainders, after clamping."""
    c=c.clip(min=0)
    h=c.sum(2)
    c+=np.eye(6,dtype='int64')[None,:,:]*(h==0)[:,:,None]
    h=c.sum(2)[:,:,None]
    n,r=np.divmod(c*1024,h)
    k=1024-n.sum(2)[:,:,None]
    n+=np.argsort(np.argsort(-r,axis=2,kind='stable'),axis=2)<k
    assert np.all(n.sum(2)==1024)
    return n

class Public:
    def __init__(self):
        d=json.loads((D/'fixture.json').read_bytes())
        u=np.asarray(d['train'],dtype=np.int64)
        self.value=(u[:,:,1]*RADIX-u[:,:,3])*RADIX-u[:,:,2]
        self.dev=np.asarray(d['dev'],dtype=np.int64)
        eye=np.eye(6,dtype=np.int64)
        self.rules=self.best(np.stack([eye,eye+eye[np.arange(6)^1]]))
    def best(self,c):
        # For each block of the partition, optimize action independently.
        s=weight(c).transpose(0,2,1)@self.value
        score=MEMBERS@s
        win=score.max(2)[:,MASKS].sum(2).argmax(1)
        pick=MASKS[win[:,None],BOOK[win]]
        return np.take_along_axis(score.argmax(2),pick,axis=1)
    def votes(self,c):
        validate(c)
        s=weight(c).transpose(0,2,1)@self.value
        a,b=[s[:,np.arange(6),r].sum(1) for r in self.rules]
        return np.where(c.sum((1,2))==0,0,(b>a).astype(int)-(b<a).astype(int))
    def test(self,actions):
        return self.dev[np.arange(6)[None,:],:,actions,:].sum(1)

def odds(d):
    assert d in DEN
    return F(d-1,d)**MAX

def prob(s,a):
    """Exact probability of selecting rule B at signed aggregate s."""
    s=int(s)
    return (1-a**s/2 if s>0 else a**(-s)/2)

def coin(p):
    return int(secrets.randbelow(p.denominator)<p.numerator)

def local_probability(v,a):
    b=[F(1)]
    for k in v:
        p=prob(k,a)
        b=[i*(1-p)+j*p for i,j in zip(b+[0],[0]+b)]
    assert len(b)==5 and sum(b)==1
    return sum(b[3:])+b[2]/2

def slots(v):
    v=tuple(v)
    if len(v)!=SLOTS or not all(x in (-1,0,1) for x in v):raise ValueError('vote')
    return tuple(map(int,v))

def release_vote(v,d,local=False):
    """Reference only, run inside the curator or send one randomized bit per fixed slot."""
    v=slots(v)
    a=odds(d)
    if not local:return coin(prob(sum(v),a))
    total=sum(coin(prob(x,a)) for x in v)
    return coin(F(1,2)) if total==2 else int(total>2)

def geometric(d):
    n=0
    while secrets.randbelow(d):n+=1
    return n

def release_counts(c,d):
    """Central reference with unbounded integer arithmetic. Publish this output alone."""
    validate(c)
    if d not in DEN:raise ValueError('unknown budget')
    return [[int(x)+geometric(d)-geometric(d) for x in row] for row in c.sum(0)]

def tail(j,a):
    """P(Z>=j), Z is difference of two independent geometric(a) draws."""
    return a**j/(1+a) if j>=0 else 1-a**(1-j)/(1+a)

def threshold(a,alpha=F(1,20)):
    h=1
    while tail(h,a)>alpha:h+=1
    return h

def release_certified(v,d,alpha=F(1,20)):
    """Publish only a bit. A positive bit rejects a nonpositive fixed vote margin."""
    if not 0<alpha<1:raise ValueError('alpha')
    v=slots(v)
    a=odds(d)
    def draw():
        n=0
        while coin(a):n+=1
        return n
    return int(sum(v)+draw()-draw()>=threshold(a,alpha))
