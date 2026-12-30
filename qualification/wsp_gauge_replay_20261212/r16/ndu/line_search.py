"""No-gradient hard-policy search on complete open intervals of single-coordinate edits."""
from game import *
class Sweep:
    def __init__(self,x,y,wide=True):
        self.x=x;self.E=np.c_[np.ones(x.n),x.E];self.H=x.H if wide else x.base
        self.ne=self.E.shape[1];self.nh=self.H.shape[1];self.wide=wide
        # Cache all 3^4 signed action vectors. Only reached vectors are queried.
        self.grid=np.full((x.hr,4),x.n,dtype=int);self.grid.ravel()[x.ix]=np.arange(x.n)
        self.kept=omissions(x)[0]@(x.days[:,None]==x.h)
        self.hh=np.arange(x.hr)
        act=np.array(list(product((0,1,-1),repeat=4)))
        u=np.where(act[None,:,:,None]!=0,act[None,:,:,None]*y[:,None,:,0].reshape(x.hr,1,4,3)
                   -y[:,None,:,1].reshape(x.hr,1,4,3)-.5,0.)
        self.bad=~np.isfinite(u).all((2,3));v=0.
        for j in (3,2,1,0):v=np.nan_to_num((u[:,:,j]+G*v).clip(-4,4),nan=-4.)
        self.val=np.stack([np.nansum(u,2),v],-1).reshape(x.hr,81,6)
    def pack(self,L,i):
        g,d,s,t,c=L.spec[i];assert not L.direction[d,self.nh:].any()
        return np.r_[L.gate[g],s*L.direction[d,:self.nh],(L.tau[t]+L.b[c]).ravel()]
    def export(self,w,z):
        L=B(spec=[[0,0,1,0,0]],gate=z[:self.ne][None],direction=np.r_[z[self.ne:-8],np.zeros(67-self.nh)][None],
            tau=[0],b=z[-8:].reshape(1,4,2))
        return compile_weights(w,L,0,self.wide)
    def start(self,z):
        x=self.x
        self.g=self.E@z[:self.ne];self.p=self.g.clip(.001,.999)
        self.v=self.H@z[self.ne:-8];self.k=x.cost[:,None]+z[-8:].reshape(4,2)[x.j]
        self.th=self.k+4*((1-self.p)/self.p)[:,None]
        # All slots including the artificial absent feature row share padded matrices.
        self.g0=np.r_[self.g,0.];self.v0=np.r_[self.v,0.];self.k0=np.vstack([self.k,[0.,0.]])
    def edges(self,j):
        # g >= .9 AND p(4 + |v| - k) > 4, k = cost + continuation hurdle.
        x=self.x; ne=self.ne
        if j<ne:
            slope=self.E[:,j];q=4+abs(self.v[:,None])-self.k
            usable=q>4/.999;idx,r=np.where(usable&(slope[:,None]!=0))
            cuts=(np.maximum(.9,4/q[idx,r])-self.g[idx])/slope[idx]
            self.change=(np.r_[slope,0.],np.zeros(x.n+1),np.zeros((x.n+1,2)))
        elif j<ne+self.nh:
            slope=self.H[:,j-ne];ok=(self.g>=.90)&(slope!=0);i=np.flatnonzero(ok)
            # Two distinct positive hurdles per row. Include sign zero for a negative threshold.
            pair=np.maximum(self.th[i],0.)
            roots=np.c_[pair,-pair]
            idx=np.repeat(i,4);cuts=((roots-self.v[i,None])/slope[i,None]).ravel()
            self.change=(np.zeros(x.n+1),np.r_[slope,0.],np.zeros((x.n+1,2)))
        else:
            b=j-ne-self.nh;h,r=divmod(b,2);idx=np.flatnonzero((x.j==h)&(self.g>=.9))
            cuts=abs(self.v[idx])-self.th[idx,r]
            d=np.zeros((x.n+1,2));d[idx,r]=1.
            self.change=(np.zeros(x.n+1),np.zeros(x.n+1),d)
        return cuts,x.ix[idx]//4
    def path(self,h,delta):
        rows=self.grid[h]
        dg,dv,dk=self.change
        g=self.g0[rows]+dg[rows]*delta[:,None]
        v=self.v0[rows]+dv[rows]*delta[:,None]
        k=self.k0[rows]+dk[rows]*delta[:,None,None]
        p=g.clip(.001,.999)
        tab=np.where((g[:,:,None]>=.9)&(p[:,:,None]*(4+abs(v[:,:,None])-k)>4),
                     np.where(v[:,:,None]>=0,1,2),0)
        r=np.full(len(h),2);code=np.zeros(len(h),int)
        for j in range(4):
            a=np.where(r==2,tab[:,j,1],np.where(r==1,tab[:,j,0],0))
            code=3*code+a;r-=(a!=0)
        return code
    def score(self,delta):
        code=self.path(self.hh,np.full(len(self.hh),delta))
        q=self.kept@self.val[self.hh,code]
        return q.min() if not self.bad[self.hh,code].any() else -np.inf
    def intervals(self,j):
        edge,h=self.edges(j)
        radius=.35 if j<self.ne else 1.5
        ok=(edge>-radius)&(edge<radius)
        if not ok.any():return np.array([]),np.array([])
        edge=edge[ok];h=h[ok]
        # Each event changes one episode, with all exact ties processed as a group.
        order=np.argsort(edge);edge=edge[order];h=h[order]
        unique,inv=np.unique(edge,return_inverse=True)
        cuts=np.r_[-radius,unique,radius];mid=(cuts[1:]+cuts[:-1])/2
        base=self.path(self.hh,np.full(self.x.hr,mid[0]))
        code=self.path(h,mid[1+inv])
        # Previous episode outcome before the event; simultaneous ties increment only once.
        pos=np.argsort(h,kind='stable');prev=np.zeros_like(h)
        prev[pos]=np.r_[-1,pos[:-1]]
        same=(prev!=-1)&(h==h[prev])
        old=np.where(same,code[prev],base[h])
        dv=self.val[h,code]-self.val[h,old]
        dbad=self.bad[h,code].astype(int)-self.bad[h,old]
        marg=np.zeros((len(mid),len(self.kept),6))
        marg[0]=self.kept@self.val[self.hh,base]
        np.add.at(marg,1+inv,self.kept.T[h,:,None]*dv[:,None,:])
        bounds=marg.cumsum(0).min((1,2))
        hole=np.zeros(len(mid),int);hole[0]=self.bad[self.hh,base].sum();np.add.at(hole,1+inv,dbad)
        return mid,np.where(hole.cumsum()==0,bounds,-np.inf)
    def verify(self,z):
        self.start(z);checks=0
        for j in (0,4,25,self.ne,self.ne+3,self.ne+self.nh-1,len(z)-6,len(z)-1):
            d,v=self.intervals(j)
            expected=np.array([self.score(b)for b in d])
            assert np.allclose(v,expected,atol=1e-11,rtol=0),j
            checks+=len(d)
        return checks
def direct(x,y,w,L,best,wide,n=12):
    o=Sweep(x,y,wide);z=o.pack(L,best);checks=o.verify(z);weights={};trace=[]
    for step in range(1,n+1):
        o.start(z);o.edges(0);start=o.score(0.);assert np.isfinite(start)
        top=start;which=-1;amount=0.;cells=0
        for j in range(len(z)):
            d,v=o.intervals(j);cells+=len(v)
            if len(v) and v.max()>top+1e-10:
                idx=np.flatnonzero(v>=v.max()-1e-11)
                ii=idx[np.argmin(abs(d[idx]))];top=v[ii];which=j;amount=d[ii]
        if which>=0:z[which]+=amount
        u=o.export(w,z);a=evaluate(x,u)[1][None];assert valid(a,y).all()
        score=matrix(x,values(x,y,a,.5))[0].min()
        assert abs(score-top)<1e-10,(step,top,score,which)
        trace.append(dict(wide=wide,step=step,coordinate=which,delta=amount,pre=start,post=score,trades=abs(a).sum(),
                          intervals=cells,brute_checks=checks))
        if step in (1,3,n):weights[step]=u
        if which<0:break
    for j in (1,3,n):weights.setdefault(j,u)
    return weights,trace
