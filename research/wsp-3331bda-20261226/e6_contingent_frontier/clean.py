"""Exact finite-law calculations using normalized, measured binary64 path masses."""
from front import F,np,integer,M,MODEL

def rollout(p,law,tree):
    start=law.initial_mass(p['prior_distance'])
    transitions=[law.transition(t,d) for t,d in zip(p['duration'],p['drive'],strict=True)]
    emissions=[law.emission(r,np.asarray(MODEL['confusion'])) for r in p['reliability']]
    failure=p['failure_probability']
    assert all(0<=t<=1 for t in (failure,))
    weights=[]
    for row in tree:
        v=start.copy()
        for j,A in enumerate(transitions):
            v=v@A
            if j<len(row.path):
                e=row.path[j][1]
                if e==-1:
                    v*=failure
                elif e!=-2:
                    v*=(1-failure)*emissions[j][:,e]
        negative=float(v[~law.positive].sum())
        positive=float(v[law.positive].sum())
        assert min(negative,positive)>=-1.e-15
        weights.append([max(0.,negative),max(0.,positive)])
    atoms=np.asarray(weights,dtype=float).T
    assert abs(atoms.sum()-1.)<1.e-11
    ratios=[float(v).as_integer_ratio() for v in atoms.flat]
    denom=max(d for x,d in ratios)
    integer_mass=integer([n*(denom//d) for n,d in ratios]).reshape(atoms.shape)
    # One common normalization on the reference terminal tree, before mixing.
    return integer_mass,int(integer_mass.sum())

class Clean:
    def __init__(self,s,law,prior):
        self.s=s
        self.prior=prior
        mass,d=rollout(s.p,law,s.g.base)
        self.mass=mass
        self.den=4*d*s.unit
        self.old=4*sum(s.origin[y]@mass[y] for y in (0,1))-integer(s.knots)*d
        change=4*sum(s.A[y].transpose(0,2,1)@mass[y] for y in (0,1))
        self.values=change+self.old[:,None]
        self.pure=[F(x,self.den) for x in self.values.max(axis=0)]
        self.origin=F(max(self.old),self.den)
        self.base=self.pure[prior]

    def metrics(self,x):
        assert len(x)==self.s.n and sum(x)==M and min(x)>=0
        new=self.values@integer(x)
        baseline=M*self.values[:,self.prior]
        point=F(max(new)-max(baseline),M*self.den)
        shared=F(min(new-baseline),M*self.den)
        assert shared<=point
        return point,shared

    def prices(self,x):
        point,shared=self.metrics(x)
        return max(F(0),-point),max(F(0),-shared)
