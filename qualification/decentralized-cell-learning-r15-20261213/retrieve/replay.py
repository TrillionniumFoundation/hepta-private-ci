"""Exact, memory-accounted retrieval and dense networks under a shared native ABI."""
import base64
import csv
import ctypes as ct
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time
import zlib

if not __debug__:
    raise RuntimeError('assertions required')
HERE = Path(__file__).resolve().parent
R15 = Path(os.environ.get('R15',HERE.parent)).resolve()
sys.path.insert(0,str(R15/'transfer'))
import transfer
import gray
from hybrid import np,d,X,Y,y,design,tune,gates,library

def sha(buf):
    return hashlib.sha256(buf).hexdigest()

assert sha((HERE/'design.md').read_bytes())=='074a72af3f1f6ce643f9ba86a0b0eb302593ec1d901e6c7eee252e3ca4f6a278'
SEEDS = (13,17,23)
KNN = ('one','five','inv5','shell5')
MODES = {'gray':KNN+('pair','cold64','cold128'),'tau':KNN+('gate','gate4','cold16')}
FIELDS = 'task,fold,seed,method,n_train,n_test,bytes,fit_ns,single_ns,batch64_ns,digest'.split(',')
clock = time.process_time_ns


def panels(task):
    if task=='gray':
        features = np.rint(16*transfer.GRAY).astype('u1',order='C')
        assert np.array_equal(features/16.,transfer.GRAY)
        pieces = list((f,tr,te) for f,tr,te,_ in transfer.folds())
        groups = np.empty(len(features),int)
        for f,tr,te in pieces:
            groups[te]=f
        return features,transfer.y,groups,10,pieces
    assert task=='tau'
    pieces = [(f,np.concatenate(blocks),te) for f,blocks,te in d.splits(True)]
    return X,y,np.unique(d.owner,return_inverse=True)[1].ravel(),27,pieces


def compile_kernel(tmp):
    path = Path(tmp)/'exact.so'
    subprocess.run(['g++','-std=c++17','-O3','-march=native','-ffp-contract=off',
                    '-Wall','-Wextra','-Werror','-fPIC','-shared',str(HERE/'exact.cpp'),
                    '-o',str(path)],check=True)
    lib = ct.CDLL(str(path))
    p,i = ct.c_void_p,ct.c_int
    lib.build.argtypes=[p,p,i]
    lib.infer.argtypes=[i,i,i,p,p,p,p,i]
    lib.build.restype=lib.infer.restype=None
    return lib


def fit(mode,c,tr,x,t,seed,lib,engine):
    if mode in KNN:
        ids = np.random.default_rng(seed).permutation(tr)
        features = x[ids]
        labels = t[ids]
        if c==27:
            bits = np.empty(len(tr),np.uint64)
            lib.build(features.ctypes.data,bits.ctypes.data,len(tr))
            return bits,labels
        return features,labels
    if c==10:
        a,b,_=gray.fit(mode,transfer.GRAY[tr],t[tr],seed)
    elif mode in ('gate','gate4'):
        a,b,_=gates.fit(tr,27,engine,2)
    else:
        rng=np.random.default_rng(seed)
        a=rng.normal(size=(62,48))*np.sqrt(2/62)
        b=rng.normal(size=(110,27))/np.sqrt(110)/4
    if c==27 and mode!='gate':
        a,b=tune(np.column_stack((x[tr],np.ones(len(tr)))),Y[tr],a,b,int(mode[4:]),True,seed)
    return np.ascontiguousarray(a),np.ascontiguousarray(b)


def query(lib,mode,c,n,model,u,chunk):
    a,b=model
    kind=1+KNN.index(mode) if mode in KNN else 0
    result=np.empty(len(u),dtype='u1')
    k=lib.infer
    p,q,source,dest=(z.ctypes.data for z in (a,b,u,result))
    for j in range(0,len(u),chunk):
        k(kind,c,n,p,q,source+61*j,dest+j,min(len(u)-j,chunk))
    return result


def reference(x,t,tr,u,seed):
    # Independent full distance by dot products. Integer-valued in binary64.
    ids=np.random.default_rng(seed).permutation(tr)
    z=x[ids].astype(float)
    v=t[ids]
    norm=(z*z).sum(1)
    got=[]
    for start in range(0,len(u),64):
        q=u[start:start+64].astype(float)
        distance=(q*q).sum(1)[:,None]+norm-2*(q@z.T)
        assert distance.min()>0
        key=distance*len(z)+np.arange(len(z))
        near=np.argpartition(key,5,axis=1)[:,:6]
        ii=np.arange(len(q))[:,None]
        near=near[ii,np.argsort(key[ii,near],axis=1)]
        for s,h in zip(distance,near):
            labels=v[h[:5]]
            prefix=s[h]
            cnt=np.bincount(labels,minlength=27)
            inv=np.bincount(labels,weights=1./np.sqrt(prefix[:5]),minlength=27)
            limit=prefix[4]
            earlier=h[prefix<limit]
            same=v[s==limit]
            shell=np.bincount(v[earlier],weights=1./np.sqrt(s[earlier]),minlength=27).astype(float)
            shell+=np.bincount(same,minlength=27)*((5-len(earlier))/(len(same)*np.sqrt(limit)))
            got.append([labels[0],cnt.argmax(),inv.argmax(),shell.argmax(),
                        int(prefix[0]==prefix[1]),int(prefix[4]==prefix[5])])
    return np.array(got,'u1').T


def archived():
    with (R15/'transfer/gray.csv').open() as fd:
        g={(int(r['seed']),int(r['fold']),r['mode']):r['digest'] for r in csv.DictReader(fd)}
    with (R15/'refit/gates.csv').open() as fd:
        weights={int(r['fold']):r['digest'] for r in csv.DictReader(fd)
                 if r['rank']=='27' and r['scale']=='2'}
    src=(R15/'refit/matched.z.b64').read_bytes()
    tau=np.frombuffer(zlib.decompress(base64.b64decode(src)),dtype='u1').reshape(3,5,len(y))
    return g,weights,tau


def trial(out):
    out.mkdir(exist_ok=True,parents=True)
    rng=random.Random(150217)
    g,weights,tau=archived()
    all_pred=bytearray()
    with tempfile.TemporaryDirectory() as tmp,(out/'runs.csv').open('w') as fd:
        lib=compile_kernel(tmp)
        engine=library(tmp)
        w=csv.writer(fd,lineterminator='\n')
        w.writerow(FIELDS)
        for task,methods in MODES.items():
            x,t,group,c,folds=panels(task)
            assert np.array_equal(np.sort(np.concatenate([p[2] for p in folds])),np.arange(len(t)))
            p=np.full((len(methods),3,len(t)),255,dtype='u1')
            ties=np.zeros((2,len(t)),dtype='u1')
            for j,seed in enumerate(SEEDS):
                for f,tr,te in folds:
                    u=x[te]
                    assert u.flags.c_contiguous and u.dtype==np.uint8 and u.shape==(len(te),61)
                    order=list(enumerate(methods))
                    rng.shuffle(order)
                    for i,mode in order:
                        start=clock()
                        model=fit(mode,c,tr,x,t,seed,lib,engine)
                        elapsed=clock()-start
                        a,b=model
                        assert a.flags.c_contiguous and b.flags.c_contiguous
                        if mode not in KNN:
                            assert a.shape==(62,48) and b.shape==(110,c)
                            assert a.dtype==b.dtype==np.float64
                        runtime={}
                        for chunk in rng.sample([1,64],2):
                            start=clock()
                            pred=query(lib,mode,c,len(tr),model,u,chunk)
                            runtime[chunk]=clock()-start
                            if len(runtime)>1:
                                assert np.array_equal(pred,p[i,j,te])
                            p[i,j,te]=pred
                        assert pred.max()<c
                        digest=sha(pred.tobytes())
                        if mode not in KNN:
                            check=design(np.column_stack((u/(16 if c==10 else 1),np.ones(len(u)))),a)@b
                            assert np.array_equal(check.argmax(1),pred)
                            if task=='gray':
                                assert digest==g[seed,f,mode]
                            elif mode=='gate':
                                assert sha(a.tobytes()+b.tobytes())==weights[f]
                            else:
                                assert np.array_equal(tau[j,2 if mode=='cold16' else 3,te],pred)
                        w.writerow([task,f,seed,mode,len(tr),len(te),a.nbytes+b.nbytes,
                                    elapsed,runtime[1],runtime[64],digest])
                    check=reference(x,t,tr,u,seed)
                    assert np.array_equal(check[:4],p[:4,j][:,te])
                    if j:
                        assert np.array_equal(check[-2:],ties[:,te])
                    ties[:,te]=check[-2:]
                fd.flush()
                print(task,seed,flush=True)
            assert p.max()<c
            all_pred.extend(p.tobytes())
            all_pred.extend(ties.tobytes())
    (out/'pred.z.b64').write_bytes(base64.b64encode(zlib.compress(all_pred,9))+b'\n')
