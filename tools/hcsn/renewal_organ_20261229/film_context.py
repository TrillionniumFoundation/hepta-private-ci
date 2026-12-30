"""Resolve role context and entity jointly with a hard first-hop type condition."""
from pathlib import Path
import ctypes as ct
import tempfile,subprocess
import json,sys
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from film_seek import frames,check,file

def geometry(offsets,spans,stride,pad):
    # Use the same per-utterance grid as frames. Entire name interval is excluded.
    begin,end=spans
    check(begin.shape==end.shape and begin.ndim==2 and len(begin)+1==len(offsets),'batch')
    low,high=offsets[:-1,None],offsets[1:,None]
    l=low+np.maximum(0,(begin-pad)//stride)
    r=np.minimum(high,low+(end+pad+stride-1)//stride)
    return np.ascontiguousarray(np.stack(np.broadcast_arrays(low,l,r,high),axis=-1).reshape(-1,4),dtype='<i4')

class Context:
    def __init__(self,workers=6):
        self.kernel=ROOT/'film_context.c'
        check(1<=workers<=10,'workers')
        self.workers=workers
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'context.so'
            subprocess.run(['gcc','-O3','-ffp-contract=off','-fopenmp','-shared','-fPIC',
                           '-std=c11',str(self.kernel),'-o',str(path)],check=True)
            self.lib=ct.CDLL(str(path))
        self.fn=self.lib.compare
        self.fn.argtypes=[ct.c_void_p]*4+[ct.c_int]*2+[ct.c_float,ct.c_int,ct.c_void_p]
        self.fn.restype=None
    def costs(self,query,train,bounds,ref,stride=2,pad=2):
        x,u=frames(query,stride)
        y,v=frames(train,stride)
        windows=geometry(u,bounds,stride,pad)
        exemplars=geometry(v,ref,stride,pad)
        check(len(exemplars)==len(train),'training rows')
        for data,span in ((x,windows),(y,exemplars)):
            check(span.min()>=0 and span.max()<=len(data) and (np.diff(span,axis=1)>=0).all() and
                  (span[:,3]-span[:,0]).max()<=4096,'interval')
        m,n=len(windows),len(exemplars)
        check(0<m*n<=16000000,'extent')
        result=np.empty((m,n),dtype='<f4')
        self.fn(*(a.ctypes.data for a in (x,windows,y,exemplars)),m,n,.14,self.workers,result.ctypes.data)
        check(np.isfinite(result).all() and result.min()>=0,'context score')
        return result.reshape(len(query),-1,len(train))

def select(cands,context,domains,roles,penalty,coupling,loo=False,restrict=True):
    # Names are independently matched. Roles may be copied from any training example.
    scores=cands['score']+np.float32(penalty)/np.sqrt(cands['lengths'])
    n,w=scores.shape
    check(context.shape==(n,w,len(roles)),'proposals')
    compatible={p[0]:j for j,p in enumerate(sorted(set(x[0] for x in roles)))}
    codes=np.asarray([compatible[p[0]] for p in roles],dtype='i4')
    legal=np.asarray([[r in row for r in compatible] for row in domains],dtype=bool)
    valid=legal[cands['ids']][:,:,codes] if restrict else np.ones_like(context,dtype=bool)
    if loo:
        check(n==len(roles),'loo')
        valid[np.arange(n),:,np.arange(n)]=False
    allowed=np.where(valid,context,np.float32(1e4))
    closest=allowed.argmin(axis=2)
    best=allowed.min(axis=2)
    total=scores+np.float32(coupling)*best
    ranking=np.argsort(np.where(best<1e4,total,np.inf),kind='stable')
    row=ranking[:,0]
    idx=np.arange(len(row))
    check((best[idx,row]<1e4).all(),'no typed candidate')
    return np.take_along_axis(cands['ids'],ranking,axis=1),closest[idx,row]
