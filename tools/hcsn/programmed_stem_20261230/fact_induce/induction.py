"""Finite word induction by evidence counts and exact moment readouts."""
import itertools
import numpy as np

V=((0,1),(1,0),(0,-1),(-1,0))
TOKENS=('ru','qa','vo','mi')
PAIRS=tuple(itertools.combinations(range(4),2))
GOALS=((0,0),(1,1),(-1,1),(1,-1),(-1,-1))
MODES=('position','hit','radius')


def ensure(ok):
    if not ok:raise ValueError('contract')


def probes(mode):
    ensure(mode in MODES)
    return [(mode,i,j,g) for i,j in PAIRS for g in (GOALS if mode=='hit' else (None,))]


def count(words):
    ensure(isinstance(words,tuple) and 1<=len(words)<=31 and all(w in TOKENS for w in words))
    return [words.count(w) for w in TOKENS]


def alphabet(q,free=False):
    if q[0]=='position':
        return GOALS+(((0,2),(0,-2),(2,0),(-2,0)) if free else ())
    if q[0]=='radius':return (0,2,4) if free else (0,2)
    return (0,1)


class Inducer:
    def __init__(self,budget=0,free=False):
        ensure(type(budget) is int and 0<=budget<=16 and type(free) is bool)
        self.budget=budget
        self.free=free
        # All senses initially possible. No receipt or actual mapping is a constructor parameter.
        candidates=list(itertools.product(range(4),repeat=4) if free
                        else itertools.permutations(range(4)))
        self.H=np.asarray(V,np.int64)[np.array(candidates)]
        self.H.setflags(write=False)
        self.gram=self.H@self.H.transpose(0,2,1)
        self.gram.setflags(write=False)
        self.loss=np.zeros(len(self.H),np.int64)
        self.log={}
        self.version=0
        self.regenerate()

    def regenerate(self):
        r=self.budget-self.loss
        self.live=np.maximum(r+1,0)-np.maximum(r,0)
        self.k=int(self.live.sum())
        self.S=np.einsum('p,pij->ij',self.live,self.H)
        self.G=np.einsum('p,pij->ij',self.live,self.gram)
        self.certain=(self.k>0)&((self.S*self.S).sum(1)==self.k*self.k)
        self.W=np.zeros((4,2),np.int64)
        if self.k:self.W[self.certain]=self.S[self.certain]//self.k

    def projected(self,query):
        mode,i,j,goal=query
        z=self.H[:,i]+self.H[:,j]
        if mode=='radius':return (z*z).sum(1)
        if mode=='hit':return (z==goal).all(1).astype(np.int64)
        return z

    def planner(self,mode,used):
        """No access to world state. Minimize size of worst clean bucket, then collisions."""
        best=None
        for order,q in enumerate(probes(mode)):
            if q in used:continue
            z=self.projected(q)[self.live!=0]
            if len(z)<2:return None
            enc=z if z.ndim==1 else (z[:,0]+2)*5+z[:,1]+2
            hist=np.bincount(enc)
            if hist.max()==len(z):continue
            cost=(int(hist.max()),int(hist@hist),order)
            if best is None or cost<best[0]:best=cost,q
        return None if best is None else best[1]

    def observe(self,expected,key,q,value):
        ensure(type(expected) is int and expected==self.version)
        ensure(type(key) is int and key>=0 and key not in self.log and len(self.log)<4096)
        ensure(type(q) is tuple and len(q)==4 and q[0] in MODES and q in probes(q[0])
            and all(type(a) is int for a in q[1:3]))
        if q[0]=='hit':ensure(type(q[3]) is tuple and all(type(a) is int for a in q[3]))
        if q[0]=='position':ensure(type(value) is tuple and all(type(a) is int for a in value))
        else:ensure(type(value) is int)
        ensure(value in alphabet(q,self.free))
        wrong=self.projected(q)!=value
        delta=(wrong.any(1) if wrong.ndim==2 else wrong).astype(np.int64)
        self.log[key]=delta
        self.loss+=delta
        self.regenerate()
        self.version+=1
        return self.version

    def retract(self,expected,key):
        ensure(type(expected) is int and expected==self.version and
               type(key) is int and key in self.log)
        self.loss-=self.log.pop(key)
        self.regenerate()
        self.version+=1
        return self.version

    def batch(self,X):
        ensure(isinstance(X,np.ndarray) and X.ndim==2 and X.shape[1]==4 and
               X.dtype==np.int64 and np.all((X>=0)&(X<=31)) and
               np.all((X.sum(1)>0)&(X.sum(1)<=31)))
        sums=X@self.S
        variance=self.k*((X@self.G)*X).sum(1)-(sums*sums).sum(1)
        ok=(self.k>0)&(variance==0)
        all_words=(X@(~self.certain).astype(np.int64))==0
        # Identified terms use the edited 4x2 weight table directly.
        out=X@self.W
        via_moments=ok & ~all_words
        if self.k:out[via_moments]=sums[via_moments]//self.k
        out[~ok]=0
        return ok,out,via_moments

    def read(self,words):
        x=np.asarray([count(words)],np.int64)
        ok,out,_=self.batch(x)
        return tuple(map(int,out[0])) if ok[0] else None
