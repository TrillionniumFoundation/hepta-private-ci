"""Supervised trajectory centers, parallelizable renewal scans, direct output update."""
import os,sys,time,hashlib,subprocess,tempfile,ctypes as ct,json
from pathlib import Path
import numpy as np
from scipy.special import expit,logsumexp
from scipy.linalg import solve
from scipy.spatial.distance import cdist
from threadpoolctl import threadpool_limits
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from label_audit.audit import raw_data
from hx_sequence import network as hx
arms=['Flow','NoWait','NoValue','LastHX','LastSigmoid','RBF','Gate','Constant']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def clock():return time.perf_counter_ns()
def save(p,d):
    with p.open('x') as f:json.dump(d,f,indent=2,allow_nan=False)
def centers(X,y,seed):
    rng=np.random.default_rng(seed)
    result=[]
    for i in range(10):
        A=X[y==i]
        mu=A[rng.choice(len(A),14,replace=False)].copy()
        for _ in range(8):
            group=cdist(A,mu,'sqeuclidean').argmin(1)
            for j in range(14):
                block=A[group==j]
                if len(block):mu[j]=block.mean(0)
        result.extend(mu)
    return np.ascontiguousarray(result)
def setup():
    global lib
    with tempfile.TemporaryDirectory() as w:
        so=Path(w)/'prefix.so'
        subprocess.run(['gcc','-std=c11','-O3','-ffp-contract=off','-fno-fast-math','-fPIC','-shared',str(HERE/'prefix.c'),'-o',str(so),'-lm'],check=True)
        lib=ct.CDLL(str(so))
    ar=np.ctypeslib.ndpointer(dtype='float64',flags='C_CONTIGUOUS')
    lib.prefix.argtypes=[ar,ar,ar,ct.c_int,ct.c_int,ct.c_int,ar]
    lib.prefix.restype=None
def design(X,proto,tab,arm):
    ret=np.empty((len(X),len(proto)))
    lib.prefix(np.ascontiguousarray(X),proto,tab,len(X),len(proto),arms.index(arm),ret)
    return ret
def lookup():
    a=2.-6.*np.linspace(0.,4.,16385)
    g=np.full(2*hx.width,.25)
    pad=np.pad(a,(0,(-len(a))%hx.width)).reshape(-1,hx.width)
    proj=np.column_stack([pad,-pad])
    vals=hx.step(proj,g,0).reshape(-1,10)[:len(a)]
    sig=expit(a)
    return np.ascontiguousarray(np.column_stack([vals[:,0],vals[:,1],2*sig-1,sig]))
def regress(H,Y):
    m=H.mean(0)
    sd=H.std(0)
    Z=(H-m)/sd
    target=Y.mean(0)
    slope=solve(Z.T@Z+len(Z)*.001*np.eye(Z.shape[1]),Z.T@(Y-target),assume_a='pos')/sd[:,None]
    return slope,target-m@slope
def metrics(A,Y):
    pred=A.argmax(1)
    cm=np.bincount(10*Y+pred,minlength=100).reshape(10,10)
    return dict(n=len(Y),correct=int((pred==Y).sum()),macro_f1=float(np.mean(2*cm.diagonal()/(cm.sum(1)+cm.sum(0)))))
def train(X,y,seed,arm,tab):
    t=clock()
    proto=centers(X,y,seed)
    tc=clock()
    H=design(X,proto,tab,arm)
    td=clock()
    W,b=regress(H,2.*np.eye(10)[y]-1.)
    tm=clock()
    return proto,W,b,[tc-t,td-tc,tm-td,tm-t]
def run(data,out):
    out.mkdir(exist_ok=False)
    pins=json.loads((HERE/'SOURCE_MANIFEST.json').read_text())
    for n,h in pins.items(): assert sha(HERE/n)==h
    x,y,s=raw_data(data)
    X=x/50.-1.
    fit=s==0
    xf,yf=X[fit],y[fit]
    start=clock()
    hx.setup()
    setup()
    fixed=clock()-start
    start=clock()
    tab=lookup()
    table_ns=clock()-start
    save(out/'setup.json',dict(compile_and_equity_grid_ns=fixed,table_ns=table_ns))
    log={}
    arrays=dict(table=tab)
    for a in arms:train(xf,yf,1764,a,tab)
    for index,seed in enumerate([123,456,789]):
        for arm in arms[index:]+arms[:index]:
            proto,W,b,times=train(xf,yf,seed,arm,tab)
            key=arm+'_'+str(seed)
            features=design(X,proto,tab,arm)
            A=features@W+b
            arrays[str(seed)+'_proto']=proto
            arrays[key+'_W']=W
            arrays[key+'_b']=b
            arrays[key+'_score']=A
            r=dict(seed=seed,arm=arm,train_ns=times)
            for j,n in enumerate(['fit','validation','public']):r[n]=metrics(A[s==j],y[s==j])
            log[key]=r
            print(key,r['validation']['correct'],r['public']['correct'],round(times[-1]/1e6,3),flush=True)
    np.savez_compressed(out/'bank.npz',**arrays)
    save(out/'RESULT.json',dict(models=log,weights_sha=sha(out/'bank.npz')))
if __name__=='__main__':
    os.sched_setaffinity(0,{4})
    with threadpool_limits(1):run(Path(sys.argv[1]),Path(sys.argv[2]))
