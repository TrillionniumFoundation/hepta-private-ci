"""A common hidden state: one row's signal changes other rows' actions.
Solve both Bayes recourse and an ex ante minimax interval on the prior.
"""
import hashlib
import json
import numpy as np
from recourse import bits, combos, TILES, MASK, product_prob, late_min, late_actions


def instance():
    # One accurate preview identifies which kind of revision is valuable.
    # Seven regular rows carry no information about the common regime.
    e=np.full((2,8),2.9)
    p=np.full((2,8),.5)
    p[:,0]=[.015,.985]
    q=np.full((2,8,2),.5)
    m=np.full((2,8,2),2.85)
    m[:,0]=2.89
    m[:,:,0]+=.05
    m[:,0,0]=2.89
    l=np.zeros((2,8,2,2,8))
    for w in (0,1):
        for i in range(8):
            for b in (0,1):
                for c in (0,1):
                    if i==0:
                        l[w,i,b,c]=2.89
                    else:
                        # Past the 4 mandatory text reads, resources are shared.
                        gain=(MASK&(2 if w==0 else 8))!=0
                        l[w,i,b,c]=(2.55+.12*b+.13*c-.012*i
                                     -gain*(.95 if w==0 else 1.2)-.025*((MASK&4)!=0))
    return e,m,l,p,q


def posterior_rows(family,t):
    # Independent mixture approximation, preserving each row's entire marginal.
    e,m,l,p,q=family
    w=np.array([1-t,t])
    pb=np.stack((1-p,p),2)
    joint=pb[:,:,:,None]*np.stack((1-q,q),3)
    pbw=pb*w[:,None,None]
    full=joint*w[:,None,None,None]
    return w@e,(pbw*m).sum(0)/pbw.sum(0),((full[...,None]*l).sum(0)/full.sum(0)[...,None]),(
           w@p),full[:,:,:,1].sum(0)/pbw.sum(0)


def matrices(family,s):
    e,m,l,p,q=family
    z=bits(len(s))
    tloc=combos(len(s),4)
    t=s[tloc]
    b=z[:,tloc]
    before=m[:,s,z].sum(-1)+e.sum(-1)[:,None]-e[:,s].sum(-1)[:,None]
    prob=product_prob(p[:,s])
    head=m[:,t,b].sum(-1)
    tails=product_prob(q[:,t,b])
    data=l[:,t[:,None,:],b[:,:,None,:],bits(4)[None,None,:,:]]
    return prob,before,head,tails,data,t


def cost(family,prior,h=5,cap=772,fixed=False):
    sets=combos(8,h)
    best=np.inf
    # Enumerate actions only after combining the joint mass of both regimes.
    for s in sets:
        prob,before,current,tails,data,t=matrices(family,s)
        wb=np.array([1-prior,prior])[:,None]*prob
        wc=wb[:,:,None,None]*tails
        unnormalized=(wc[...,None,None]*data).sum(0)
        gain=(wb[:,:,None]*current).sum(0)-late_min(unnormalized,cap).sum(-1)
        action=np.full(len(gain),gain.sum(0).argmax()) if fixed else gain.argmax(1)
        value=(before*wb).sum()-gain[np.arange(len(gain)),action].sum()
        if value<best:
            best=float(value)
            chosen=unnormalized[np.arange(len(gain)),action]
            rule=(s,action,late_actions(chosen,cap))
    risk=execute(family,rule,h,cap)
    assert abs(np.array([1-prior,prior])@risk-best)<1.e-9
    return best,risk,rule


def execute(family,rule,h=5,cap=772):
    s,action,u=rule
    prob,before,current,tails,data,t=matrices(family,s)
    b=np.arange(len(action))
    assert (TILES[u].sum(-1)<=cap).all()
    chosen=data[:,b,action]
    final=np.take_along_axis(chosen,u[None,...,None],axis=-1)[...,0].sum(-1)
    middle=before-current[:,b,action]+(tails[:,b,action]*final).sum(-1)
    return (prob*middle).sum(-1)


def summarize(risk,plan):
    s,action,masks=plan
    return dict(cost=risk.tolist(),S=s.tolist(),T_count=len(np.unique(action)),
                policy=hashlib.sha256(action.astype('u1').tobytes()+masks.astype('u1').tobytes()).hexdigest())


def robust(family,lo=.15,hi=.85):
    # Lower envelope of affine costs. Intersect active supports at opposite endpoints.
    policies=[]
    def query(t):
        value,v,a=cost(family,t)
        policies.append(dict(prior=t,bayes=value,**summarize(v,a)))
        return v
    left,right=query(lo),query(hi)
    if left[1]<=left[0]:
        return dict(bound=policies[0]['bayes'],prob=[1.],active=[0],queries=policies)
    if right[1]>=right[0]:
        return dict(bound=policies[1]['bayes'],prob=[1.],active=[1],queries=policies)
    i,j=0,1
    for _ in range(80):
        d=left[1]-left[0]
        a=right[0]-right[1]
        x=(right[0]-left[0])/(a+d)
        assert lo-1e-11<=x<=hi+1e-11
        # Mixture of the two current policies flattens the cost in both regimes.
        prob=a/(a+d)
        upper=prob*left+(1-prob)*right
        assert abs(upper[0]-upper[1])<1.e-10
        col=query(float(x))
        lower=policies[-1]['bayes']
        assert lower<=upper.mean()+1.e-10
        if upper.mean()-lower<1.e-9:
            return dict(bound=lower,upper=float(upper.mean()),active=[i,j],prob=[float(prob),float(1-prob)],
                        least_favorable=float(x),queries=policies)
        if col[1]>=col[0]:
            i,left=len(policies)-1,col
        else:
            j,right=len(policies)-1,col
    raise ArithmeticError('incomplete envelope')


def specialized():
    e,m,l,p,q=instance()
    p[:,0]=[.09,.91]
    for j in range(8):
        if j==0:
            l[:,j]=1.85
        else:
            for w in (0,1):
                strong=(j==4 or (j<4)==(w==0))
                for b in (0,1):
                    for c in (0,1):
                        bonus=.9 if strong else .24
                        l[w,j,b,c]=2.4+.08*b+.13*c-bonus*((MASK&(2 if w==0 else 8))!=0)
    return e,m,l,p,q


def run():
    family=instance()
    out={}
    from recourse import solve,conditional_choices
    prior=.5
    for name,fixed in [('adaptive',False),('precommitted',True)]:
        best,risk,plan=cost(family,prior,fixed=fixed)
        out[name]=dict(value=best,**summarize(risk,plan))
    e,m,l,p,q=posterior_rows(family,prior)
    approx=solve(e,m,l,p,q,h=5)
    s=approx['S']
    t=conditional_choices(approx['T_table'],8,s,bits(5))[0]
    loc=np.searchsorted(s,t)
    b=np.take_along_axis(bits(5),loc,axis=1)
    d=combos(5,4)
    action=np.array([np.flatnonzero(np.all(d==row,axis=1))[0] for row in loc])
    y=late_actions(l[t[:,None,:],b[:,None,:],bits(4)[None,:,:]],772)
    v=execute(family,(s,action,y))
    out['independent']=dict(value=float(v.mean()),predicted=float(approx['value']),
                            **summarize(v,(s,action,y)))
    out['robust']=robust(family)
    assert 0 in out['adaptive']['S'] and 0 not in s
    assert out['adaptive']['value']+1.e-6<v.mean()
    spec=specialized()
    extra={}
    for static in (False,True):
        value,risk,a=cost(spec,.5,fixed=static)
        extra['static' if static else 'feedback']=dict(value=value,**summarize(risk,a))
    extra['minimax']=robust(spec)
    out['specialized']=extra
    return out


if __name__=='__main__':
    print(json.dumps(run(),indent=2,allow_nan=False))
