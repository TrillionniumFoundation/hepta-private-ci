"""Time order is left-to-right. A relation is a nine-bit integer, bit (3*i+j) means i->j."""
import numpy as np
from itertools import permutations

I=273
P=tuple(permutations(range(3)))
def permutation(p):return sum(1<<(3*i+j) for i,j in enumerate(p))
S=tuple(map(permutation,P))
def mask(x):return np.asarray([(x>>i)&1 for i in range(9)],dtype='i2').reshape(3,3)
ALL=np.asarray([mask(i) for i in range(512)])
BIT=(1<<np.arange(9)).astype('i2')
def code(a):return int(np.ravel(a)@BIT)
def answer(r,x):return (r>>(3*x))&7
def act(r,s):
    return ((r&7) if s&1 else 0)|(((r>>3)&7) if s&2 else 0)|(((r>>6)&7) if s&4 else 0)
def direct(a,b):
    return act(b,a&7)|(act(b,(a>>3)&7)<<3)|(act(b,(a>>6)&7)<<6)

def compile_weights():
    # First affine layer selects one edge of each operand with unit weights.
    pair=np.zeros((27,18),dtype='i2')
    join=np.zeros((9,27),dtype='i2')
    for i in range(3):
        for j in range(3):
            for k in range(3):
                h=9*i+3*j+k
                pair[h,3*i+k]=1
                pair[h,9+3*k+j]=1
                join[3*i+j,h]=1
    return pair,join
PAIR,JOIN=compile_weights()
FEATURE=ALL.reshape(512,9)
def neural(a,b):
    h=np.maximum(PAIR@np.concatenate((FEATURE[a],FEATURE[b]))-1,0)
    z=JOIN@h
    return int(BIT@(z-np.maximum(z-1,0)))

def check_weights():
    count=0
    for a in range(512):
        values=np.column_stack((np.broadcast_to(FEATURE[a],FEATURE.shape),FEATURE))
        h=np.maximum(values@PAIR.T-1,0)
        z=h@JOIN.T
        out=(z-np.maximum(z-1,0))@BIT
        assert np.array_equal(out,np.asarray([direct(a,b) for b in range(512)]))
        count+=len(out)
    return count

def sweep(tape,l,r,x):
    # Independent operational semantics using sets, never a dyadic node.
    s={x}
    for idx in range(l,r):
        m=tape[idx]
        s={j for i in s for j in range(3) if (m>>(3*i+j))&1}
    return sum(1<<j for j in s)

def groups(l,r):
    out=[]
    while l<r:
        j=(r-l).bit_length()-1
        if l:j=min(j,(l&-l).bit_length()-1)
        out.append((j,l>>j))
        l+=1<<j
    return out

class Forest:
    def __init__(self,op=neural):
        self.combine=op
        self.tree=[[]]
        self.prepared=None
    def __len__(self):return len(self.tree[0])
    def add(self,a):
        if type(a) is not int or not 0<=a<512:raise ValueError('not a binary relation')
        self.tree[0].append(a)
        j=0
        while len(self.tree[j])%2==0:
            p=self.tree[j]
            if len(self.tree)==j+1:self.tree.append([])
            self.tree[j+1].append(self.combine(p[-2],p[-1]))
            j+=1
        self.prepared=None
    def pop(self):
        if not len(self):raise ValueError('empty')
        n=len(self)
        for j,row in enumerate(self.tree):
            if n%(1<<j):break
            row.pop()
        self.prepared=None
    def set(self,t,a):
        if type(t) is not int or t<0 or t>=len(self) or type(a) is not int or not 0<=a<512:
            raise ValueError('invalid edit')
        self.tree[0][t]=a
        self.prepared=None
        changed=0
        for j in range(1,len(self.tree)):
            t//=2
            if t>=len(self.tree[j]):break
            row=self.tree[j-1]
            self.tree[j][t]=self.combine(row[2*t],row[2*t+1])
            changed+=1
        return changed
    def prepare(self):
        self.prepared=[]
        for row in self.tree:
            s=np.arange(len(row),dtype=float)
            keys=np.column_stack((s,-s*s))
            vals=FEATURE[np.asarray(row,dtype=int)].astype(float)
            self.prepared.append((keys,vals))
    def attend(self,j,i,beta):
        keys,values=self.prepared[j]
        # One softmax row indexed by the requested aligned interval.
        query=np.array([[2*i*beta,beta]])
        z=query@keys.T
        ex=np.exp(z-z.max())
        decoded=(ex/ex.sum())@values
        return int((decoded[0]>.5)@BIT)
    def summary(self,l,r,method='index'):
        if not (type(l) is int and type(r) is int and 0<=l<=r<=len(self)):raise ValueError('invalid range')
        if method=='attention' or method=='weak':
            if self.prepared is None:self.prepare()
            beta=2. if method=='attention' else .25
            rows=[self.attend(j,i,beta) for j,i in groups(l,r)]
        else:
            rows=[self.tree[j][i] for j,i in groups(l,r)]
            if method=='sort':rows.sort()
            elif method!='index':raise ValueError('unknown route')
        z=I
        for a in rows:z=self.combine(z,a)
        return z
    def read(self,l,r,x,method='index'):
        if type(x) is not int or x not in (0,1,2):raise ValueError('bad entry')
        return answer(self.summary(l,r,method),x)

def prefix(tape):
    out=[I]
    for r in tape:out.append(direct(out[-1],r))
    return out
def inverse(prev,l,r,x):
    if prev[l] not in S:return -1
    i=next(j for j in range(3) if answer(prev[l],j)==(1<<x))
    return answer(prev[r],i)
def base3(tape):
    a=0
    for m in tape:a=a*512+m
    return a
def raw_read(rank,n,l,r,x):
    # Full lossless history as a base-512 number, followed by the same relational grammar.
    digits=[(rank>>(9*i))&511 for i in range(n-r,n-l)]
    return sweep(digits[::-1],0,r-l,x)
