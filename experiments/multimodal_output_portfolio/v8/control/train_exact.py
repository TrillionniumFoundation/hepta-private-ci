"""Synthetic four-head problem with learnable encoder, sensing and decoding.
Appended verbatim to recourse.py for standalone remote execution.
"""
if 'second_table' not in globals():
    from recourse import (bits, MASK, TILES, combos, np, json, Path,
                          derivative, solve, conditional_choices, product_prob)
import math

SIGNS=2*bits(4)-1
ACTIONS=bits(4)
CANDIDATES=bits(4)[MASK]
GAMMA=1.2
ERR=(ACTIONS[:,None,:]!=ACTIONS[None,:,:]).astype(float)
LOSS=(ERR@np.array([.47,.20,.18,.25])+.36*(ERR[:,:,2]!=ERR[:,:,3])
      +.28*(ERR[:,:,0]!=ERR[:,:,1])+.12*(ERR.sum(-1)>0))
EXPL=np.exp(GAMMA*LOSS)
GEN=np.array([[.8,-.3,.1,.5],[.2,.6,-.8,-.3],[-.1,.7,.2,.2],[.4,.3,.7,-.7]])


def population(n,seed):
    x=np.random.default_rng(seed).uniform(-1.3,1.3,(n,4))
    y=SIGNS
    w=np.exp((x@GEN)@y.T+.4*(y[:,2]*y[:,3])+.15*(y[:,0]*y[:,1]))
    truth=w/w.sum(1,keepdims=True)
    return x,truth


def law(w,x,truth):
    # Actions are sampled only at delivery. A middle stop refreshes text.
    # At a final observation, the rows outside the new mask keep the early logits.
    n=len(x)
    u=np.tanh(x@w[:16].reshape(4,4))
    base=u@w[16:32].reshape(4,4)
    sb=2*np.arange(2)-1
    a=.85*np.tanh(u@w[32:36])
    d=.85*np.tanh(u@w[36:40])
    # Fixed norm sensors. There is no free gain from increasing a scale.
    bscore=2.1*(np.cos(a[:,None])*SIGNS[:,0]+np.sin(a[:,None])*SIGNS[:,1])
    cscore=2.1*(np.cos(d[:,None])*SIGNS[:,3]+np.sin(d[:,None])*SIGNS[:,2])
    bb=1/(1+np.exp(-sb[None,:,None]*bscore[:,None,:]))
    cc=1/(1+np.exp(-sb[None,:,None]*cscore[:,None,:]))
    den=truth[:,None,:]*bb
    bmass=den.sum(-1)
    btruth=den/bmass[...,None]
    full=btruth[:,:,None,:]*cc[:,None,:,:]
    cmass=full.sum(-1)
    ctruth=full/cmass[...,None]
    mb=base[:,None,:]+sb[None,:,None]*w[40:44]
    mid_logits=base[:,None,:]+(mb-base[:,None,:])*np.array([1,0,0,0])
    mc=mb[:,:,None,:]+sb[None,None,:,None]*w[44:48]
    end=base[:,None,None,None,:]+(mc[:,:,:,None,:]-base[:,None,None,None,:])*CANDIDATES
    def risk(logits,conditional):
        # Conditional exponential moment, integrating 16 targets and 16 draws.
        weight=np.exp(logits@ACTIONS.T)
        prob=weight/weight.sum(-1,keepdims=True)
        return (prob*(conditional@EXPL)).sum(-1)
    return (risk(base,truth),risk(mid_logits,btruth),
            risk(end,ctruth[:,:,:,None,:]),bmass[:,1],cmass[:,:,1])


def evaluate(w,data,h,grad=False,drop_signal=False):
    tab=law(w,*data)
    sol=solve(*tab,h=h)
    n=len(tab[0])
    risk=math.log(sol['value']/n)/GAMMA
    if not grad:
        return risk,math.log(sol['static']/n)/GAMMA,sol
    ds=derivative(*tab,sol)
    # No differentiation through the discrete maximizer. Differentiate the
    # active policy's smooth table by complex step, retaining both mass terms.
    count=3 if drop_signal else 5
    def vjp(j):
        v=w.astype(complex)
        v[j]+=1.e-22j
        z=law(v,*data)
        return sum((ds[i]*z[i].imag).sum() for i in range(count))/1.e-22
    g=np.array([vjp(j) for j in range(len(w))])/(GAMMA*sol['value'])
    return risk,g


def reference(tab,h):
    # Independent enumeration of all first subsets, middle observations,
    # continuation subsets, final observations and 4096 possible joint masks.
    e,m,l,p,q=tab
    n=len(e)
    mask=np.array(list(itertools.product(range(8),repeat=4)),dtype=int)
    mask=mask[TILES[mask].sum(1)<=772]
    assert len(mask)>0
    table={}
    events=list(itertools.product([0,1],repeat=4))
    for t in itertools.combinations(range(n),4):
        for b in events:
            base=sum(m[i,z] for i,z in zip(t,b))
            after=0.
            for c in events:
                prob=math.prod(q[i,z] if a else 1-q[i,z] for i,z,a in zip(t,b,c))
                val=sum(l[i,z,a,mask[:,j]] for j,(i,z,a) in enumerate(zip(t,b,c)))
                after+=prob*val.min()
            table[t,b]=base-after
    best=static=float('inf')
    for s in itertools.combinations(range(n),h):
        ts=list(itertools.combinations(s,4))
        v=np.zeros(len(ts))
        adaptive=0.
        for b in itertools.product([0,1],repeat=h):
            obs=dict(zip(s,b))
            pr=math.prod(p[i] if z else 1-p[i] for i,z in obs.items())
            init=sum(m[i,obs[i]] if i in s else e[i] for i in range(n))
            values=np.array([init-table[t,tuple(obs[i] for i in t)] for t in ts])
            v+=pr*values
            adaptive+=pr*values.min()
        best=min(best,adaptive)
        static=min(static,v.min())
    return best,static


def checks():
    rng=np.random.default_rng(86188)
    worst=0.
    for j in range(3):
        n=6
        z=[rng.uniform(.05,.95,s) for s in ((n,),(n,2),(n,2,2,8),(n,),(n,2))]
        if j==0:
            z[3][0]=0.
            z[4][1,0]=1.
        ref=reference(z,5)
        sol=solve(*z,h=5)
        worst=max(worst,max(abs(ref[i]-sol[a]) for i,a in enumerate(['value','static'])))
        derivative(*z,sol)
    assert worst<1e-11
    # Non-informative observations give equal values.
    z[1][:,1]=z[1][:,0]
    z[2][:,1]=z[2][:,0]
    z[4][:,1]=z[4][:,0]
    tie=solve(*z,h=5)
    assert abs(tie['value']-tie['static'])<1.e-11
    w=rng.normal(0,.45,48)
    data=population(7,7201)
    _,g=evaluate(w,data,5,True)
    _,partial=evaluate(w,data,5,True,True)
    fd=[]
    for direction in np.eye(len(w)):
        a=evaluate(w+direction*1e-5,data,5)[0]
        b=evaluate(w-direction*1e-5,data,5)[0]
        fd.append((a-b)/2e-5)
    err=float(abs(g-fd).max())
    bad=float(abs(partial-fd).max())
    assert err<2e-7 and bad>1e-5
    return dict(brute_max=worst,coordinates=len(w),max_error=err,dropped_masses=bad)


def train(seed,steps=48):
    rng=np.random.default_rng(seed)
    w=rng.normal(0,.35,48)
    w[40:44]=[.7,.1,0.,0.]
    w[44:48]=[0.,0.,.25,.9]
    init=w.copy()
    mm=vv=0.
    curve=[]
    for k in range(1,steps+1):
        value,g=evaluate(w,population(8,seed+10*k),5,True)
        if k%8==1:
            curve.append(value)
        mm=.9*mm+.1*g
        vv=.99*vv+.01*g*g
        w-=.06*(mm/(1-.9**k))/(np.sqrt(vv/(1-.99**k))+1.e-7)
    tests=[]
    for j in range(2):
        data=population(16,seed+3000+j)
        old=evaluate(init,data,8)
        adaptive,static,sol=evaluate(w,data,8)
        assert adaptive<=static+1.e-10
        tests.append(dict(initial=old[0],adaptive=adaptive,pre=static,
                          roots=sol['plans'],first=sol['S'].tolist(),
                          feedback_gain=static-adaptive))
    return dict(seed=seed,steps=steps,curve=curve,tests=tests)


if __name__=='__main__':
    import itertools
    report=dict(check=checks(),train=[train(seed) for seed in (9442,41157,60883)])
    Path('result.json').write_text(json.dumps(report,allow_nan=False,separators=(',',':')))
    print(report)
