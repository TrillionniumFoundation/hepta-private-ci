"""F-only capacity proof for all global score biases and all affine calibrations.

Generation may use HiGHS. Verification uses rational enclosures, exact integer
inequalities, complete subdivision and an optimistic hourly replay only.
"""
import sys,json
from itertools import product
from dataclasses import dataclass
from capacity import (F, np, GA, UNIT as PAY, Options, OUT, ACTIONS, load, sha, save_json)
from certificate import exp_bounds, q, ceil
import certificate,capacity

OSC_SCALE = 10**5
MULT = 10**6
UNIT = 10**8
DUAL = 10**7
GRID = 32
COEFF = 10**11
ROOT = ((0,60000*GRID),(0,6*GRID),(0,4*GRID))


def corners(domain):
    return np.asarray([[GRID*GRID,a*GRID,m*GRID,S*GRID,a*S,m*S] for a,m,S in product(*domain)],dtype=np.int64)


def children(domain,axis,cut):
    assert type(axis) is int and 0<=axis<3 and type(cut) is int
    lo,hi=domain[axis]
    assert lo<cut<hi
    for bounds in ((lo,cut),(cut,hi)):
        yield (*domain[:axis],bounds,*domain[axis+1:])


def envelope(p,i,s,r,orientation,e):
    """Return integer upper bounds in nonnegative coordinates 1,B,L,S,BS,LS."""
    t = int(p.ix[i])
    vv = [GA*q(v) for v in p.V[t%4]]
    z = [q(z) for z in p.z[i]]
    actual = q(p.cost[i])+F(1,10)
    # Cap the cost only to relax a necessary EXERCISE condition. Discard
    # overly expensive WAIT constraints instead of strengthening them.
    assert orientation==1 or actual<=2
    c=min(F(2),actual)
    penalty=c-vv[r-1]
    level=vv[r]
    assert penalty>=F(1,6) and level>=0
    if t%4!=3:
        assert level*60000>280
    h=[min(F(4),max(F(-4),s*q(m)-penalty))-level for m in p.M]
    # Verify the intercept decomposition at every used slot.
    m_axis=(-4,-4,-2,0,2,4,4)
    assert all(v==s*m_axis[j]-level-(penalty if 2<=j<=4 else 0) for j,v in enumerate(h))
    result=np.empty((6,7),dtype=np.int64)
    for k in range(7):
        low,high=exp_bounds(z[k]-max(z))
        d=4-e*m_axis[k]
        if d==0:
            vector=(s*e,-level,-penalty,0,0,0)
        else:
            bias=-s*e*d-(penalty if 2<=k<=4 else 0)
            vector=(bias,0,0,s*e,-level,-penalty)
        for j,u in enumerate(vector):
            a=orientation*u
            result[j,k]=ceil(COEFF*a*(high if a>=0 else low))
    assert np.max(np.abs(result))<=9*COEFF
    return result


def matrix(coeffs,vertices):
    # Check the absolute intermediate bound with Python integers before
    # computing any fixed-width products.
    peak=np.max(np.abs(coeffs),axis=tuple(j for j in range(coeffs.ndim) if j!=coeffs.ndim-2))
    assert sum(int(u)*int(v) for u,v in zip(peak,vertices.max(0))) < 2**63
    total=np.einsum('ca,...ak->...ck',vertices,coeffs)
    return -((-total)//(GRID*GRID*(COEFF//UNIT)))


@dataclass
class Study:
    opt:Options
    e:int
    ticks:int = 0

    def __post_init__(self):
        x=self.opt
        p=x.p
        assert self.e in (1,-1)
        assert type(self.ticks) is int and 0<=self.ticks<=7000
        osc=F(self.ticks,OSC_SCALE)
        self.factor=ceil(MULT/exp_bounds(-osc)[0])
        # A cross-state bound on the density ratio of any globally tilted
        # distribution. It is independent of the unknown shared tilt.
        scores=[[q(v) for v in row] for row in p.z]
        for i,j in product(range(7),repeat=2):
            gap=[row[i]-row[j] for row in scores]
            assert 280*exp_bounds(min(gap)-max(gap)-2*osc)[0]>1
        assert p.label=='F' and p.hours==175
        assert np.all(np.isfinite(p.V)) and np.min(p.V)>=0
        # Uniform analytic cap used also on negative-payoff decisions which
        # need not have individual LP certificates.
        for t in p.ix:
            v=p.V[t%4]
            assert min(q(p.cost[np.searchsorted(p.ix,t)])+F(1,10),F(2))-GA*max(map(q,v[:2])) >= F(1,6)
            assert t%4==3 or GA*min(map(q,v[1:]))*60000>280
        wait,action,labels=[],[],[]
        before=np.cumsum(x.quoted.reshape(-1,4),axis=1).ravel()-x.quoted
        for i,t in enumerate(p.ix):
            rights=(2,) if not before[t] else (1,2)
            for side in (1,-1):
                if x.quoted[t]:
                    move,cost=map(q,p.pay[t,2])
                    if side*move-cost>0:
                        for r in rights:
                            action.append(envelope(p,i,side,r,1,self.e))
                            labels.append((int(t),r,side))
                elif before[t]<2 and q(p.cost[i])+F(1,10)<=2:
                    wait.append([envelope(p,i,side,r,-1,self.e) for r in (rights[0],rights[-1])])
        self.wait,self.action=np.stack(wait),np.stack(action)
        self.labels=labels
        self.violate=[]
        for t,r,s in labels:
            prev_acts=(ACTIONS[:,:t%4]!=0).sum(1)
            self.violate.append((t//4,(ACTIONS[:,t%4]==s)&(2-prev_acts==r)))
        # Compute a bound on each hourly action's relative NDU for a single
        # evaluation scenario (zero fee, 1000 ms) in exact input arithmetic.
        self.gain=np.full(x.usable.shape,-100*PAY,dtype=np.int64)
        for h in range(p.hours):
            ref=x.payoff(h,x.ref[h],2)[1]
            for code in np.flatnonzero(x.usable[h]):
                self.gain[h,code]=ceil(PAY*(x.payoff(h,code,2)[1]-ref))
        self.early_margin=self.replay(set(),last_only=True)
        assert self.early_margin < 0

    def arrays(self,box):
        vs=corners(box)
        g=matrix(self.wait,vs).max(1).reshape(len(self.wait),-1)
        a=matrix(self.action,vs).reshape(len(self.action),-1)
        # Subtract the statewise minimum logit shift, which does not
        # affect softmax. Each exponential can be independently multiplied
        # by a factor between 1 and exp(osc). max(x,exp(osc)*x) is increasing
        # and convex, so its vertex envelope remains an upper bound.
        def relax(values):
            assert np.max(np.abs(values))<(2**63-1)//self.factor
            return np.maximum(values,-((-values*self.factor)//MULT))
        g,a=relax(g),relax(a)
        assert max(np.max(np.abs(a)),np.max(np.abs(g))) < 4000*UNIT
        return g,a

    def replay(self,excluded,last_only=False):
        ok=self.opt.usable.copy()
        if last_only:
            ok &= np.all(ACTIONS[:,:3]==0,axis=1)
        for i in excluded:
            h,mask=self.violate[i]
            ok[h,mask]=False
        hourly=np.where(ok,self.gain,-100*PAY).max(1)
        assert np.min(hourly)>=-8*PAY
        daily=np.zeros(len(self.opt.days),dtype=np.int64)
        np.add.at(daily,self.opt.index,hourly)
        return int(daily.sum()-np.maximum(np.sort(daily)[-2:],0).sum())


def verify_dual(g,a,proof,wait_only=False):
    """All entries fit signed int64 since 4000 * UNIT * DUAL < 2^63."""
    assert all(type(x) is int for x in proof)
    assert len(proof)>=2 and len(proof)%2==0
    k,weight=proof[:2]
    assert (k==-1 and weight==0) if wait_only else (0<=k<len(a) and 0<weight<=DUAL)
    indices,weights=proof[2::2],proof[3::2]
    assert all(0<=i<len(g) for i in indices) and all(w>0 for w in weights)
    mass=weight+sum(weights)
    assert 0<mass<=DUAL
    out=weight*a[max(0,k)]
    if weights:
        out=out+np.asarray(weights,dtype=np.int64)@g[indices]
    assert np.max(out)<0
    return F(-int(np.max(out)),mass*UNIT)


def verify(study,tree):
    margins,upper,counts,depths=[],[],[],[]
    def walk(node,domain,excluded,depth):
        assert depth<=64 and isinstance(node,dict)
        g,a=study.arrays(domain)
        if 'contradiction' in node:
            assert set(node)=={'contradiction'}
            margins.append(verify_dual(g,a,node['contradiction'],True))
            depths.append(depth)
            return
        excluded=excluded.copy()
        for terms in node['remove']:
            margins.append(verify_dual(g,a,terms))
            assert terms[0] not in excluded
            excluded.add(terms[0])
        if 'split' in node:
            assert set(node)=={'remove','split','parts'}
            for desc,child in zip(node['parts'],children(domain,*node['split']),strict=True):
                walk(desc,child,excluded,depth+1)
        else:
            assert set(node)=={'remove'}
            value=study.replay(excluded)
            assert value<0
            upper.append(value)
            counts.append(len(excluded))
            depths.append(depth)
    walk(tree,ROOT,set(),0)
    return dict(leaves=len(depths),depth=max(depths),duals=len(margins),wait_only=len(depths)-len(upper),
                min_excluded=min(counts),max_excluded=max(counts),least_slack=float(min(margins)),
                highest_relative=max(upper)/PAY,large_B_relative=study.early_margin/PAY,
                candidates=len(study.action),wait_constraints=len(study.wait))


def run(features,outcome,generate=False,ticks=0):
    assert __debug__
    p,ref,binding=load('F',features,outcome)
    binding.update(ticks=ticks,script=sha(__file__),certificate=sha(certificate.__file__),capacity=sha(capacity.__file__))
    opt=Options(p,ref)
    stem='continuum' if ticks==0 else f'continuum_{ticks}'
    file=OUT/(stem+'_proof.json')
    if generate:
        from continuum_generate import Solver
        tree=[Solver(Study(opt,e,ticks)).generate() for e in (1,-1)]
        save_json(file,dict(binding=binding,tree=tree))
    doc=json.loads(file.read_text())
    assert doc['binding']==binding
    stats=dict(oscillation=ticks/OSC_SCALE,sides=[verify(Study(opt,e,ticks),root) for e,root in zip((1,-1),doc['tree'],strict=True)])
    stats['proof']=sha(file)
    print(stats,flush=True)
    save_json(OUT/(stem+'_summary.json'),stats)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('features')
    parser.add_argument('outcome')
    parser.add_argument('--generate',action='store_true')
    parser.add_argument('--ticks',type=int,default=0,help='statewise oscillation in units of 1e-5')
    run(**vars(parser.parse_args()))
