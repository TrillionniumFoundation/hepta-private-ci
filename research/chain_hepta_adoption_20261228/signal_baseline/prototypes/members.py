"""Fit the pinned compact classifier, then score from portable array members."""
from pathlib import Path
import sys,hashlib,json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import compact as signal

def digest(x):return hashlib.sha256(x).hexdigest()

def build(windows,output,folds):
    folder=Path(output)
    with np.load(windows,allow_pickle=False)as f:
        x,y,g=[f[n]for n in ('x','y','g')]
    c={4:19,5:12}[folds]
    frames=[]
    with (folder/'model.bin').open('xb')as file:
        for i in range(folds):
            train=((g-1)//2!=i)&((g-1)//2!=((i+1)%folds))
            a=x[train].astype(np.float64)
            u=a.mean((0,1));s=a.std((0,1))
            t=(np.clip((a-u)/s,-5,5)/5).astype('<f4')
            model=signal.features_fit(signal.descriptors(t),y[train],g[train],c)
            chunks=[v.astype('<f8').tobytes()for v in (u,s,*model)]
            b=b''.join(chunks)
            frames.append(dict(fold=i,offset=file.tell(),length=len(b),sha=digest(b),
                               prototypes=len(model[2]),classes=c))
            file.write(b)
    m=dict(frames=frames,data=digest((folder/'model.bin').read_bytes()),
        format='fixed-signal-f64-le-v1',source=digest(Path(signal.__file__).read_bytes()))
    with (folder/'manifest.json').open('x')as out:json.dump(m,out,sort_keys=True,indent=1)

def load(path,pin):
    folder=Path(path)
    raw=(folder/'manifest.json').read_bytes()
    if digest(raw)!=pin:raise ValueError('manifest')
    m=json.loads(raw)
    if m['format']!='fixed-signal-f64-le-v1' or digest(Path(signal.__file__).read_bytes())!=m['source']:
        raise ValueError('classifier')
    b=(folder/'model.bin').read_bytes()
    if digest(b)!=m['data']:raise ValueError('package')
    models=[];offset=0
    for i,v in enumerate(m['frames']):
        c,k=v['classes'],v['prototypes']
        if i!=v['fold'] or v['offset']!=offset:raise ValueError('layout')
        n=[9,9,234,234,k*234,k*c,c]
        end=offset+8*sum(n)
        block=memoryview(b)[offset:end]
        if len(block)!=v['length'] or digest(block)!=v['sha']:raise ValueError('member')
        a=np.frombuffer(block,'<f8')
        u,s,m0,m1,p,w,r=np.split(a,np.cumsum(n)[:-1])
        models.append((u,s,(m0,m1,p.reshape(k,234),w.reshape(k,c),r)))
        offset=end
    if len(b)!=offset:raise ValueError('length')
    return models

if __name__=='__main__':build(sys.argv[1],sys.argv[2],int(sys.argv[3]))
