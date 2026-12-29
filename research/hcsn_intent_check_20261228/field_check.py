"""Independent BANKING77 front end and scalar grid. The benchmark package is not imported."""
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from math import factorial
from pathlib import Path
import re
import numpy as np

Q = 1<<29
SIZES = {'0.1B':1024,'0.5B':2048,'1B':2560}
TABLES = {'program.tsv':'d7ec1d30b0ccc9e0c0bc6831a46d0abffe087917b3e481e199d606fac13a8a50',
          'vocabulary.tsv':'3699ca30b7abc5e946ba5e916f0223b4f17688c4c6bb5d1767a1b8f88e066c17'}


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def digest(a):
    return sha256(a.tobytes(order='C')).hexdigest()


def tokens(s):
    return tuple(t for t in re.split('[^a-z0-9]+',s.lower().translate({39:None,8217:None})) if t)


def table(folder,name):
    raw = (folder/name).read_bytes()
    check(sha256(raw).hexdigest()==TABLES[name],'table pin')
    return [line.split('\t') for line in raw.decode().splitlines()]


@dataclass
class Field:
    phrases:dict
    terms:tuple
    ids:dict
    core:np.ndarray
    weight:np.ndarray
    offset:np.ndarray
    links:tuple

    @classmethod
    def read(cls,folder):
        words = table(folder,'vocabulary.tsv')
        ids = {k:i for i,(k,_) in enumerate(words)}
        check(len(ids)==len(words)==73,'concept count')
        phrases = {}
        terms = []
        for i,(_,items) in enumerate(words):
            for item in items.split('|'):
                seq = tokens(item)
                check(seq,'empty match')
                phrases.setdefault(seq[0],[]).append((seq,i))
                terms.append(seq)
        core = np.zeros((77,73),dtype=np.int32)
        weights = np.zeros_like(core)
        offset = np.empty(77,dtype=np.int32)
        rows = table(folder,'program.tsv')
        check(len(rows)==77,'class count')
        for i,(row,required,options) in enumerate(rows):
            req = [ids[s] for s in required.split()]
            n = len(req)
            check(i==int(row) and len(set(req))==n and n in [1,2],'core')
            offset[i] = -5*n
            core[i,req] = 2//n
            weights[i,req] = 14-2*n
            for mod in options.split():
                name,amount = mod.split(':')
                a = ids[name]
                check(weights[i,a]==0,'modifier')
                weights[i,a] = int(amount)
        links = tuple((ids[a],ids[b]) for a,b in [('atm','withdraw'),('cheque','cash')])
        return cls(phrases,tuple(terms),ids,core,weights,offset,links)

    def encode(self,streams,closed=True):
        m = np.zeros((len(streams),73),dtype=np.int32)
        for j,seq in enumerate(streams):
            for start,t in enumerate(seq):
                for phrase,i in self.phrases.get(t,[]):
                    if seq[start:start+len(phrase)]==phrase:
                        m[j,i] = 1
        if closed:
            for src,dst in self.links:
                m[:,dst] |= m[:,src]
        return m

    def code(self,m):
        check(m.shape[1:]==(73,) and np.isin(m,(0,1)).all(),'indicator domain')
        return m@self.weight.T+self.offset,m@self.core.T

    def possibilities(self):
        # Per-class over-approximation ignoring text grammar, while imposing both implications.
        used = set(sum(self.links,()))
        chunks = [[(),(b,),(a,b)] for a,b in self.links]+[[(),(i,)] for i in range(73) if i not in used]
        domains = []
        for j in range(77):
            reached = {(int(self.offset[j]),0)}
            for chunk in chunks:
                adds = {(sum(int(self.weight[j,i]) for i in pos),sum(int(self.core[j,i]) for i in pos))
                        for pos in chunk}
                reached = {(v+a,t+b) for v,t in reached for a,b in adds}
            domains.append(reached)
        return domains


def expanded(m):
    # The first coordinate is a constant. The final coordinate completes the norm.
    return np.column_stack([np.ones(len(m)),m,np.sqrt(74.-m.sum(axis=1))])


def affine_grid(u,c):
    vals = np.stack((u,-u),axis=-1).astype(float)/40
    tau = np.repeat((2*c-2.5)[...,None],2,axis=-1)
    return vals.astype('<f4'),tau.astype('<f4')


def boundary(d,t):
    """Recorded F32 instruction order for the first step, both initial states equal to 1/2."""
    dist = .825-d
    x = np.maximum(dist,0.)
    z = np.exp(-x)
    ctrl = -np.expm1(-x)
    p = (469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z)
    call = np.clip(ctrl**2*p + (640/3711)*(x*z**4-ctrl),0,1)
    put = np.clip((1+3*x)*np.exp(-3*x),0,1)
    h = np.where(d<=.825,(.625+.5*x)*z*z,1-.375*np.exp(2*np.minimum(dist,0)))
    dt = .05+.95/(1+np.exp(-t))
    lam = .5+h
    z0 = .5/lam
    step = (lam-.75)*dt
    close = abs(step)<1e-4
    quotient = -np.expm1(-step)/np.where(close,1.,step)
    approx = 1+step*(-.5+step*(1/6-step/24))
    decay = np.exp(-.75*dt)
    interp = .1875*h*dt*decay*np.where(close,approx,quotient)
    target = (3*call+9*put+4*z0*h)/16
    add = -np.expm1(-.75*dt)*target-interp*z0
    return 6*(.5*decay+.5*interp+add-.375)


def pair(d,t):
    z = boundary(d,t)
    return z[...,0]-z[...,1]


def f29(num,den):
    return round(Fraction(num,den)*Q)


def rounded(a,b):
    return np.right_shift(a*b+Q//2,29)


def series(x):
    # Degree ten minimises duplication with the assembly's literal coefficients.
    y = f29(1,factorial(11))
    for k in range(10,0,-1):
        y = f29(1,factorial(k))-rounded(x,y)
    return y


def decay29(magnitude):
    a = (magnitude+8)>>4
    value = Q-rounded(a,series(a))
    for _ in range(4):
        value = rounded(value,value)
    return value


def compute29(d,t):
    # Integer arithmetic rederived from the first-step equations, using rational coefficients.
    v = f29(33,40)-np.rint(d.astype(float)*Q).astype(np.int64)
    b = np.rint(t.astype(float)*Q).astype(np.int64)
    mul = rounded
    positive = v>=0
    y = np.maximum(v,0)
    e = decay29(abs(v))
    u = mul(e,e)
    hit = np.where(positive,mul(f29(5,8)+mul(y,Q//2),u),Q-mul(f29(3,8),u))
    e = np.where(positive,e,Q)
    u = np.where(positive,u,Q)
    gap = Q-e
    part = mul(2*Q+e,f29(469,2474))+mul(3*Q+2*e+u,f29(2944,11133))
    call = mul(part,mul(gap,gap))+mul(f29(640,3711),mul(y,mul(u,u))-gap)
    put = np.minimum(Q,mul(mul(e,u),Q+3*y))
    level = Q*Q//(Q+decay29(abs(b)))
    dt = f29(1,20)+mul(f29(19,20),np.where(b<0,Q-level,level))
    steady = (Q*Q//2)//(hit+Q//2)
    target = (3*np.clip(call,0,Q)+9*put+4*mul(hit,steady))//16
    decay = decay29(mul(dt,f29(3,4)))
    mix = mul(f29(3,16),hit)
    for factor in [dt,decay,series(mul(dt,hit-Q//4))]:
        mix = mul(mix,factor)
    response = 3*(mix+decay)+6*(mul(Q-decay,target)-mul(mix,steady))-f29(9,4)
    return response[...,0]-response[...,1]


def modes(d):
    index = np.arange(d)[:,None]
    columns = np.arange(773,848)[None,:]
    u = np.cos(np.pi/d*(index+.5)*columns)*np.sqrt(2/d)
    u[(((2*index+1)*columns)%(2*d))==d] = 0.
    return u


def bias(name):
    if name=='drive':
        return np.float32(0)
    check(name=='time','channel')
    return np.float32(np.log((.91-.05)/(1.-.91))-4)


def replay(patch,k,mask):
    """Read only six installed F32 row blocks. Rebuild the CPU activations independently."""
    d = SIZES[k]
    h = (np.sqrt(d/75)*expanded(mask)@modes(d).T).astype('<f4')
    h /= np.sqrt(np.mean(h*h,axis=1,keepdims=True)+1.e-6)
    out = {}
    for name in ['drive','time']:
        w = np.fromfile(patch/k/(name+'.f32'),'<f4').reshape(154,d)
        out[name] = (h@w.T+bias(name)).reshape(-1,77,2)
    return out
