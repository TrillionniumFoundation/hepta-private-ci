"""Exact rational parameter bounds plus HIA/common-drive diagnostics."""
from fractions import Fraction as F
from dataclasses import replace
from math import nextafter,inf
import numpy as np
from lease_setup import need,clone

def spectral_micro(w):
    """Exact integer upper bound for spectral norm; no floating-point SVD."""
    data=[float(v).as_integer_ratio() for v in w.flat]
    q=max(b for _,b in data)
    Z=np.array([a*(q//b) for a,b in data],dtype=object).reshape(w.shape)
    costs=[]
    for H in [Z.T@Z,Z@Z.T]:
        # ||W||^8 <= ||(W* W)^4||_infty
        G=H@H;G=G@G
        costs.append(int(max(abs(G).sum(axis=1))))
    h=min(costs)*10**48
    i,j=0,1
    while (j*q)**8<h:j*=2
    while j-i>1:
        k=(i+j)//2
        if (k*q)**8>=h:j=k
        else:i=k
    return j if h else 0

def e_bounds(x):
    x=F(x)
    need(0<=x<6,'range')
    term=total=F(1)
    for i in range(1,48):
        term=term*x/i
        total+=term
    return total,total+term*x/(48-x)

def sigmoid_upper(x):
    x=F(x)
    if x<=0:return 1/(1+e_bounds(-x)[0])
    return 1-1/(1+e_bounds(x)[1])

def ceil_micro(x):
    return -(-x*10**6//1)

def matrix_bounds(m):
    cfg=m.config
    need((cfg.layers,cfg.width,cfg.rms_eps,cfg.dt_min,cfg.dt_max)==(2,64,1e-6,.05,1.),'clock')
    need(F(float(cfg.effective_residual_scale))<=F('.708'),'residual scale')
    # eps as the actual binary64 rational can be marginally below 10^-6.
    rms=F('1000.001')
    need(F(cfg.rms_eps)*rms*rms>=1,'RMS')
    gram={k:spectral_micro(x) for k,x in m.core.items() if k.endswith('.weight')}
    L=[];B=[];A=[];G=[];DT=[]
    for i in range(2):
        prefix='blocks.'+str(i)+'.'
        def norm(k):return F(gram[prefix+k+'.weight'],10**6)
        def maxbias(k):return F(float(m.core[prefix+k+'.bias'].max()))
        def minbias(k):return F(float(m.core[prefix+k+'.bias'].min()))
        gate=sigmoid_upper(maxbias('gate')+8*norm('gate'))
        low=1-sigmoid_upper(-minbias('time')+8*norm('time'))
        tau=F(cfg.dt_min)+(1-F(cfg.dt_min))*low
        need(1/e_bounds(tau/2)[0]<=F('.971'),'clock exponent')
        G.append(ceil_micro(gate));DT.append(int(tau*10**6))
        term=F(3,2)*(1-1/e_bounds(F(1,2))[1])*norm('drive')+F(19,80)*norm('time')
        L.append(ceil_micro(term*rms))
        B.append(ceil_micro(F('.708')*norm('out')*F(15,16)*rms*norm('gate')))
        A.append(ceil_micro(F('.708')*norm('out')*6*gate))
    cross=F(L[1]*A[0],10**12)
    return dict(matrices=gram,gate_max=G,time_floor=DT,L=L,beta=B,kappa=A,
        cross=ceil_micro(cross),weighted_ratio=ceil_micro(F('.971')*(1+cross/32)))

def identify(m):
    plan=matrix_bounds(m)
    need(plan['weighted_ratio']<=985000 and plan['cross']<=460000
         and max(plan['kappa'])<=1610 and max(plan['beta'])<=84000,'contract')
    # Readout partition is an exact check on binary32 rows
    W=m.readout
    dense=[0,2,3,4,6]
    target=np.zeros_like(W[20:24])
    target[0,-3]=-1;target[1,-3]=1;target[2,-2]=.5;target[3,-1]=-1
    need(np.array_equal(W[20:24],target),'ACT')
    need(np.array_equal(W[4:8],np.eye(4,71,k=64)),'MEM')
    need(sum(F(float(w)) for w in m.memory_weights)<=1,'actual mass')
    maxpair=maxrow=F(0)
    for k in dense:
        rows=W[4*k:4*k+4]
        need(not rows[:,64:70].any(),'dense profile')
        def sq(a):return sum(F(float(x))**2 for x in a)
        for a in rows:
            maxrow=max(maxrow,sq(a[:64]))
            for b in rows:
                # Fractions avoid assumptions about exact differences
                maxpair=max(maxpair,sum((F(float(x))-F(float(y)))**2 for x,y in zip(a[:64],b[:64])))
    need(maxrow<=F(4,5)**2 and maxpair<=F(6,5)**2,'logits')
    plan.update(squared_row_max=str(maxrow),squared_row_pair_max=str(maxpair))
    return plan

def bound_edit(delta):
    d0=F(3,2)*F(delta)
    d1=F('.46')*d0/F('.029')
    h=F('.00161')*(F('1.084')*d0+d1)
    def upward(x):return nextafter(float(x),inf)
    return dict(layer0=upward(d0),layer1=upward(d1),hidden=upward(h),
            scalar_dense=upward(F('.8')*h),preserve_top1_above=upward(F('1.2')*h),
            scalar_MEM=upward(2*d1),scalar_ACT=0.)

def errors(a,b):
    d=np.sqrt(np.sum(np.maximum(abs(a.boundary-b.boundary),abs(a.ready-b.ready))**2,axis=1))
    return *map(float,d),np.sqrt(np.sum((a.memory-b.memory)**2,axis=0))

def pairscan(m,n):
    cfg=identify(m)
    delta=2**-10
    edited=dict(m.core)
    bias=edited['blocks.0.drive.bias'].copy()
    p=F(float(bias[0]));bias[0]+=delta
    need(F(float(bias[0]))-p==F(delta),'actual storage')
    edited['blocks.0.drive.bias']=bias
    other=clone(m,core=edited)
    b=bound_edit(delta)
    r=np.random.default_rng(66087)
    seq=r.uniform(-1,1,(256,32))
    seq[::8]=0;seq[1::8]*=2**-7;seq[:,0]=0;seq[32::64,0]=1;seq[64::64,0]=-1
    ts=[0.,1e-9,1e6,.125,.001,0.,2.,1.]*32
    tt=m.initial();p=other.initial()
    # An independent admissible frontier; not a claim of historical reachability.
    initial=replace(tt,boundary=r.uniform(0,1,tt.boundary.shape),ready=r.uniform(0,1,tt.ready.shape),
        memory=r.uniform(0,1,tt.memory.shape))
    ref=clone(m,backend='numpy');rr=ref.initial()
    alt=initial
    d0,d1,q=errors(tt,alt)
    alpha=.971;K=.460
    e0,e1,E=d0,d1,q.copy()
    observed=np.zeros(5)
    certified=switched=failed=0
    summary=[];excess=[];ratios=[]
    dense=[0,2,3,4,6]
    calls=n.calls
    for i,(x,dt) in enumerate(zip(seq,ts),1):
        y,tt,h=m.step(x,tt,elapsed=dt,native=n)
        u,p,j=other.step(x,p,elapsed=dt,native=n)
        z,alt,l=m.step(x,alt,elapsed=dt,native=n)
        z0,rr,l0=ref.step(x,rr,elapsed=dt)
        for a,d in [(y,z0),(h,l0),(tt.boundary,rr.boundary),(tt.ready,rr.ready),(tt.memory,rr.memory)]:
            need(a.tobytes()==d.tobytes(),'NumPy/HIA bit parity')
        f0,f1,w=errors(tt,p)
        dist=np.array([f0,f1,np.linalg.norm((h-j)[:64]),
            max(abs(y[4*k:4*k+4]-u[4*k:4*k+4]).max() for k in dense),abs(y[4:8]-u[4:8]).max()])
        need(np.all(dist<np.array([b[key] for key in ['layer0','layer1','hidden','scalar_dense','scalar_MEM']])+1e-12)
             and np.array_equal(y[20:24],u[20:24]),'edit budget')
        observed=np.maximum(observed,dist)
        for k in dense:
            source=y[4*k:4*k+4];target=u[4*k:4*k+4]
            ok=np.diff(np.sort(source)[-2:])[0]>b['preserve_top1_above']
            changed=source.argmax()!=target.argmax()
            certified+=int(ok);switched+=int(changed);failed+=int(ok and changed)
        a0,a1,Q=errors(tt,alt)
        dec=np.exp(-dt*m.rates)
        excess.extend([a0-alpha*d0,a1-alpha*d1-K*a0,
            np.linalg.norm((h-l)[:64])-.00161*(1.084*a0+a1),
            float((Q-dec*q-(1-dec)*a1).max())])
        if max(d0,d1/32)>1e-9:ratios.append(max(a0,a1/32)/max(d0,d1/32))
        d0,d1,q=a0,a1,Q
        e0=alpha*e0;e1=min(8.,alpha*e1+K*e0)
        E=dec*E+(1-dec)*min(e1,2.)
        need(a0<=e0+1e-11 and a1<=e1+1e-11 and np.all(Q<=E+1e-11),'trajectory')
        if i in (1,2,8,32,64,128,256):
            summary.append(dict(step=i,observed=[a0,a1,float(Q.max())],upper=[e0,e1,float(E.max())]))
    need(failed==0 and max(excess)<=1e-12 and n.calls-calls==256*3*376,'pair audit')
    results=dict(parameter_micro=cfg,exact_bias_change=delta,child_core=other.core_id,edit_bound=b,
          script_model_steps_hia=256*3,numpy_reference_steps=256,hia_affine_calls=n.calls-calls,
          observed_max=observed.tolist(),max_single_step_bound_excess=max(excess),
          finite_ratio_at_above_1e_9=max(ratios),trajectory=summary,top1_dense_comparisons=256*len(dense),
          certified_by_margin=certified,switches_all=switched,switches_certified=failed)
    results['small_margin_counterexample']=flip(m,other,n)
    # Projection of receipt coordinate, calendar time and theta inhibit full contraction
    x=np.zeros(32);st=replace(m.initial(),cursor=1,receipt=1,receipt_cursor=0)
    back=replace(st,receipt=-1,memory=np.full(st.memory.shape,.25))
    calls=n.calls
    for i in range(32):
        y,st,_=m.step(x,st,elapsed=0.,native=n)
        z,back,_=m.step(x,back,elapsed=0.,native=n)
    diffs=(float(abs(st.memory-back.memory).max()),int(y[20:24].argmax()),int(z[20:24].argmax()))
    need(diffs==(.25,1,0),'calendar case')
    x[0]=1
    _,st,_=m.step(x,st,elapsed=1.,native=n)
    _,back,_=m.step(x,back,elapsed=1.,native=n)
    need(st.receipt==back.receipt and st.receipt_cursor==back.receipt_cursor and
         abs(st.memory-back.memory).max()>.249,'discrete vs continuous')
    results['zero_elapsed_32']=dict(memory_gap=diffs[0],choices=list(diffs[1:]),
        receipt_synced_by_next_nonzero=True,theta_gap_after_one=float(abs(st.memory-back.memory).max()),
        hia_calls=n.calls-calls)
    return results

def flip(m,other,n):
    # Search only for a near tie on a synthetic line. No weights selected from this search.
    r=np.random.default_rng(343186)
    direct=clone(m,backend='numpy')
    before=n.calls
    for trial in range(10):
        x0,x1=r.uniform(-1,1,(2,32));x0[0]=x1[0]=0
        def x(t):return x0*(1-t)+x1*t
        for k in [0,2,3,4,6]:
            sl=slice(4*k,4*k+4)
            def arg(t):return int(direct.step(x(t))[0][sl].argmax())
            a,b=0.,1.
            if arg(a)==arg(b):continue
            for i in range(42):
                mid=(a+b)/2
                if arg(mid)==arg(a):a=mid
                else:b=mid
            for t in [a,b]:
                u=m.step(x(t),native=n)[0][sl]
                v=other.step(x(t),native=n)[0][sl]
                if u.argmax()!=v.argmax():
                    return dict(trial=trial,family=k,mix_hex=t.hex(),old=u.tolist(),new=v.tolist(),
                        top_gap=float(np.diff(np.sort(u)[-2:])[0]),seed=343186,
                        old_choice=int(u.argmax()),new_choice=int(v.argmax()),hia_calls=n.calls-before)
    raise AssertionError('no switch')
