"""Prove impossible two-colorings by adaptive branching on unused schedules."""
from rapid import *
from hashlib import sha256

class Adaptive:
    def __init__(self,tasks,budget,depth,scheme):
        self.tasks=tasks
        self.B=[system4(t) for t in tasks]
        self.graph=concat(self.B,list(range(len(self.B))))
        a,b,h,z,c,term=self.graph
        self.length=np.maximum(1.e-4,np.sqrt((a*a).sum(axis=1)+.25*c*c*(h*h).sum(axis=1)))
        self.starts=np.r_[0,np.cumsum([len(r[0]) for r in self.B])[:-1]]
        self.budget=budget
        self.depth=depth
        self.scheme=scheme
        self.start=clock()
        self.receipt=sha256()
        self.open=Counter()
        self.seen=set()
        self.peak=0
    def emit(self,value):
        pass
    def compress_proof(self,g,proof,r):
        return proof,r
    def scores(self,x):
        d=deficit(x,self.graph)
        raw=np.maximum.reduceat(d/self.length,self.starts)
        divided=raw/max(.14,np.sqrt(max(.00001,R**2-x@x)))
        if self.scheme==0:return divided
        u=np.maximum.reduceat(d,self.starts)
        if self.scheme==1:return u
        return raw
    def extend(self,g):
        x,_=solve4(concat(self.B,list(g)))
        if x is not None:
            self.open['fitted']+=1
            return self.scores(x)
        track=[]
        proof=relax(self.B,g,self.depth,track)
        if proof is not None:
            r=confirm([self.tasks[i] for i in g],proof)
            if r is not None:
                proof,r=self.compress_proof(g,proof,r)
                self.emit(proof)
                self.receipt.update(tag([list(g),proof,str(r)]).encode())
                self.open['exact']+=1
                return None
            self.open['roundoff']+=1
        self.open['unresolved']+=1
        return self.scores(track[-1] if track else np.zeros(196))
    def visit(self,a,b,sa,sb):
        self.open['nodes']+=1
        depth=len(a)+len(b)
        if depth>self.peak or self.open['nodes']%1000==0 or depth<=3:
            self.peak=max(self.peak,depth)
            print('seen',depth,self.open,(clock()-self.start)*1.e-9,flush=True)
        if self.open['nodes']>self.budget or depth==len(self.tasks):
            self.open['cutoff']+=1
            return False
        score=np.minimum(sa,sb)+.2*np.maximum(sa,sb)
        score[list(a+b)]=-np.inf
        t=int(np.argmax(score))
        assert t not in a+b
        self.emit(t)
        self.seen.add(t)
        self.receipt.update(tag([list(a),list(b),t]).encode())
        aa=a+(t,)
        first=self.extend(aa)
        if first is not None and not self.visit(aa,b,first,sb):
            return False
        if depth:
            bb=b+(t,)
            second=self.extend(bb)
            if second is not None and not self.visit(a,bb,sa,second):
                return False
        return True
    def go(self):
        s=self.scores(np.zeros(196))
        done=self.visit((),(),s,s)
        return dict(negative=done,digest=self.receipt.hexdigest(),stats=self.open,
               tasks=sorted(self.seen),peak=self.peak,mode=self.scheme,iterations=self.depth)
