"""Recompute dual bounds in extended precision and replay fixed arithmetic independently."""
from . import alternate as alt
from .quant import encode, check, mul, fixed_cell, decode, shifted, A,C,D,DT,EPS,Q,MAX,sequences
from .route import np,HERE,csv,load,fit_dictionary,Reduced
from .study import save
from flow.paired import SEEDS
from pathlib import Path
import argparse


def dual(u,w,d,pen):
    """No Gram matrix or optimality equations. Evaluate primal and a feasible dual."""
    ar=np.longdouble
    f=u.z.astype(ar)
    y=u.y.astype(ar)
    m=d.astype(ar)
    m/=m.sum()
    assert min(m)>=0
    z=w.astype(ar)
    zblocks=z.reshape(u.m,-1)
    assert not np.any(zblocks[m==0])
    r=y-f@z
    norm2=lambda x:np.sum(x*x,axis=1)
    p=(np.sum(r*r)+pen*np.sum(norm2(zblocks)[m>0]/m[m>0]))/u.n
    correlations=f.T@r
    dval=(np.sum(r*(2*y-r))-np.max(norm2(correlations.reshape(u.m,-1)))/pen)/u.n
    return float(p),float(dval)


def certify_optimizer(root,folder,task,seed):
    x,y,who,n,t=load(root,task,seed)
    state,f=fit_dictionary(x[:n],task,'hx',seed)
    u=Reduced(f,y[:n])
    with (folder/'alternate.csv').open() as fp:
        rows=[a for a in csv.DictReader(fp) if a['task']==task and int(a['seed'])==seed]
    result=[]
    for row in rows:
        m=row['method']
        pen=float(row['pen'])
        track=[]
        if m=='slsqp':
            def trace_slsqp(d,lam):
                phi,g,w=Reduced.solution(u,d,lam)
                track.append(d@g-min(g))
                return phi,g,w
            u.solution=trace_slsqp
            calls,d,w,obj,gap=alt.comparator(u,pen)
            del u.solution
        else:
            original=alt.write
            def trace(*args):
                r=original(*args)
                track.append(r[-1])
                return r
            try:
                alt.write=trace
                calls,d,w,obj,gap=list(alt.alternate(u,pen,accel=m=='extrapolate'))[-1]
            finally:
                alt.write=original
        p,db=dual(u,w,d,pen)
        assert len(track)==calls
        assert (p-db<=alt.TOL)==(gap<=alt.TOL)
        assert abs(p-db-gap)<1.e-9
        assert abs(p-obj)<1.e-9
        assert abs(gap-float(row['gap']))<1.e-8
        first=next((i+1 for i,g in enumerate(track) if g<=alt.TOL),0)
        assert first==calls if gap<=alt.TOL else first==0
        result.append(dict(task=task,seed=seed,method=m,solves=calls,first_hit=first,
                      passed=int(p-db<=alt.TOL),upper=p,lower=db,gap=p-db,
                      residual_error=abs(p-db-gap),stored_solve_delta=calls-int(row['calls'])))
    return result


def guard_checks():
    # Values with a narrow integer dtype must widen before multiplying.
    assert mul(np.array([Q],dtype=np.int32),np.array([Q],dtype=np.int32))[0]==Q
    assert encode(np.float16(-1))==-Q
    for fn in (lambda: encode(np.array([-2**63],dtype=np.int64)),
               lambda: check(np.array([-2**63],dtype=np.int64)),
               lambda: mul(encode(8),encode(1.0000000596046448))):
        try:
            fn()
        except OverflowError:
            continue
        raise AssertionError('missing fixed-point guard')


def rnd(a,b):
    # Use nonnegative quotients and restore signs. No shared rounding function.
    x=np.multiply(a,b,dtype=np.int64)
    whole,rem=np.divmod(np.abs(x),Q)
    t=whole+((2*rem>Q)|((2*rem==Q)&(whole%2==1)))
    assert np.max(t)<=MAX
    return t*np.sign(x)


def enc(x):
    # Python round selects even integers at ties.
    x=np.asarray(x,dtype='d')
    a=np.fromiter((round(float(t)*Q) for t in x.flat),np.int64,count=x.size)
    assert np.max(abs(a))<=MAX
    return a.reshape(x.shape)


def alternative_layer(inp,L):
    # Independently lay out histories, recomputing the full function by lag.
    k,b,c,d,r,f,g=enc(shifted(L))
    a,lag,ret,dt,eps=enc([A,C,D,DT,DT*EPS])
    u=np.zeros_like(inp)
    z=np.zeros_like(inp)
    h=np.zeros_like(inp)
    for t in range(1,inp.shape[1]):
        u[:,t]=rnd(ret,u[:,t-1])+rnd(lag,inp[:,t-1])
    z[:,0]=inp[:,0]
    for t in range(1,inp.shape[1]):
        prev=z[:,t-1]
        slow=h[:,t-1]
        risk=rnd(prev,r+rnd(prev,f+rnd(prev,g)))
        damp=rnd(prev,k+rnd(prev,b+rnd(prev,c+rnd(prev,d))))
        z[:,t]=prev+inp[:,t]-rnd(inp[:,t-1],a)-rnd(u[:,t-1],dt)+rnd(slow-risk-damp,dt)
        h[:,t]=slow+rnd(eps,risk-slow)
    return z


def replay(root,folder,task):
    seed,y,ref,mean,h,ratio,sigma,v,*_=sequences(root,task,folder)
    H=enc(h)
    E=enc(ratio)
    B=enc(mean/sigma)
    V=enc(v)
    count=0
    states=0
    for power in range(13,20):
        L=1<<power
        x=alternative_layer(H,L)
        z=alternative_layer(rnd(x,E),L)
        output=B+np.sum(rnd(rnd(z[:,-1],E)[:,:,None],V[None]),axis=1)
        np.testing.assert_array_equal(x,fixed_cell(encode(h),L)[0])
        np.testing.assert_array_equal(z,fixed_cell(mul(x,encode(ratio)),L)[0])
        observed=decode(h,L,ratio,v,sigma,mean,'q24')[0]
        np.testing.assert_array_equal(observed,output/Q*sigma)
        np.testing.assert_array_equal(output.argmax(1),ref.argmax(1))
        count+=len(output)
        states+=x.size+z.size
    print('Independent integer replay',task,count,states,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root')
    p.add_argument('--out',type=Path,default=HERE)
    args=p.parse_args()
    guard_checks()
    rows=[]
    for task in alt.SETTINGS:
        for seed in SEEDS:
            rows.extend(certify_optimizer(args.root,args.out,task,seed))
        print('Cross-check',task,max(r['residual_error'] for r in rows),
              [r for r in rows if r['passed'] and r['solves']!=r['first_hit']],flush=True)
        replay(args.root,args.out,task)
    save(args.out/'reaudit.csv',rows)
