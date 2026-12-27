"""Add once-only plans without giving the sensor access to the private coin."""
from contingent import (Game,Kernel,channel,R,M,F,np,lcm,scaled,clipped,
                        FAIL,check,integer)
from task import alternatives


class UnionKernel:
    def __init__(self,game,r):
        self.main=Kernel(game,r)
        self.game=game
        self.r=r
        self.params={}
        self.d=self.main.d
        for tick in game.external:
            matrix=channel(game.p['reliability'][tick-1])
            dp,x=scaled(sum((clipped(a[1],r) for a in matrix),()))
            self.params[tick]=(dp,tuple(x[2*i:2*i+2] for i in (0,1)))
            self.d=lcm(self.d,dp*self.main.df)

    def worst(self,arrays):
        v,w=arrays
        vals,bits=self.main.worst(v)
        vals*=self.d//self.main.d
        for tick,idx in self.game.external.items():
            dp,endpoints=self.params[tick]
            df=self.main.df
            fail,x,y=w[tick][self.game.signs].transpose(2,0,1)
            lo,hi=np.asarray([endpoints[word[tick]] for word in self.game.words],dtype=object).T
            use_hi=y<x
            yes=np.where(use_hi,hi[:,None],lo[:,None])
            success=dp*x+yes*(y-x)
            use_fail=dp*fail<success
            f=np.where(use_fail,self.main.f[1],self.main.f[0]).astype(object)
            vals+=(df*success+f*(fail*dp-success))*(self.d//(dp*df))
            if self.r:
                bits+=use_hi.astype(object)*(1<<(idx+1))+use_fail.astype(object)*(1<<idx)
        return vals,bits

    def response(self,tick,w,flags):
        j=self.game.external[tick]
        dp,ps=self.params[tick]
        f=self.main.f[(flags>>j)&1]
        p=ps[self.game.words[w][tick]][(flags>>(j+1))&1]
        s=self.main.df-f
        q=integer([f*dp,s*(dp-p),s*p])*(self.d//(self.main.df*dp))
        assert sum(q)==self.d
        return q


def reads(trace):
    return sum(a==2 for a,e in trace.path)


def overspends(tree,b):
    return any(x.fee>y.fee or x.n>y.n or reads(x)>reads(y) for x in tree for y in b)


class Expanded(Game):
    """Uses the original cutting plane loop, but different columns and oracle."""
    def __init__(self,reference,strict):
        self.original=reference
        super().__init__(reference.p,reference.base)
        self.strict=strict
        self.J=J=self.K
        self.table=[]
        self.external={}
        if self.ticks:
            first=self.base[0].ticks[0]
            assert all(r.ticks[0]==first for r in self.base)
            for tree in alternatives(self.p):
                dates=tree[0].ticks
                if not dates or dates[0] not in self.ticks|{6}:
                    continue
                if strict and overspends(tree,self.base):
                    continue
                check(self.p,tree)
                assert len(tree)==3 and [r.path[-1][1] for r in tree]==[FAIL,0,1]
                assert len({(r.n,r.fee,r.ticks) for r in tree})==1
                t=dates[0]
                assert t>=first
                if t!=first and t not in self.external:
                    self.external[t]=2*(len(self.branch)+len(self.external))
                self.table.append(tree)
        costs=set(self.fees.values())|{tree[0].fee for tree in self.table}
        self.unit=100*lcm(*(c.denominator for c in costs))
        self.knots=sorted({int(self.unit*(c+s)) for c in costs for s in (-1,1)})
        self.T=len(self.knots)
        self.K=J+len(self.table)
        self.pathmask=np.column_stack((self.pathmask,np.ones((self.L,len(self.table)),dtype=int)))
        self.old=np.zeros((2,self.T,self.L),dtype=object)
        self.D=np.zeros((2,self.T,self.L,self.K),dtype=object)
        self.Z={t:np.zeros((2,self.T,3,len(self.table)),dtype=object) for t in self.external}
        for i,r in enumerate(self.base):
            z=self.z(r.path,int(r.q))
            self.old[:,:,i]=z
            for n in range(len(r.path)):
                h=r.path[:n]
                j=self.index[h]
                for y in (0,1):
                    self.D[:,:,i,j+y]=self.z(h,y)-z
        for j,tree in enumerate(self.table):
            t=tree[0].ticks[0]
            z=np.stack([self.alt_value(r) for r in tree],axis=2)
            if t in self.external:
                self.Z[t][:,:,:,j]=z
                self.D[:,:,:,J+j]=-self.old
            else:
                which=[r.path[t-1][1]+1 for r in self.base]
                self.D[:,:,:,J+j]=z[:,:,which]-self.old
        self.nom=UnionKernel(self,F(0))
        self.box=UnionKernel(self,R)

    def alt_value(self,row):
        fee=int(self.unit*row.fee)
        out=[]
        for u in (0,1):
            rew=(1 if row.q==u else -1)*self.unit-fee
            out.append([rew-row.n*(self.unit//100)-5*max(0,-rew-k) for k in self.knots])
        return np.asarray(out,dtype=object)

    def values(self,a,d):
        return super().values(a,d),{t:Z@integer(a[self.J:]) for t,Z in self.Z.items()}

    def row(self,kernel,w,k,flags):
        mass=integer(kernel.main.masses(w,flags))*(kernel.d//kernel.main.d)
        actual=self.signs[w]
        a=mass@self.D[actual,k]
        for t in self.external:
            a[self.J:]+=kernel.response(t,w,flags)@self.Z[t][actual,k]
        return a,self.unit*kernel.d

    def certify(self,a,d,kernel):
        v,b=kernel.worst(self.values(a,d))
        w,k=map(int,np.unravel_index(v.argmin(),v.shape))
        row,den=self.row(kernel,w,k,b[w,k])
        lower=F(v[w,k],den*d)
        assert F(row@integer(a),den*d)==lower
        return lower,dict(word=self.words[w],knot=str(F(self.knots[k],self.unit)),flags=b[w,k])

    def best(self,scores):
        return max([super().best(scores[:self.J]),*scores[self.J:]])

    def quantize(self,x):
        assert len(x)==self.K and np.isfinite(x).all()
        a=[0]*self.K
        rem=M
        for j in range(self.J,self.K):
            a[j]=min(rem,max(0,round(x[j]*M)))
            rem-=a[j]
        for h in self.nodes:
            lim=rem-self.offset(a,h)
            for k in (self.index[h],self.index[h]+1):
                a[k]=lim if abs(x[k]*M-lim)<M*1e-10 else min(lim,max(0,round(x[k]*M)))
                lim-=a[k]
        self.validate(a,M)
        return tuple(a)

    def mixture(self,a,d):
        self.validate(a,d)
        result={}
        rem=d
        for v,t in zip(a[self.J:],self.table,strict=True):
            if v:
                result[t]=result.get(t,F(0))+F(v,d)
                rem-=v
        if rem:
            for w,t in self.original.mixture(a[:self.J],rem):
                result[t]=result.get(t,F(0))+w*F(rem,d)
        assert sum(result.values())==1
        return tuple((w,t) for t,w in result.items())

    def as_columns(self,batch):
        """Map a prior one-response mixture back to the larger column family."""
        v=[F(0)]*self.K
        for w,tree in batch:
            if tree[0].ticks:
                v[self.J+self.table.index(tree)]+=w
            else:
                assert len(tree)==1 and tree[0].path==()
                v[int(tree[0].q)]+=w
        assert sum(v)==1
        return scaled(v)
