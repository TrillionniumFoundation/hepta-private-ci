"""Local validation against the retained 256 old-scale rows, independent of new cloud probes."""
from pathlib import Path
import tempfile,sys,random,time,statistics,json,struct,math
from fractions import Fraction as Q
import numpy as np
from kernels import compile_c,vectorized,sha,root

def enclosure(A,X):
    # Common input denominator, exact 36-term Horner for X exp(A).
    mats=[a.as_integer_ratio() for a in A.flat]
    rows=[x.as_integer_ratio() for x in X.flat]
    d=max(q for p,q in mats+rows)
    B=np.array([p*(d//q) for p,q in mats],dtype=object).reshape(9,9)
    W=np.zeros((3,9),dtype=object)
    W[:,:7]=np.array([p*(d//q) for p,q in rows],dtype=object).reshape(3,7)
    rho=Q(max(sum(abs(t) for t in row) for row in B),d)
    sigma=Q(max(sum(abs(t) for t in row) for row in W),d)
    assert rho<=Q(21,10) and sigma<=Q(11,10)
    Z=W.copy()
    den=d
    for k in range(36,0,-1):
        den*=k*d
        Z=W*(den//d)+Z@B
    exact=[Q(x,den) for x in Z.flat]
    tail=sigma*rho**37/math.factorial(37)/(1-rho/38)
    return exact,tail
def bounds(A,X,methods):
    stats={k:[Q(0),Q(0)] for k in methods}
    worst=Q(0)
    for i,(a,x) in enumerate(zip(A,X,strict=True)):
        ref,tail=enclosure(a,x)
        worst=max(worst,tail)
        for k,m in methods.items():
            d=max(abs(Q(float(u))-v) for u,v in zip(m[i].flat,ref,strict=True))
            stats[k][0]=max(stats[k][0],d-tail)
            stats[k][1]=max(stats[k][1],d+tail)
    upper=lambda x:math.nextafter(float(x),math.inf)
    return dict(maximum_error={k:[max(0.,math.nextafter(float(lo),-math.inf)),upper(hi)] for k,(lo,hi) in stats.items()},tail=upper(worst))
def timed(fn,A,X):
    rng=random.Random(2604379)
    times=[]
    for k in range(-5,41):
        order=[0,1,2]
        rng.shuffle(order)
        sample={}
        for mode in order:
            start=time.perf_counter_ns()
            for _ in range(8):fn(A,X,mode)
            sample[str(mode)]=time.perf_counter_ns()-start
        if k>=0:times.append(sample)
    row={k:statistics.median(t[k] for t in times)/(8*len(A)) for k in ('0','1','2')}
    ratios={k:statistics.median(t[k]/t['0'] for t in times) for k in ('1','2')}
    wins={k:sum(t[k]>t['0'] for t in times) for k in ('1','2')}
    return dict(times_ns=times,median_ns_per_row=row,median_ratios=ratios,wins=wins,inner=8,iterations=41)
def load_scale():
    sys.path.insert(0,str(root.parent/'dyadic_scale'))
    import audit
    report,meta,tracks,values,raw=audit.load()
    assert report['trace_sha256']=='a266866f939e591da9e3bab95a948e3aa76544c9c3f4a81c4496ecd2df4e94e3'
    t=values['native-1-asc']
    A=t['augmented'].reshape(-1,9,9)
    X=t['written'].reshape(-1,3,7)
    original=np.concatenate((t['density'].reshape(-1,3,7),t['increments'].reshape(-1,3,2)),axis=2)
    return A,X,original
def local(timing):
    A,X,old=load_scale()
    with tempfile.TemporaryDirectory() as folder:
        C,compiler=compile_c(folder)
        results=dict(direct=C(A,X),basis=C(A,X,1),dense=C(A,X,2),numpy=vectorized(A,X),native=old)
        count=lambda x,y:int((x.view('<u8')!=y.view('<u8')).sum())
        bitdiff={k:count(results['direct'],v) for k,v in results.items()}
        assert bitdiff['dense']==bitdiff['numpy']==0
        tests=[]
        for width in [1,2,3,5,7,8,11,16,32,33,127,256]:
            order=np.random.default_rng(8686+width).permutation(len(A))
            restored=np.empty_like(old)
            for j in range(0,len(order),width):
                ids=order[j:j+width]
                restored[ids]=C(A[ids],X[ids])
            assert count(results['direct'],restored)==0
            tests.append(width)
        failed=0
        for row,col,value in [(0,2,.1),(7,1,.1),(1,0,math.nan),(2,2,3.0),(6,3,-.3)]:
            v=A[:1].copy();v[0,row,col]=value
            try:C(v,X[:1])
            except ValueError:failed+=1
        xx=X[:1].copy();xx[0,0,0]=2.0
        try:C(A[:1],xx)
        except ValueError:failed+=1
        assert failed==6
        obs=bounds(A,X,results)
        report=dict(source=sha(Path(__file__).read_bytes()),kernel=compiler['kernel_sha256'],flags=compiler['flags'],
                    rows=256,marked_values=256*27,negative_controls=failed,reordered_widths=tests,
                    changed_vs_direct=bitdiff,verified_observed=obs)
        print(report)
        if timing:
            report['compiler']=compiler['compiler']
            report['timing']=timed(C,A,X)
            print({k:v for k,v in report['timing'].items() if k!='times_ns'})
            with (root/'LOCAL.json').open('x') as f:json.dump(report,f,indent=2)
        else:
            expected=json.loads((root/'LOCAL.json').read_bytes())
            assert all(expected[k]==v for k,v in report.items())
if __name__=='__main__':local(sys.argv[1:]==['--first-run'])
