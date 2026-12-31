"""Direct transition table, whole-history oracle and explicit causal QKV/FFN controls."""
from functools import lru_cache
import itertools
import math
import numpy as np
from model import validate, bipolar, require


def horizon(c):
    return (5*c+3)%16


def prefer(low,high):
    if high in (0,1):
        return high
    if low in (0,1):
        return low
    return 3 if 3 in (low,high) else 2


def oracle(events):
    # Intentionally retains the unabridged record. Time of the first write always controls.
    history = {i:[] for i in range(64)}
    time = 0
    answers = []
    for c,g,r,dt in events:
        validate(c,g,r,dt)
        time += dt
        if r:
            history[2*c+g].append((time,r))
        out = []
        for i in (0,1):
            row = history[2*c+i]
            seen = {a for _,a in row}
            writes = seen & {1,2}
            if 4 in seen or len(writes)>1:
                value = 2
            elif not writes:
                value = 3 if 3 in seen else 2
            elif time-min(t for t,a in row if a in writes)>horizon(c):
                value = 2
            else:
                value = min(writes)-1 if 3 in seen else 3
            out.append(value)
        answers.append(prefer(*out))
    return answers


def local(l,s,r,dt):
    # State 0 empty, 1 dead, 2 early acknowledgement. The four live bands encode
    # pending -, pending +, ready -, ready +. Age runs from zero through l.
    if s == 1 or r == 4:
        return 1
    if s <= 2:
        if r in (1,2):
            return 3+((2 if s == 2 else 0)+r-1)*(l+1)
        return 2 if r==3 else s
    band,age = divmod(s-3,l+1)
    if age+dt>l or (r in (1,2) and r-1 != band%2):
        return 1
    return 3+(band|2 if r==3 else band)*(l+1)+age+dt


def decode(l,s):
    if s<=1:
        return 2
    if s==2:
        return 3
    band = (s-3)//(l+1)
    return 3 if band<2 else band-2


class Table:
    def __init__(self):
        self.age = np.zeros((16,67,17),'u1')
        self.update = np.zeros((16,67,5),'u1')
        self.read = np.zeros((16,67),'u1')
        self.order = np.array([[prefer(i,j) for j in range(4)] for i in range(4)],'u1')
        self.terms = np.repeat([horizon(c) for c in range(32)],2).astype('u1')
        for l in range(16):
            for s in range(4*l+7):
                self.age[l,s] = [local(l,s,0,t) for t in range(17)]
                self.update[l,s] = [local(l,s,r,0) for r in range(5)]
                self.read[l,s] = decode(l,s)
        self.reset()

    def reset(self):
        self.state = np.zeros(64,'u1')

    def step(self,c,g,r,dt):
        validate(c,g,r,dt)
        self.state = self.age[self.terms,self.state,min(dt,16)]
        i = 2*c+g
        self.state[i] = self.update[self.terms[i],self.state[i],r]
        x,y = self.read[self.terms[i],self.state[2*c:2*c+2]]
        return int(self.order[x,y])


def distinguish():
    result = []
    product = 1
    separate = 0
    # Moore refinement over a restricted suffix alphabet is enough for a lower bound.
    for l in range(16):
        n = 4*l+7
        alphabet = [(0,1),(1,0),(2,0),(3,0),(4,0)]
        trans = [[local(l,s,r,dt) for r,dt in alphabet] for s in range(n)]
        reached = {0}
        while True:
            closed = reached.union(*(trans[s] for s in reached))
            if closed == reached:
                break
            reached = closed
        assert reached == set(range(n))
        classes = [decode(l,s) for s in range(n)]
        steps = 0
        while len(set(classes)) != n:
            labels = {}
            grouped = []
            for row,old in zip(trans,classes,strict=True):
                key = (old,*(classes[k] for k in row))
                grouped.append(labels.setdefault(key,len(labels)))
            assert len(labels)>len(set(classes))
            classes = grouped
            steps += 1
        result.append(dict(limit=l,states=n,depth=steps))
        product *= n**4
        separate += 4*(n-1).bit_length()
    return dict(by_limit=result,product=str(product),bits=(product-1).bit_length(),
                padded_bits=separate)


class Attention:
    """Causal multihead attention with an explicit no-match key and two residual ReLU stages.
    Absolute time comes only from prefix sums of the supplied durations.
    """
    def __init__(self,arm='first',dtype='f8'):
        require(arm in ('first','last','flat','window8','broad','no_key','no_value'))
        self.arm = arm
        self.dtype = np.dtype(dtype)
        d = 69
        zeros = lambda *shape:np.zeros(shape,dtype=self.dtype)
        self.Q,self.K,self.V = zeros(8,d,11),zeros(8,d,11),zeros(8,d,2)
        self.O = zeros(16,d)
        m = 262144 if arm=='broad' else 32768
        for i in range(8):
            g,r = divmod(i,4)
            self.Q[i,:5,:5] = m*np.eye(5)
            self.Q[i,11,5] = m*(2*g-1)
            self.Q[i,11,6+r] = 2*m
            self.Q[i,11,10] = 7*m
            self.K[i,:11,:] = np.eye(11)
            self.V[i,11:13] = np.eye(2)
        self.O[:,45:61] = np.eye(16)
        self.F1,self.G1 = zeros(d,8),zeros(8,d)
        for i in range(4):
            g,r = divmod(i,2)
            for j in range(2):
                h = i*2+j
                self.F1[46+2*(4*g+r),h] = 1
                self.F1[12,h] = -1
                self.F1[13:45,h] = [horizon(c) for c in range(32)]
                self.F1[11,h] = 1-j
                self.G1[h,61+i] = 1-2*j
        self.F2,self.G2 = zeros(d,11),zeros(11,d)
        for i in range(2):
            # Presence of -, +, acknowledgement, veto, live -, live +, real query.
            ix = [45+8*i+2*j for j in range(4)] + [61+2*i,62+2*i,11]
            self.F2[ix,5*i:5*i+5] = np.array([
                [1,-1,1,-1,1,0,-2],[-1,1,1,-1,0,1,-2],
                [-1,-1,1,-1,0,0,0],[1,-1,-1,-1,1,0,-1],[-1,1,-1,-1,0,1,-1]
            ]).T
            self.G2[5*i,65] = self.G2[5*i+1,66] = 4*(i+1)
            self.G2[5*i+2:5*i+5,68] = 2
        self.F2[11,10] = self.G2[10,67] = 1

    def embed(self,events,offset=0):
        x = np.zeros((len(events)+1,69),dtype=self.dtype)
        x[0,10] = 1
        t = offset
        for i,(c,g,r,dt) in enumerate(events,1):
            validate(c,g,r,dt)
            x[i,:6] = bipolar(2*c+g)[::-1]
            if r:
                x[i,5+r] = 1
            x[i,11] = 1
            t += dt
            x[i,12] = t
            x[i,13+c] = 1
        return x

    def _read(self,x,attended):
        h = x + attended@self.O
        h += np.maximum(h@self.F1,0)@self.G1
        h += np.maximum(h@self.F2,0)@self.G2
        return h[...,65:].argmax(-1)

    def _attend(self,q,k,v,age,positions):
        logits = q@k.transpose(0,2,1)
        if self.arm=='no_key':
            logits.fill(0)
        if self.arm=='no_value':
            v = np.zeros_like(v)
        slope = {'flat':0,'last':64}.get(self.arm,-64)
        logits += slope*positions
        logits[:,age<0] = -np.inf
        if self.arm=='window8':
            logits[:,(age>=8)&(positions>0)] = -np.inf
        a = np.exp(logits-logits.max(-1,keepdims=True))
        a /= a.sum(-1,keepdims=True)
        return (a@v).transpose(1,0,2).reshape(-1,16)

    def run(self,events):
        x = self.embed(events)
        p = np.arange(len(x))
        a = self._attend(x@self.Q,x@self.K,x@self.V,p[:,None]-p[None,:],p)
        return self._read(x,a)[1:].tolist()

    def stream(self,events):
        # Only prior K,V and current input are visible to each incremental query.
        x0 = self.embed([])
        k,v = x0@self.K,x0@self.V
        out,t = [],0
        for j,ev in enumerate(events,1):
            x = self.embed([ev],t)[1:]
            t += ev[3]
            k = np.concatenate([k,x@self.K],axis=1)
            v = np.concatenate([v,x@self.V],axis=1)
            p = np.arange(j+1)
            y = self._attend(x@self.Q,k,v,(j-p)[None,:],p)
            out.append(int(self._read(x,y)[0]))
        return out
