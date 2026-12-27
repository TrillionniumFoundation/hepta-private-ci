"""Sequence-form early stopping, exact separation, and dual verification."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'e6_schedule'))
from task import (F,Trace,check,singleton,NONE,FAIL,emissions,channel,
                  np,itertools,Counter)
from scipy.optimize import linprog,OptimizeWarning
from math import lcm
import warnings

R=F(1,40)
M=1<<38
MINIMUM=F(1,1<<25)


def clipped(c,r):
    return max(F(0),c-r),min(F(1),c+r)


def scaled(seq):
    d=lcm(*(q.denominator for q in seq))
    return d,tuple(int(q*d) for q in seq)


def transfer(q,v,budget):
    """Minimum change of expectation numerator by moving <= budget mass."""
    lo=min(v)
    change=0
    for high,units in sorted(zip(v,q,strict=True),reverse=True):
        take=min(budget,units)
        change-=(high-lo)*take
        budget-=take
        if not budget:
            break
    return change


def integer(x):
    return np.asarray([int(a) for a in x],dtype=object)


class Kernel:
    """Common integer scale for any root-to-leaf probability product."""
    def __init__(self,game,r):
        self.game=game
        self.r=r
        p=game.p
        assert 0<=r<=1
        df,self.f=scaled(clipped(F(p['failure_probability']),r))
        self.df=df
        self.params={}
        self.tail=[1]*7
        for t in range(6,0,-1):
            self.tail[t-1]=self.tail[t]
            if t in game.ticks:
                matrix=channel(p['reliability'][t-1])
                dp,nums=scaled(sum((clipped(q[1],r) for q in matrix),()))
                self.params[t]=(dp,tuple(nums[2*s:2*s+2] for s in (0,1)))
                self.tail[t-1]*=dp*df
        self.d=self.tail[0]

    def masses(self,w,bits=0):
        """Two flags per branching node, failure endpoint then observation endpoint."""
        game=self.game
        word=game.words[w]
        q=[0]*game.L
        pending={():self.d}
        for h in game.order:
            m=pending.pop(h)
            if h in game.leaf:
                q[game.leaf[h]]=m
                continue
            child=game.children[h]
            if len(child)==1:
                pending[child[0]]=m
                continue
            j=game.branch[h]*2
            t=len(h)+1
            dp,ps=self.params[t]
            yes=ps[word[t]][(bits>>(j+1))&1]
            f=self.f[(bits>>j)&1]
            factor,rem=divmod(m,dp*self.df)
            assert rem==0
            a,b,c=child
            pending[a]=factor*f*dp
            pending[b]=factor*(self.df-f)*(dp-yes)
            pending[c]=factor*(self.df-f)*yes
        assert sum(q)==self.d and not pending and min(q)>=0
        return tuple(q)

    def worst(self,V):
        """Minimize expected terminal numerators V[terminal sign,knot,leaf].

        Returns an exact matrix [word,knot] scaled by self.d and one
        admissible complete set of endpoints per cell, including zero events.
        """
        game=self.game
        assert V.shape==(2,game.T,game.L) and V.dtype==object
        signs=game.signs
        values={}
        bits=np.zeros((len(signs),game.T),dtype=object)
        for h in reversed(game.order):
            if h in game.leaf:
                values[h]=V[signs,:,game.leaf[h]]*self.tail[len(h)]
                continue
            t=len(h)+1
            kids=[values.pop(k) for k in game.children[h]]
            if len(kids)==1:
                values[h]=kids[0]*(self.tail[t-1]//self.tail[t])
                continue
            fail,v0,v1=kids
            dp,ps=self.params[t]
            lo,hi=np.asarray([ps[word[t]] for word in game.words],dtype=object).T
            choose_hi=v1<v0
            prob=np.where(choose_hi,hi[:,None],lo[:,None])
            success=dp*v0+prob*(v1-v0)
            choose_fail=fail*dp<success
            f=np.where(choose_fail,int(self.f[1]),int(self.f[0])).astype(object)
            values[h]=self.df*success+f*(fail*dp-success)
            if self.r:
                j=game.branch[h]*2
                bits+=choose_hi.astype(object)*(1<<(j+1))+choose_fail.astype(object)*(1<<j)
        return values[()],bits


class Game:
    """One retimed or original reference. Trees include every declared failure."""
    def __init__(self,p,tree):
        self.p=p
        self.base=tree
        states,actions,labels=check(p,tree)
        assert all(q in (0,1) for q in labels.values())
        self.order=sorted(states,key=lambda h:(len(h),h))
        self.leaf={row.path:i for i,row in enumerate(tree)}
        self.nodes=[h for h in self.order if h in actions]
        self.index={h:2*i for i,h in enumerate(self.nodes)}
        self.children={h:[] for h in self.nodes}
        self.fees={h:F(s['charges']) for h,s in states.items()}
        for h in self.order[1:]:
            self.children[h[:-1]].append(h)
        branches=[]
        for h,sub in self.children.items():
            ev=[x[-1][1] for x in sub]
            assert ev in ([NONE],[FAIL,0,1])
            if len(sub)==3:
                branches.append(h)
        self.branch={h:i for i,h in enumerate(branches)}
        self.ticks=emissions(tree)
        ticks=sorted(self.ticks|{6})
        self.words=[dict(zip(ticks,seq,strict=True)) for seq in
                    itertools.product((0,1),repeat=len(ticks))]
        self.signs=np.array([w[6] for w in self.words],dtype=int)
        self.unit=100*lcm(*(q.denominator for q in self.fees.values()))
        self.knots=sorted({int(self.unit*(q+s)) for q in self.fees.values() for s in (-1,1)})
        self.K=K=2*len(self.nodes)
        self.T=T=len(self.knots)
        self.L=L=len(tree)
        self.pathmask=np.zeros((L,K),dtype=int)
        self.old=np.zeros((2,T,L),dtype=object)
        self.D=np.zeros((2,T,L,K),dtype=object)
        for i,row in enumerate(tree):
            vals=self.z(row.path,int(row.q))
            self.old[:,:,i]=vals
            for n in range(len(row.path)):
                h=row.path[:n]
                j=self.index[h]
                self.pathmask[i,j:j+2]=1
                assert self.fees[h]<=row.fee
                for y in (0,1):
                    self.D[:,:,i,j+y]=self.z(h,y)-vals
        self.nom=Kernel(self,F(0))
        self.box=Kernel(self,R)

    def z(self,h,y):
        fee=int(self.unit*self.fees[h])
        out=[]
        for actual in (0,1):
            reward=(1 if y==actual else -1)*self.unit-fee
            out.append([reward-(len(h)+1)*(self.unit//100)-5*max(0,-reward-t)
                        for t in self.knots])
        return np.asarray(out,dtype=object)

    def quantize(self,x):
        """Dyadic nonnegative stop masses, root-first exact capacity clipping."""
        a=[0]*self.K
        assert np.isfinite(x).all() and len(x)==self.K
        for h in self.nodes:
            j=self.index[h]
            limit=M-self.offset(a,h)
            for y in (0,1):
                proposed=x[j+y]*M
                a[j+y]=(limit if abs(limit-proposed)<=1e-10*M else
                        max(0,min(limit,round(proposed))))
                limit-=a[j+y]
        return tuple(a)

    def offset(self,a,h):
        return sum(sum(a[j:j+2]) for j in (self.index[h[:n]] for n in range(len(h))))

    def validate(self,a,d):
        assert len(a)==self.K and d>0 and all(type(v) is int and v>=0 for v in a)
        assert max(self.pathmask.astype(object)@integer(a))<=d

    def mixture(self,a,d):
        """One independent draw before rollout. No access to future observations."""
        self.validate(a,d)
        breaks={0,d}
        ranges={}
        for h,j in self.index.items():
            u=self.offset(a,h)
            ranges[h]=(u,u+a[j],u+a[j]+a[j+1])
            breaks.update(ranges[h])
        points=sorted(breaks)
        table={}
        for l,r in zip(points,points[1:]):
            out=[]
            def visit(h):
                if h in self.leaf:
                    out.append(self.base[self.leaf[h]])
                    return
                left,mid,right=ranges[h]
                assert l>=left
                if l<right:
                    out.append(Trace(h,F(int(l>=mid)),self.fees[h]))
                else:
                    for ch in self.children[h]:
                        visit(ch)
            visit(())
            tree=tuple(out)
            check(self.p,tree)
            table[tree]=table.get(tree,F(0))+F(r-l,d)
        assert sum(table.values())==1
        batch=tuple((w,t) for t,w in table.items())
        assert self.extract(batch)==tuple(F(z,d) for z in a)
        return batch

    def extract(self,batch):
        """Unique sequence-form stopping vector for any allowed batch."""
        arr=[F(0)]*self.K
        assert sum(w for w,t in batch)==1
        for w,tree in batch:
            check(self.p,tree)
            for row in tree:
                h=row.path
                if h in self.leaf:
                    assert self.base[self.leaf[h]]==row
                else:
                    j=self.index[h]
                    arr[j]+=w*(1-row.q)
                    arr[j+1]+=w*row.q
        return tuple(arr)

    def values(self,a,d):
        self.validate(a,d)
        V=np.zeros_like(self.old)
        for j,v in enumerate(a):
            if v:
                V+=self.D[:,:,:,j]*v
        return V

    def certify(self,a,d,kernel):
        V=self.values(a,d)
        vals,bits=kernel.worst(V)
        idx=np.unravel_index(vals.argmin(),vals.shape)
        w,k=map(int,idx)
        q=kernel.masses(w,int(bits[idx]))
        v=vals[idx]
        assert v==sum(u*b for u,b in zip(q,V[self.signs[w],k],strict=True))
        return F(v,d*self.unit*kernel.d),dict(word=self.words[w],tick_loss=str(F(self.knots[k],self.unit)),
                    endpoints=int(bits[idx]),probability=[str(F(u,kernel.d)) for u in q])

    def tv(self,a,d,den=20):
        """Same nominal latent word. Separate vs shared leaf TV, not reward TV."""
        V=self.values(a,d)
        b=self.old*d
        old=self.nom
        shared=split=None
        for w,sign in enumerate(self.signs):
            q=[v*den for v in old.masses(w)]
            for k in range(self.T):
                gains=V[sign,k]
                base=b[sign,k]
                g=sum(u*z for u,z in zip(q,gains,strict=True))
                x=g+transfer(q,gains,old.d)
                y=g+transfer(q,gains+base,old.d)+transfer(q,-base,old.d)
                assert y<=x<=g
                shared=x if shared is None else min(shared,x)
                split=y if split is None else min(split,y)
        divisor=old.d*d*self.unit*den
        return F(shared,divisor),F(split,divisor)

    def best(self,scores):
        """Support function of sequence-form polytope via pure tree recursion."""
        out={}
        for h in reversed(self.order):
            if h in self.leaf:
                out[h]=0
            else:
                j=self.index[h]
                out[h]=max(scores[j],scores[j+1],sum(out[ch] for ch in self.children[h]))
        return out[()]

    def row(self,kernel,w,k,flags):
        q=kernel.masses(w,flags)
        return integer(q)@self.D[self.signs[w],k],self.unit*kernel.d

    def solve(self,kernel):
        """Cutting plane LP proposed in FP64. No FP inequality admits a policy."""
        if self.K==0:
            return (),F(0),F(0),dict(rounds=0,cuts=0)
        rows=[]
        seen=set()
        common=self.unit*lcm(kernel.d,self.nom.d)
        def add(mod,w,k,bits):
            key=mod.r,w,k,bits
            if key in seen:
                return False
            seen.add(key)
            row,d=self.row(mod,w,k,bits)
            rows.append(row*(common//d))
            return True
        for w in range(len(self.words)):
            for k in range(self.T):
                add(self.nom,w,k,0)
        a=(0,)*self.K
        bound=F(0)
        high=None
        for n in range(1,17):
            g=np.asarray(rows,dtype=float)/float(common)
            A=np.vstack((np.column_stack((-g,np.ones(len(rows)))),
                         np.column_stack((self.pathmask,np.zeros(self.L)))))
            with warnings.catch_warnings():
                warnings.simplefilter('ignore',OptimizeWarning)
                lp=linprog(np.r_[np.zeros(self.K),-1.],A_ub=A,
                    b_ub=np.r_[np.zeros(len(rows)),np.ones(self.L)],bounds=(0,None),
                    method='highs-ds',options=dict(threads=1,dual_feasibility_tolerance=1e-10,
                                                primal_feasibility_tolerance=1e-10))
            if not lp.success:
                break
            proxy=integer(np.rint(np.maximum(-lp.ineqlin.marginals[:len(rows)],0.)*(1<<42)))
            if sum(proxy)>0:
                costs=proxy@np.asarray(rows,dtype=object)
                u=F(self.best(costs),common*sum(proxy))
                high=u if high is None else min(high,u)
            candidate=self.quantize(lp.x[:-1])
            vals,bits=kernel.worst(self.values(candidate,M))
            b=F(vals.min(),M*self.unit*kernel.d)
            if b>bound:
                a,bound=candidate,b
            assert high is None or high>=bound
            if not kernel.r or (high is not None and high-bound<F(1,10**8)):
                break
            cut=F(float(lp.x[-1]))-F(1,10**9)
            added=0
            for w in range(len(self.words)):
                for k in range(self.T):
                    if vals[w,k]*cut.denominator<cut.numerator*M*self.unit*kernel.d:
                        added+=int(add(kernel,w,k,int(bits[w,k])))
            if not added:
                break
        if bound<MINIMUM:
            a,bound=(0,)*self.K,F(0)
        assert self.certify(a,M,kernel)[0]==bound
        return a,bound,high,dict(rounds=n,cuts=len(rows),failure=not lp.success)
