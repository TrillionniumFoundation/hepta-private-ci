"""Keep all valid cuts and re-project from the original zero delta each round."""
from ball import *

class Bundle(Ball):
    def __init__(self,tasks):
        super().__init__(tasks)
        self.history=[]
        self.active=[]
    def step(self,weights=None):
        prior=self.center.copy()
        rows=[]
        for k in range(len(self.rows)):
            a,b,d=self.one(k)
            rhs=b+int(np.sum(a*prior))*(self.scale//D)
            rows.append((a,rhs,d))
        self.history+=rows
        if weights is None:
            # Every previous cut is still necessary. Use a floating candidate dual.
            A=np.stack([a.astype(float).ravel()/(C*d) for a,b,d in self.history])
            b=np.array([float(F(z,C*d*self.scale)) for a,z,d in self.history])
            x,m=solve(A,b,1000)
            cap=np.max(m,initial=0.)
            if cap>10000.:m=m*(10000./cap)
            weights=[[int(i),int(round(WEIGHT*v))] for i,v in enumerate(m) if round(WEIGHT*v)>0]
        if not weights:return None
        T=max(d for _,_,d in self.history)
        V=np.zeros(self.center.shape,dtype=object)
        rhs=0
        for k,w in weights:
            assert type(w) is int and w>0 and type(k) is int and 0<=k<len(self.history)
            a,z,d=self.history[k]
            V+=a*((T//d)*w)
            rhs+=z*((T//d)*w)
        unit=C*T*WEIGHT
        r2=F(25,64)+F(int(np.sum(V*V)),unit*unit)-F(2*rhs,self.scale*unit)
        self.active.append(weights)
        if r2<0:return r2
        self.center=(V*D)//unit
        self.r=root(r2)+14
        return r2

def prove_bundle(tasks,record=None):
    state=Bundle(tasks)
    best=state.r
    for n in range(14):
        if record is not None and n>=len(record):return None
        result=state.step(record[n] if record is not None else None)
        if result is None:return None
        if result<0:
            return dict(trace=state.active,negative=str(result))
        if state.r>=best-20:return None
        best=state.r
    return None
