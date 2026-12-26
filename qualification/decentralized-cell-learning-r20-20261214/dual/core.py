"""Pinned GPT2, public utterances and outputs. No model/network downloads."""
import sys,os,json,tempfile,hashlib,re
from pathlib import Path
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[k]='1'
if not __debug__:raise RuntimeError('assertions required')
D=Path(__file__).resolve().parent
R=D.parent if (D.parent/'transfer').exists() else (D.parent/'r20').resolve()
sys.path.insert(0,str(R/'transfer'))
sys.path.insert(0,str(R/'intent'))
from hull import install,positive_check,distribution,Tiny,ALL,old_tests,axes,sha,np
from intent import Suite,panel,encode,predict
from collections import Counter

def read(path):return json.loads((R/path).read_bytes())

def load(tau):
    text,i,j,yy=panel(Suite(tau))
    x=np.stack([encode(s) for s in text])
    _,ids=np.unique(x,axis=0,return_inverse=True)
    train=(i<74)&~np.isin(ids,ids[i>=74])
    test=i>=74
    normal=[' '.join(re.sub('[^ -~]',' ',s).split()) for s in text]
    seq=[s[:250] for s in normal]
    assert min(map(len,seq))>0
    assert train.sum()==200 and test.sum()==640
    train=train & ~np.isin(np.array(seq),np.array(seq)[test])
    assert not set(np.array(seq)[train]).intersection(np.array(seq)[test])
    mask=np.r_[np.flatnonzero(train),np.flatnonzero(test)]
    text=np.array(seq)[mask].tolist()
    info=dict(rows=len(text),training=int(sum(train)),unique=len(set(text)),long=sum(len(normal[z])>250 for z in mask))
    return text,yy[mask],i[test]-74,info,j[train]

def hidden(model,text):
    # Repeated forward pass results are reused only within this inference job.
    cases={}
    for s in sorted(set(text)):
        tok=model.ids(s)
        assert not set(tok)&set(ALL)
        cases[s]=model.features([tok])[0]
    return np.stack([cases[s] for s in text])

def device_math(model):
    a=axes(model.encode(np.vstack([np.zeros(21,int),np.eye(21,dtype=int)])))
    q,r=np.linalg.qr(a.T,mode='complete')
    assert np.linalg.matrix_rank(a)==22
    g=q[:,:22]
    n=q[:,22:]
    truth=np.array(read('telecom/evidence/consensus.json')['full'])/2
    direct=g@truth
    return g,n,truth,direct

def readout(fit,ids):
    table=np.asarray(read('intent/evidence/table.json'))
    m=table[ids,:,fit]
    fields=['success','clean','writes','extra','reads']
    return {key:dict(zip(fields,map(int,m[:,k,:].sum(0)))) for k,key in enumerate(('original','joint'))}

def rate(msg,expected,ids):
    return dict(correct=int(sum(msg==expected)),intent=int(sum(msg//2==expected//2)),
                region=int(sum(msg%2==expected%2)),**readout(msg,ids))

def device_bound(g,truth,w):
    # Exact extrema on the Boolean cube up to double arithmetic.
    e=g.T@w-truth
    return float(np.abs(np.stack([e[-1]+np.minimum(0,e[:-1]).sum(0),
                                  e[-1]+np.maximum(0,e[:-1]).sum(0)])).max())

def floor_readback(root,t,w,g,truth):
    raw,alpha=install(t,w.T)
    # Serialize and read as a real .safetensors file.
    with tempfile.TemporaryDirectory() as path:
        file=Path(path)/'updated.safetensors'
        file.write_bytes(raw)
        z=Tiny(root,t.arm,file.read_bytes())
    assert z.check()==41760
    keep=np.delete(t.embedding,ALL,0)
    assert np.array_equal(keep,np.delete(z.embedding,ALL,0))
    stored=z.embedding[ALL]
    proof=positive_check(keep,stored)
    rel=(stored[:-1]-stored[-1]).T/alpha
    info=dict(sha256=sha(raw),alpha=float(alpha),domain_bound=device_bound(g,truth,rel),proof=proof)
    return z,rel,info

def least(x,b):
    w,e,r,s=np.linalg.lstsq(x,b,rcond=1e-12)
    assert r==x.shape[1]
    return w

def target(y):
    return np.column_stack([np.eye(3)[y//2],np.eye(2)[y%2]])

def msg(scores):return 2*scores[:,:3].argmax(1)+scores[:,3:5].argmax(1)
