"""Frozen 5,999-only optimization. Serialize every endpoint before any scoring pass."""
import sys,os,json,time,math,hashlib,struct
from pathlib import Path
import numpy as np
import torch
TAGS=('trained_raw','trained_anchored_folded')
P=Path('codex-rs/hepta-neuron/fixtures/hcsn_qvi')
MODEL=('143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299','0ceae27ca0dab28d059612fc88d395475e543f349c71c4122eafb3f1204e3f26')
KNOWN={'fit':('02158986a9070faad0c03ff6ccc6528bad5d745b3b0f1b7b997efa7cafef025b','1e1e8de50ad032c4dfe1e81f324b1dbdece2e6a42272b64143d9e85419f1d6d6','ccf736051221c4187ece3e3322e3db6361543c49dfe72eec72ff742574e61b6e'),
'validation':('ea7433fb6da645255eabed3b2ef3540fdb44fcc0e01ddad47335bb6cbd8430d6','6bde98c7d4fb35e205620d4a5938586c41bb8134593d76766d8f584a099710c6','b51b31c1b121645ae2befbaed6dcdb8cb73ae7dc78bb3bd7409c9c705a847ef8')}
T=time.process_time_ns
R=1.e-4
def sha(x):return hashlib.sha256(x).hexdigest()
def data(p,h):
    b=p.read_bytes()
    assert sha(b)==h,p
    return b
def dump(path,obj):
    b=(json.dumps(obj,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
    with path.open('xb') as f:f.write(b)
    return sha(b)
def parent(i):
    return data(P/(TAGS[i]+'.hcsnq'),MODEL[i])
def read(split):
    n={'fit':5999,'validation':1495}[split]
    b=data(Path('held')/(split+'_inputs.bin'),KNOWN[split][0])
    assert b[:20]==b'HCSNI01\x00'+struct.pack('>3I',n,8,10) and len(b)==20+161*n
    labels=np.frombuffer(b[-n:],np.uint8).astype(np.int64)
    assert labels.max()<10
    features=[]
    for i,name in enumerate(TAGS):
        a=data(Path('features')/(name+'_'+split+'.bin'),KNOWN[split][i+1])
        x=np.frombuffer(a,'<f8').reshape(n,28)
        assert np.isfinite(x).all() and x[:,26].max()<1.e-9 and x[:,27].min()>=0
        W=np.frombuffer(parent(i),'<f8',offset=806).reshape(9,10)
        assert abs(x[:,:8]@W[:8]+W[8]-x[:,8:18]).max()<1.e-11
        features.append(x)
    return labels,features
def norm(x):
    mu=x.mean(axis=0)
    sd=x.std(axis=0)
    assert sd.min()>0
    return np.column_stack(((x-mu)/sd,np.ones(len(x)))),mu,sd
def install(old,U,mu,sd):
    W=U[:-1]/sd[:,None]
    eff=np.vstack([W,U[-1]-mu@W])
    assert np.isfinite(eff).all() and len(old)==1526 and eff.shape==(9,10)
    return old[:806]+eff.astype('<f8').tobytes()
def variants(x,y,ce=False):
    # All quadratic losses average across examples and SUM across classes.
    n=len(x)
    if not ce:
        start=T()
        G=(x.T@x)/n+np.diag([R]*8+[0.])
        rhs=x.T@y/n
        u=np.linalg.solve(G,rhs)
        ms=(T()-start)/1.e6
        assert np.abs(G@u-rhs).max()<1.e-11
        yield 'closed',u,ms
    a=torch.from_numpy(x)
    b=torch.from_numpy(y)
    u=torch.zeros(9,10,dtype=torch.float64,requires_grad=True)
    opt=torch.optim.Adam([u],lr=.01,foreach=False)
    start=T()
    for step in range(1,4097):
        opt.zero_grad(set_to_none=True)
        h=a@u
        f=(torch.nn.functional.cross_entropy(h,b) if ce else .5*(h-b).square().sum()/n)
        f=f+.5*R*u[:-1].square().sum()
        f.backward()
        opt.step()
        if step==4096 or (step==64 and not ce):
            elapsed=T()-start
            yield 'adam'+str(step),u.detach().numpy().copy(),elapsed/1.e6
            start=T()-elapsed
def loss(z,labels):
    m=z.max(axis=1)
    return float(np.mean(np.log(np.exp(z-m[:,None]).sum(axis=1))+m-z[np.arange(len(m)),labels]))
def fit(root):
    assert __debug__ and sys.dont_write_bytecode
    root.mkdir(mode=0o700)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.manual_seed(42731)
    y,F=read('fit')
    rep=dict(n=len(y),arms={},version=[str(torch.__version__),np.__version__],
        fit=KNOWN['fit'],source=sha(Path(__file__).read_bytes()),protocol=sha(Path('PROTOCOL.zh.md').read_bytes()),
        seed=42731,active=False)
    for i,feat in enumerate(F):
        old=parent(i)
        x,mu,sd=norm(feat[:,:8])
        for tag,label in [('match',F[1-i][:,8:18].copy()),('onehot',np.eye(10)[y]),('ce',y)]:
            for alg,U,ms in variants(x,label,tag=='ce'):
                key=f'{i}_{tag}_{alg}'
                child=install(old,U,mu,sd)
                w=np.frombuffer(child,dtype='<f8',offset=806).reshape(9,10)
                diff=w-np.frombuffer(old,dtype='<f8',offset=806).reshape(9,10)
                z=feat[:,:8]@w[:-1]+w[8]
                err=float(np.abs(x@U-z).max())
                assert err<1.e-10 and child[:806]==old[:806]
                ce=loss(z,y)
                obj=ce if tag=='ce' else .5*float(((z-label)**2).sum())/len(y)
                obj+=.5*R*float((U[:-1]**2).sum())
                rec=rep['arms'][key]=dict(digest=sha(child),objective=obj,ce=ce,fold_error=err,
                  hits=int((z.argmax(1)==y).sum()),l2=float(np.linalg.norm(diff)),
                  changed=int(np.count_nonzero(diff)),cpu_ms=ms)
                with (root/(key+'.hcsnq')).open('xb') as f:f.write(child)
                assert data(root/(key+'.hcsnq'),rec['digest'])==child and parent(i)==old
                print(key,rec['hits'],round(ce,6),round(obj,8),round(ms,3),flush=True)
    assert len(rep['arms'])==14
    print(dump(root/'train.json',rep))
if __name__=='__main__':fit(Path(sys.argv[1]))
