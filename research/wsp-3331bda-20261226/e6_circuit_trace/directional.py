"""Directional recovery certificates. Data for the current hypothesis only."""
from dense_solver import *


class Support:
    def __init__(self,h,y,r):
        self.h=dyadic(h)
        self.y=dyadic(y)
        self.r=dyadic(r)
        self.P=np.linalg.pinv(h)
        self.null=np.linalg.qr(h,mode='complete')[0][:,-1]
        self.s=y
        self.t=r

    def upper(self,x):
        # d0 + lambda * null. Include the origin and all finite breakpoints.
        u=x@self.P
        m=abs(self.null)>1.e-17
        lm=np.r_[0.,-u[m]/self.null[m]]
        rows=u+lm[:,None]*self.null
        value=rows@self.s+abs(rows)@self.t
        chosen=rows[int(np.argmin(value))]
        # Approximate minimization cannot invalidate the subsequent exact bound.
        d=dyadic(chosen)
        residual=D*dyadic(x)-d@self.h
        numerator=d@self.y+abs(d)@self.r+4*sum(abs(residual))
        return upper(F(numerator,D**2))


def supports(H,obs):
    blocks=[]
    for k,h in enumerate(H):
        y,r=data(obs.y[k],obs.bits,k)
        pool=[]
        for i in exclude(h,y,r):
            keep=np.arange(len(h))!=i
            pool.append(Support(h[keep],y[keep],r[keep]))
        assert pool
        blocks.append(pool)
    return blocks


def range_at(sources,x):
    bounds=[]
    for directions in sources:
        lo=-max(a.upper(-x)for a in directions)
        hi=max(a.upper(x)for a in directions)
        assert lo<=hi
        bounds.append((lo,hi))
    (bl,bu),(wl,wu),(rl,ru),(pl,pu)=bounds
    tl,tu=np.tanh(.5*bl),np.tanh(.5*bu)
    left=np.array([0.,wl,rl-wu,pl-wu,-tu,tl])-2.e-12
    right=np.array([0.,wu,ru-wl,pu-wl,-tl,tu])+2.e-12
    return left,right


def certify(policy,ctx,panel,uncertainty,sources):
    u,w,r,p=uncertainty
    width=np.array([0.,w,r+w+1.e-13,p+w+1.e-13,.5*u,.5*u])
    checked=[];margins=[];coarse=[];problems=[]
    def visit(world,s):
        legal=ctx.legal(world,s)
        pred=policy.predict(world,s)
        x=np.r_[ctx.public_features(world,s),pred['mass'],pred['bank']]
        net=policy.network
        h=np.tanh(net['w1']@x+net['b1'])
        err=width*float(1+sum(abs(h)))*(1+1.e-12)+2.e-12
        scores=np.where(legal,pred['q'],-np.inf)
        i=int(np.argmax(scores))
        m=scores[i]-err[i]-max(t+err[j]for j,t in enumerate(scores)if i!=j)
        coarse.append(float(m))
        if m<=1.e-12:
            lo,hi=range_at(sources,np.r_[h,1.])
            candidates=[(lo[i]-hi[j],j)for j in range(6)if j!=i and legal[j]]
            m,j=min(candidates)
            if m<=1.e-12:problems.append([world['id'],s['tick'],i,j,float(m)])
        margins.append(float(m))
        if i in (0,4,5):return
        due=ctx.due_request(world,s,i)
        options=[None]if due is None else [
            dict(observation_tick=due,failure=True),
            dict(observation_tick=due,observation=0),
            dict(observation_tick=due,observation=1)]
        for c in options:visit(world,ctx.successor(world,s,i,c))
    for world in panel:
        start=len(margins)
        visit(world,ctx.initial(world))
        checked.append((min(coarse[start:])>1.e-12,min(margins[start:])>1.e-12))
    return dict(states=len(margins),worlds=sum(t for _,t in checked),
                coarse_worlds=sum(t for t,_ in checked),
                refined=sum(v<=1.e-12 for v in coarse),smallest=min(margins),unknown=problems)
