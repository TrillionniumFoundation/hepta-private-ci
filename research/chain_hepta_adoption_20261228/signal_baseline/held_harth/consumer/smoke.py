"""Numerical fixture for the C++ consumer. No DSADS data needed."""
import hashlib,json,subprocess,tempfile
from pathlib import Path
import numpy as np

def need(ok,what):
    if not ok:raise ValueError(what)

def reference(a,m):
    # Independently assemble the feature blocks for the synthetic test.
    z=(np.clip((a.astype(np.float64)-m[:9])/m[9:18],-5,5)/5).astype('<f4')
    x=z.astype('float64')
    u=x.mean(axis=1)
    b=x-u[:,None,:]
    cov=b.transpose(0,2,1)@b/125.
    lo,hi=np.triu_indices(9,1)
    e=abs(np.fft.rfft(b,axis=1))**2
    bands=[np.sqrt(2.*e[:,f:f*2].sum(axis=1))/125 for f in (1,2,4,8,16,32)]
    q=np.column_stack([u,x.std(axis=1),x.min(axis=1),x.max(axis=1),
                       np.sqrt((np.diff(x,axis=1)**2).mean(axis=1)),
                       (b[:,:-1]*b[:,1:]).mean(axis=1),*bands,cov[:,lo,hi]])
    return z,q@m[18:-19].reshape(144,19)+m[-19:]

def verify():
    n=133
    a=np.arange(n*1125,dtype=np.float64).reshape(n,125,9)
    x=(7*np.sin(.038*a)+np.cos(.0117*a)).astype('<f4')
    x[0]=0;x[1]=2;x[2,1:,0]=0
    x[3,1:,2]=1;x[3,::2,2]=-1
    m=np.sin(np.arange(2773)*.039).astype('<f8')*.25
    m[9:18]=np.arange(1,10)*.25
    norm,scores=reference(x,m)
    info={}
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        m.tofile(d/'model.bin');x.tofile(d/'windows.f32')
        for k in ('direct','radix'):
            p=subprocess.run([str(Path('reader').resolve()),k,'model.bin','windows.f32'],
                             cwd=d,check=True,capture_output=True)
            need(int(p.stderr)>0,'clock')
            need(p.stdout[152*n:]==norm.tobytes(),'normalized input')
            actual=np.frombuffer(p.stdout[:152*n],dtype='<f8').reshape(n,19)
            diff=float(abs(actual-scores).max())
            need(diff<=1e-10,'absolute comparison')
            need(np.array_equal(actual.argmax(1),scores.argmax(1)),'choices')
            info[k]=dict(max_abs=diff,hits=n)
    return info
if __name__=='__main__':print(json.dumps(verify(),sort_keys=True))
