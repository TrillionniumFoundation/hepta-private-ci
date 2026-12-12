"""Verify a fixed binary64 implementation for the four-bin lower-exit column."""
from pathlib import Path
import ctypes as ct
import time,subprocess,tempfile,sys,os
from enclose import *
import numpy as np
def matrices():
    # 4 equal cells of width 0.5, upwind advection and absorbing boundary drift.
    bank=[]
    for drift in np.linspace(-.95,.65,257):
        for dt in [.005,.01,.025,.05,.1]:
            diffusion=.35**2/.5
            l=diffusion+max(0,-drift)*2
            r=diffusion+max(0,drift)*2
            A=np.zeros((6,6))
            for i in range(4):
                a=l+diffusion*(i==0);b=r+diffusion*(i==3)
                A[i,i]=-(a+b);A[i,i-1 if i>0 else 4]=a;A[i,i+1 if i<3 else 5]=b
            bank.append(A*dt)
    return np.stack(bank)
def bits(z):return struct.pack('>d',z).hex()
def run(directory,file=None):
    lib=Path(directory)/'libcolumn.so'
    argv=['gcc','-shared','-std=c11','-fPIC','-O3','-fno-fast-math','-ffp-contract=off','-fexcess-precision=standard','-Wall','-Werror']
    subprocess.run(argv+[str(D/'column.c'),'-lm','-o',str(lib)],check=True)
    f=ct.CDLL(str(lib)).hepta_shape
    f.restype=ct.c_int;f.argtypes=[ct.c_size_t,ct.c_void_p,ct.c_void_p,ct.c_int,ct.c_int]
    def calc(A,m=1,n=18):
        assert A.shape==(len(A),6,6)and A.flags.c_contiguous and A.dtype==np.float64 and m in (1,6)
        y=np.empty((len(A),4,m))
        if f(len(A),A.ctypes.data,y.ctypes.data,n,m):raise ValueError('domain')
        return y[:,:,0]if m==1 else y[:,:,4]
    Z=matrices();n0=len(Z)
    results={}
    if file:
        g=json.loads(file.read_bytes())
        obs=[r for s in ('single','pair','reverse')for r in g['retained'][s].values()]
        A=np.array([[float(x(z)) for z in r['A']]for r in obs]).reshape(-1,6,6)
        series=np.array([[float(x(z))for z in r['series']] for r in obs])
        results.update(remote_count=len(A),torch_series_same_bits=int((calc(A).view('uint64')==series.view('uint64')).sum()),
                remote_sha=hashlib.sha256(file.read_bytes()).hexdigest())
        Z=np.vstack([Z,A])
    y=calc(Z)
    assert np.array_equal(y.view('uint64'),calc(Z,6).view('uint64'))
    for i in [1,2,3,5,7,23,64,128,256]:
        q=np.vstack([calc(Z[j:j+i])for j in range(0,len(Z),i)])
        assert np.array_equal(y.view('uint64'),q.view('uint64'))
    order=np.random.default_rng(4379).permutation(len(Z))
    assert np.array_equal(y[order].view('uint64'),calc(Z[order]).view('uint64'))
    worst=Q(0);tails=Q(0);imax=None
    for k,A in enumerate(Z):
        t,res=e36([bits(z)for z in A.flat])
        upper=max(abs(Q(float(yy))-zz)+res for yy,zz in zip(y[k],t))
        if upper>worst:worst=upper;imax=k
        tails=max(tails,res)
    assert worst<Q(1,10**15)
    rejected=0
    for i,j,z in [(1,4,.2),(4,4,.01),(0,0,10),(1,2,np.nan),(2,1,np.inf)]:
        tmp=Z[:1].copy();tmp[0,i,j]=z
        try:calc(tmp)
        except ValueError:rejected+=1
    assert rejected==5
    # Compare two kernels from this same C file. Timings exclude generating input and retrieving data.
    reps=37;times=[];rng=np.random.default_rng(706)
    for i in range(reps):
        row={}
        for col in rng.permutation([1,6]):
            start=time.perf_counter_ns()
            for _ in range(8):out=calc(Z[:n0],int(col))
            row[str(col)]=time.perf_counter_ns()-start
        times.append(row)
    ratio=[s['6']/s['1']for s in times]
    results.update(inputs=n0,controls=rejected,max_error_up=math.nextafter(float(worst),math.inf),
          max_tail_up=math.nextafter(float(tails),math.inf),peak_row=imax,
          synthetic_min=float(y[:n0].min()),synthetic_max=float(y[:n0].max()),
          repetitions=8,version=subprocess.check_output(['gcc','-dumpfullversion'],text=True).strip(),flags=argv,
          ns=times,median_ns_per_row={q:np.median([s[q]for s in times])/(8*n0)for q in ['6','1']},
          median_ratio=np.median(ratio),wins=sum(x>1 for x in ratio),order_consistent=True,
          source=hashlib.sha256((D/'column.c').read_bytes()).hexdigest())
    (D/('kernel_observed.json' if file else 'kernel_synthetic.json')).write_text(json.dumps(results,indent=1,sort_keys=True)+'\n')
    del results['ns'];print(results)
if __name__=='__main__':
    with tempfile.TemporaryDirectory()as tmp:run(tmp,Path(sys.argv[1])if len(sys.argv)>1 else None)
