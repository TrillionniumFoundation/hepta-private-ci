"""Exact finite path expectation and analytic policy gradients for the control readout."""
from game import *
from scipy.special import softmax, expit, logsumexp
class Objective:
    def __init__(self,x,y,wide):
        self.x=x;self.E=np.c_[np.ones(x.n),x.E];self.H=x.H if wide else x.base
        self.dim=self.H.shape[1];self.wide=wide
        paths=np.array([p for p in product((0,1,-1),repeat=4)if sum(map(abs,p))<=2])
        assert paths.shape==(33,4)
        self.paths=paths;H=x.hr;K=len(paths)
        # Masked outages use a training penalty only. Realized withdrawals remain unpriced in scoring.
        allp=paths[None,:,:,None]*y[:,None,:,0].reshape(H,1,4,3)-y[:,None,:,1].reshape(H,1,4,3)-.5
        pnl=np.where(paths[None,:,:,None]!=0,allp,0.)
        cash=np.nan_to_num(pnl,nan=-4.).sum(2);ndu=0.
        for j in (3,2,1,0):ndu=np.nan_to_num((pnl[:,:,j]+G*ndu).clip(-4,4),nan=-4.)
        self.returns=np.stack([cash,ndu],-1)
        slots=np.zeros((H,4),bool);slots.reshape(-1)[x.ix]=True
        self.legal=~((paths[None]!=0)&~slots[:,None]).any(2)
        self.occ=np.zeros((K,4,2,3))
        for i,v in enumerate(paths):
            r=2
            for j,a in enumerate(v):
                if r>0:self.occ[i,j,r-1,0 if not a else 1 if a>0 else 2]=1.
                r-=abs(a)
        self.occ=self.occ.reshape(K,-1)
        self.kept=omissions(x)[0]@(x.days[:,None]==x.h)
        self.width=self.E.shape[1]
    def initial(self,seed,base):
        g=np.r_[base['gate_0'],base['gate_1'][:,0]]
        z=np.r_[base['odd_1'][:,0],np.zeros(self.dim-60)]
        b=np.repeat(.1,8)
        if seed>=0:
            rng=np.random.default_rng(seed)
            z=rng.normal(0.,.06,self.dim)
            b=np.full(8,.4)
        return np.r_[g,z,b]
    def split(self,theta):
        return theta[:self.width],theta[self.width:-8],theta[-8:].reshape(4,2)
    def weights(self,theta,w):
        g,d,b=self.split(theta)
        L=B(spec=[[0,0,1,0,0]],gate=g[None],direction=np.r_[d,np.zeros(67-self.dim)][None],tau=[0.],b=b[None])
        return compile_weights(w,L,0,self.wide)
    def obj(self,theta,temp=.1,tail=.01):
        g,d,b=self.split(theta);x=self.x
        raw=self.E@g;p=raw.clip(.001,.999)
        v=self.H@d;Z=np.c_[v,-v][:,None,:]-x.cost[:,None,None]-b[x.j,:,None]
        q=p[:,None,None]*(4+Z)-4;gate=8*(raw-.90)[:,None,None]
        # Smooth AND for the gate and signed Q. As temp tends to zero the sign test is exact.
        # Gate composition is used only to scale positive trade masses. Sign order is preserved.
        u=-np.logaddexp(-q/temp,-gate/temp)
        logit=np.concatenate([np.zeros((x.n,2,1)),u],2)
        logp=logit-logsumexp(logit,axis=2,keepdims=True);prob=np.exp(logp)
        pad=np.zeros((4*x.hr,2,3));pad[x.ix]=logp
        L=pad.reshape(x.hr,-1)@self.occ.T
        paths=np.where(self.legal,np.exp(L),0.)
        assert np.max(abs(paths.sum(1)-1.))<1.e-10
        pay=np.einsum('hp,hplm->hlm',paths,self.returns)
        scenario=(self.kept@pay.reshape(x.hr,6))
        objective=-tail*(logsumexp(-scenario/tail)-np.log(scenario.size))
        stress=softmax(-scenario/tail,axis=None)
        w=(self.kept.T@stress).reshape(x.hr,3,2)
        path_credit=paths*np.einsum('hlm,hplm->hp',w,self.returns)
        oc=(path_credit@self.occ).reshape(4*x.hr,2,3)[x.ix]
        dlogit=(oc-oc.sum(2,keepdims=True)*prob)[:,:,1:]/temp
        trade=expit((gate-q)/temp);dQ=dlogit*trade
        dp=(dQ*(4+Z)).sum((1,2))*((raw>.001)&(raw<.999))
        dp+=8*(dlogit*(1-trade)).sum((1,2))
        dZ=dQ*p[:,None,None]
        dg=self.E.T@dp;dd=self.H.T@(dZ[:,:,0]-dZ[:,:,1]).sum(1)
        db=-np.column_stack([np.bincount(x.j,weights=dZ[:,i].sum(1),minlength=4)for i in range(2)])
        return float(objective),np.r_[dg,dd,db.ravel()]
    def checks(self,theta):
        rng=np.random.default_rng(153);out=[]
        for temp in (.7,.25,.10):
            f,g=self.obj(theta,temp)
            for _ in range(4):
                d=rng.normal(size=len(g));d/=np.linalg.norm(d)
                a=self.obj(theta+1e-6*d,temp)[0];b=self.obj(theta-1e-6*d,temp)[0]
                out.append(abs((a-b)*5e5-g@d))
        assert max(out)<1e-7
        return max(out)
def train(x,y,w,L,best,wide,seed,n=640):
    o=Objective(x,y,wide);theta=o.initial(seed,w)
    if seed==-2:
        g,d,s,t,c=L.spec[best]
        theta=np.r_[L.gate[g],s*L.direction[d,:o.dim],(L.tau[t]+L.b[c]).ravel()]
    check=o.checks(theta)
    def one(q):
        W=o.weights(q,w)
        return evaluate(x,W)[1]
    updates=[];acts=[];iterations=[];objs=[];m=v=0.
    origin=theta.copy();rates=np.r_[np.full(o.width,.002),np.full(o.dim,.012),np.full(8,.02)]
    for i in range(1,n+1):
        temp=.4*(.06/.4)**((i-1)/(n-1));f,g=o.obj(theta,temp)
        g-=.0005*(theta-origin)
        m=.9*m+.1*g;v=.999*v+.001*g*g
        theta=theta+rates*(m/(1-.9**i))/(np.sqrt(v/(1-.999**i))+1e-8)
        if i in (16,64) or i%10==0:
            updates.append(theta.copy());acts.append(one(theta));iterations.append(i);objs.append(f)
    a=np.stack(acts);complete=valid(a,y);u=matrix(x,values(x,y,a,.5))[0].min(1)
    best=int(np.argmax(np.where(complete,u,-np.inf))) if complete.any() else None
    rec=[dict(wide=wide,seed=seed,iteration=i,pre_update_smooth=objs[j],trades=abs(a[j]).sum(),complete=int(complete[j]),
              hard_margin_if_complete=float(u[j])if complete[j]else '',directional_error_max=check) for j,i in enumerate(iterations)]
    picks={'last':n,'16':16,'64':64}
    if best is not None:picks['selected']=iterations[best]
    return {k:o.weights(updates[iterations.index(i)],w)for k,i in picks.items()},rec
