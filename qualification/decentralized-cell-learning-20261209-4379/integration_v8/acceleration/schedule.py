"""Switch representations at completed updates. Keep the observation order fixed."""
from compare import *
def parts():
    rng=np.random.default_rng(4379)
    for key in ['1','8','32','burst','sections','irregular']:
        t=0;v=[]
        while t<300:
            if key.isdigit():d=int(key)
            elif key=='burst':d=[1,1,1,32][len(v)%4]
            elif key=='sections':d=1 if t<90 or t>=250 else 32
            else:d=int(rng.choice([1,2,8,16,24,32]))
            v.append(min(d,300-t));t+=v[-1]
        assert sum(v)==300
        yield key,v
def matrices(d,sizes):
    rows,X,J,W,acts,E,f,Y,width,lengths=d
    A=X[E];n=t=0
    for sz in sizes:
        a=sum(lengths[t:t+sz]);t+=sz
        yield A[n:n+a],Y[n:n+a,:width[t]],f[n:n+a]
        n+=a
def inverse(A):
    # Both forms are positive definite in exact arithmetic.
    return la.solve(A,np.eye(len(A)),assume_a='pos',check_finite=False)
def apply(d,arr,method,ref=None):
    start=perf_counter_ns()
    rows,X,J,W,acts,*_=d
    W=W.copy()
    use=method in ('wood','sliced') or (method in ('switch','initial')and len(arr[0][1])<520)
    L=np.eye(W.shape[0])*(1/30 if use else 30)
    H=None if use else W*30
    cost=[(perf_counter_ns()-start)/1.e9]
    blocks=[];n=0;maxerr=0.;checkpoint=[];switch=[];maxshift=0.
    for i,(A,Y,w)in enumerate(arr):
        t=perf_counter_ns()
        if method=='switch':
            has=(len(Y)>=520 if use else len(Y)<=300)
            n=n+1 if has else 0
            if n>=2:
                L=inverse(L);use=not use
                H=None if use else L@W
                n=0;switch.append(i)
        k=Y.shape[1]
        if not use:
            F,Q=mass(A,Y,w);L+=F;H=pad(H,k)+Q
            W=la.solve(L,H,assume_a='pos',check_finite=False)
        else:
            W=pad(W,k)
            chunk=192 if method=='sliced'else len(Y)
            for a in range(0,len(Y),chunk):
                sl=slice(a,a+chunk)
                B=A[sl] if chunk<len(Y)else A
                U=B@L;R=B@U.T;R.flat[::len(R)+1]+=1/w[sl]
                D=la.cholesky(R,lower=True,check_finite=False)
                Z=la.solve_triangular(D,U,lower=True,check_finite=False)
                W+=Z.T@la.solve_triangular(D,Y[sl]-B@W,lower=True,check_finite=False)
                L-=Z.T@Z
        cost.append((perf_counter_ns()-t)/1.e9);blocks.append(use)
        if ref is None:checkpoint.append(W.copy())
        else:maxerr=max(maxerr,float(np.max(abs(W-ref[i]))))
    mismatch=0 if ref is None else int(np.count_nonzero((X[J]@W).argmax(1)!=(X[J]@ref[-1]).argmax(1)))
    assert mismatch==0 and maxerr<1.e-8,(method,mismatch,maxerr)
    return checkpoint,dict(total=sum(cost),p50=median(cost[1:]),p95=np.quantile(cost[1:],.95),switch=switch,
        inverse_blocks=sum(blocks),decisions=len(J),different=mismatch,max_abs=maxerr)
def run():
    d=run_data()
    d[3].setflags(write=False)
    methods=['cold','wood','sliced','initial','switch'];out={}
    for key,v in parts():
        arr=list(matrices(d,v));gold,_=apply(d,arr,'cold')
        for k in methods:apply(d,arr[:1],k,gold[:1])
        z=out[key]=dict(sizes=v,rows=[len(a[1])for a in arr],methods={m:[]for m in methods})
        for r in range(3):
            for k in methods[2*r:]+methods[:2*r]:
                _,a=apply(d,arr,k,gold);z['methods'][k].append(a)
        del gold
        print(key,[(k,round(median(x['total']for x in z['methods'][k]),4))for k in methods],flush=True)
        save('schedule',dict(plan=sha((ROOT/'timing_plan.json').read_bytes()),cases=out))
if __name__=='__main__':run()
