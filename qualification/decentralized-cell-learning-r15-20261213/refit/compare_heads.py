"""Same-shape direct hidden-weight edits and full backpropagation."""
import ctypes as ct
import csv
import hashlib
import json
import os
from pathlib import Path
import random
import statistics
import subprocess
import sys
import tempfile
import time

for name in ('BLIS_NUM_THREADS','OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[name]='1'
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]/'decentralized-cell-learning-r13-20261212'/'wsp'
sys.path.insert(0,str(BASE))
import dynamic as d
from dynamic import np, X, Y, y
from scipy.linalg import cho_factor, cho_solve

WIDTH=48
L=16.
KINDS=['linear','random','marginal','greedy','bp1','bp4','bp8','bp32','ce8','refit8']

def library(tmp):
    path=Path(tmp)/'lib.so'
    subprocess.run(['g++','-std=c++17','-O3','-shared','-fPIC','-I',str(BASE),
                    str(HERE/'moments.cpp'),'-o',str(path)],check=True)
    h=ct.CDLL(str(path))
    assert h.width()==d.T
    p=ct.c_void_p
    h.apply.argtypes=[p,p,p,ct.c_int,ct.c_int]
    h.apply.restype=None
    h.rectangle.argtypes=[p,ct.c_int,p]
    h.rectangle.restype=None
    return h

def solve(A,B):
    return cho_solve(cho_factor(A,check_finite=False),B,check_finite=False)

def propose(tr,h,sequential):
    parts=np.zeros((2,d.T),dtype='i4')
    x,t=X[tr],y[tr]
    h.apply(parts.ctypes.data,x.ctypes.data,t.ctypes.data,len(tr),1)
    moments=parts.sum(0,dtype='i4')
    rhs=moments[d.S:].reshape(d.P,27).astype(float)
    G=np.empty((62+WIDTH,d.P))
    for j in range(62):
        h.rectangle(moments.ctypes.data,j,G[j].ctypes.data)
    fixed=G[:62,:62]+L*np.eye(62)
    cross=G[:62,62:]
    t=solve(fixed,cross)
    r=rhs[62:]-t.T@rhs[:62]
    diag=rhs[62:].sum(1)+L-(cross*t).sum(0)
    score=(r*r).sum(1)/diag
    picks=[]
    path=[]
    if not sequential:
        picks=list(np.argsort(-score,kind='stable')[:WIDTH])
        for j,k in enumerate(picks):
            h.rectangle(moments.ctypes.data,int(k+62),G[62+j].ctypes.data)
    else:
        # Schur complement of the dictionary residualized against selected units.
        prior=np.empty((WIDTH,d.P-62))
        for j in range(WIDTH):
            score=(r*r).sum(1)/diag
            score[picks]=-1
            k=int(score.argmax())
            assert diag[k]>=L-1e-7
            path.append(float(score[k]))
            picks.append(k)
            h.rectangle(moments.ctypes.data,k+62,G[62+j].ctypes.data)
            w=G[62+j,62:]-G[62+j,:62]@t-prior[:j,k]@prior[:j]
            pivot=diag[k]
            assert abs(pivot-w[k]-L)<1e-6
            w[k]=pivot
            r-=np.outer(w/pivot,r[k])
            prior[j]=w/np.sqrt(pivot)
            diag-=prior[j]**2
            diag[picks]=1.
    ids=np.r_[np.arange(62),np.array(picks)+62]
    a=np.zeros((62,WIDTH))
    a[61]=-1
    a[d.A[picks],np.arange(WIDTH)]=1.
    a[d.B[picks],np.arange(WIDTH)]=1.
    b=solve(G[:,ids]+L*np.eye(62+WIDTH),rhs[ids])
    return a,b,path

def design(x,a):
    return np.column_stack((x,np.maximum(0.,x@a)))

def refit(x,a,t):
    z=design(x,a)
    return solve(z.T@z+L*np.eye(z.shape[1]),z.T@t)

def train(method,tr,h,seed):
    if method in ('greedy','marginal'):
        return propose(tr,h,method=='greedy')
    x=np.column_stack((X[tr],np.ones(len(tr))))
    target=Y[tr]
    rng=np.random.default_rng(seed)
    A=rng.normal(size=(62,WIDTH))*np.sqrt(2/62)
    if method=='linear':
        A.fill(0)
    if method in ('linear','random'):
        return A,refit(x,A,target),[]
    epochs=int(''.join(v for v in method if v.isdigit()))
    B=rng.normal(size=(62+WIDTH,27))/np.sqrt(62+WIDTH)
    weights=[A,B]
    m=[np.zeros_like(a) for a in weights]
    v=[np.zeros_like(a) for a in weights]
    step=0
    for ep in range(epochs):
        ids=rng.permutation(len(tr))
        for start in range(0,len(tr),512):
            idx=ids[start:start+512]
            u=x[idx]
            z=design(u,A)
            logits=z@B
            if method=='ce8':
                probs=np.exp(logits-logits.max(1,keepdims=True))
                error=probs/probs.sum(1,keepdims=True)-target[idx]
            else:
                error=logits-target[idx]
            error/=len(idx)
            grads=[u.T@((error@B[62:].T)*(z[:,62:]>0)),z.T@error+L*B/len(tr)]
            step+=1
            lr=.01*(1-.85*ep/max(1,epochs-1))*np.sqrt(1-.999**step)/(1-.9**step)
            for j,g in enumerate(grads):
                m[j]*=.9
                m[j]+=.1*g
                v[j]*=.999
                v[j]+=.001*g*g
                weights[j]-=lr*m[j]/(np.sqrt(v[j])+1e-8)
    if method=='refit8':
        B=refit(x,A,target)
    return A,B,[]

def run(out):
    out.mkdir(exist_ok=True,parents=True)
    folds=list(d.splits(True))
    assert sorted(np.concatenate([s[2] for s in folds]))==list(range(len(y)))
    predictions={}
    rows=[]
    with tempfile.TemporaryDirectory() as temp:
        h=library(temp)
        for seed in (13,17,23):
            rng=random.Random(seed)
            for f,parts,te in folds:
                tr=np.concatenate(parts)
                methods=KINDS.copy()
                rng.shuffle(methods)
                base=None
                for name in methods:
                    clock=time.perf_counter_ns()
                    cpu=time.process_time_ns()
                    a,b,gain=train(name,tr,h,seed)
                    elapsed=time.perf_counter_ns()-clock
                    cputime=time.process_time_ns()-cpu
                    before=time.perf_counter_ns()
                    packet=a.astype('<f8').tobytes()+b.astype('<f8').tobytes()
                    z=np.frombuffer(packet,dtype='<f8')
                    loaded=z[:62*WIDTH].reshape(62,WIDTH)
                    readout=z[62*WIDTH:].reshape(62+WIDTH,27)
                    score=design(np.column_stack((X[te],np.ones(len(te)))),loaded)@readout
                    pred=score.argmax(1)
                    readtime=time.perf_counter_ns()-before
                    x=np.column_stack((X[tr],np.ones(len(tr))))
                    H=design(x,a)
                    objective=((H@b-Y[tr])**2).sum()+L*(b*b).sum()
                    if name in ['greedy','marginal','refit8','linear','random']:
                        assert np.max(abs(refit(x,a,Y[tr])-b))<1e-8
                    if gain:
                        zero=solve(x.T@x+L*np.eye(62),x.T@Y[tr])
                        baseline=((x@zero-Y[tr])**2).sum()+L*(zero*zero).sum()
                        assert abs(baseline-objective-sum(gain))<1e-6
                    arr=predictions.setdefault((seed,name),np.zeros(len(y),'u1'))
                    arr[te]=pred
                    rows.append([seed,f,name,len(tr),len(te),int((pred==y[te]).sum()),
                                 float(objective)/len(tr),elapsed,cputime,readtime,len(packet),
                                 hashlib.sha256(packet).hexdigest()])
                print('done',seed,f,flush=True)
    with (out/'timing.csv').open('w') as fd:
        w=csv.writer(fd,lineterminator='\n')
        w.writerow('seed,fold,model,train,test,correct,objective,fit_ns,cpu_ns,reload_predict_ns,bytes,digest'.split(','))
        w.writerows(rows)
    import base64,zlib
    data=b''.join(v.tobytes() for k,v in sorted(predictions.items()))
    (out/'actions.z.b64').write_text(base64.b64encode(zlib.compress(data,9)).decode()+'\n')
    summarize(out)

def summarize(out):
    import base64,zlib
    raw=zlib.decompress(base64.b64decode((out/'actions.z.b64').read_bytes()))
    pred=np.frombuffer(raw,dtype='u1').reshape(3,len(KINDS),len(y))
    rows=list(csv.DictReader((out/'timing.csv').open()))
    assert len(rows)==600
    report={}
    for k,name in enumerate(sorted(KINDS)):
        times=[];objectives=[];hits=[]
        for j,seed in enumerate([13,17,23]):
            r=[x for x in rows if int(x['seed'])==seed and x['model']==name]
            assert len(r)==20 and all(int(x['bytes'])==47568 for x in r)
            times.append([sum(int(x[field]) for x in r)/1e6 for field in ['fit_ns','cpu_ns','reload_predict_ns']])
            objectives.append(statistics.mean(float(x['objective']) for x in r))
            p=pred[j,k]
            ok=(p==y)
            assert ok.sum()==sum(int(x['correct']) for x in r)
            hits.append([int(ok.sum()),int((ok&(y!=0)).sum()),int(((p!=0)&(y==0)).sum())])
        report[name]=dict(hits=hits,objective=objectives,median_ms=np.median(times,axis=0).tolist())
        print(name,np.mean(hits,axis=0).round(1),np.median(times,axis=0).round(2))
    u,idx=np.unique(d.owner,return_inverse=True)
    boot=np.random.default_rng(1515).integers(0,len(u),(10000,len(u)))
    denom=np.bincount(idx)[boot].sum(1)
    direct=pred[:,sorted(KINDS).index('greedy')]==y
    for k,name in enumerate(sorted(KINDS)):
        diff=(direct.mean(0)-(pred[:,k]==y).mean(0))
        per=np.bincount(idx,weights=diff)
        report[name]['greedy_minus']=np.r_[diff.mean(),np.quantile(per[boot].sum(1)/denom,[.025,.975])].tolist()
    return json.dumps(report,indent=2,sort_keys=True)+'\n'

if __name__=='__main__':
    assert __debug__
    if '--verify' in sys.argv:
        assert summarize(HERE)==(HERE/'results.json').read_text()
    else:
        out=Path(sys.argv[1]) if len(sys.argv)>1 else HERE
        run(out)
        (out/'results.json').write_text(summarize(out))
