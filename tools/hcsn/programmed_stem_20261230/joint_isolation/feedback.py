"""Small binary64 feedback probe, sharing the certificate's tensor pass."""
import numpy as np

class PairProbe:
    def __init__(self,g,p,reader,parent,child,bank):
        self.g=g
        self.bank=bank
        self.reader=reader
        self.bits=(parent,child)
        # The first address attaining maximum ideal spill into the protected region of tag 29.
        delta=2*(child[29].astype('i4')-parent[29].astype('i4')).reshape(g.N,128,-1)
        weights=np.array([129/128/(1+128.**(2*j-1)) for j in range(8)])
        drift=(weights[bank.HAM]@delta).reshape(g.W,-1)
        drift[811:2048]=0
        i,j=np.unravel_index(drift.argmax(),drift.shape)
        self.ideal=float(drift[i,j])
        tags=[29]+[29^(1<<z) for z in range(len(g.tags))]
        other=int(np.where(delta.reshape(g.W,-1).sum(1)>0)[0][0])
        self.idx=np.r_[np.array(tags)*g.W+i,np.array(tags)*g.W+other]
        self.lane=int(j)
        x=g.pairs(self.idx).astype('f8')
        self.n=len(self.idx)
        self.base=x@p.T
        self.y=[self.base.copy(),self.base.copy()]
        self.pre=self.post=self.after=self.first=0.

    def layer(self,tag,params,parent,overlay):
        n=self.n
        g=self.g
        def step(y,w):
            z=y/np.sqrt(np.mean(y*y,1,keepdims=True)+1.e-6)
            def affine(name):
                a,b=params[name]
                return z@a.T+b
            def sig(x):return 1/(1+np.exp(-x))
            d=affine("drive")
            dt=.05+.95*sig(affine("time"))
            gate=sig(affine("gate"))
            x=np.full((n,g.N),.5)
            b,a=self.bank.step(d[:n],dt[:n],x,x)
            u,_=self.bank.step(d[n:],dt[n:],b,a)
            mix=(gate[:,None,:]*6*(np.vstack([b,u])[:,:,None]-.375)).reshape(2*n,g.W)
            return y+(mix@w.T)/np.sqrt(g.L)
        for which in range(2):
            w=overlay if which==1 and tag==29 else parent
            if which==1 and tag<29:self.y[which]=self.y[0].copy()
            else:self.y[which]=step(self.y[which],w)
            e=np.linalg.norm(self.y[which]-self.base,axis=1)
            self.first=max(self.first,float(e[:n].max()))
            self.post=max(self.post,float(e[n:].max()))
            early=self.idx//g.W>tag
            self.pre=max(self.pre,float(e[n:][early].max(initial=0)))
        if tag>=29:
            other=self.idx//g.W!=29
            self.after=max(self.after,float(np.linalg.norm((self.y[1]-self.y[0])[n:][other],axis=1).max()))

    def record(self):
        g=self.g
        y=[v[self.n:]@self.reader.T for v in self.y]
        valid=self.idx<g.I
        for a,t in zip(y,self.bits,strict=True):
            assert np.array_equal(a[valid]>0,t.reshape(-1,28)[self.idx[valid]])
        shift=y[1]-y[0]
        other=self.idx//g.W!=29
        observed=float(shift[0,self.lane])
        return dict(addresses=self.idx.tolist(),lane=self.lane,ideal=self.ideal,at_lane=observed,
                    outside_delta=abs(observed-self.ideal),other_tag_peak=float(abs(shift[other]).max()),
                    source_residual=self.first,pre_feedback=self.pre,total_feedback=self.post,
                    other_tag_state_difference=self.after,
                    min_signed=float(min(abs(a[valid]).min() for a in y)),
                    invalid_max=float(max(abs(a[~valid]).max(initial=0) for a in y)))
