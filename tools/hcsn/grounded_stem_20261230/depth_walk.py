"""Independent 0.1B stem with a new code block at every layer. CPU and cold events only."""
import csv,json,sys
from hashlib import sha256
from pathlib import Path
import numpy as np
from tools.hcsn.grounded_stem_20261230 import scale_replay as r, massive_cell as m
from tools.hcsn.grounded_stem_20261230.scale_cold import load_manifest
from tools.hcsn.grounded_stem_20261230.scale_visit_dense import dense_history

need=r.require
N=1017
def slot(i):
    return slice(32*i,32*(i+1))

def make(root,bias=36,drive=.55,response=None):
    need(bias in (36,39) and 0<drive<=1,'design')
    p=r.program_for('0.1B')
    cfg=p.config
    manifest=json.loads(Path(__file__).with_name('scale_results.json').read_bytes())['scales']['0.1B']
    orig,_=load_manifest(root/'0.1B',manifest,p)
    need(cfg.layers==24 and cfg.width==1024,'shape')
    w={k:np.zeros_like(a,subok=False) for k,a in orig.items()}
    w['input_projection.weight'][:32]=np.eye(32)
    codes=m.codes(N)
    off=codes@codes.T-np.eye(N)
    need(np.max(off)<.501,'separation')
    d=np.full((1,1,1),drive,dtype=np.float32)
    a=float(r.flow(d,np.zeros_like(d))[0,0,0])
    unit=(cfg.effective_residual_scale*6*(a-.375) if response is None else cfg.effective_residual_scale*response)*float(r.sigmoid(np.array([48.-bias]))[0])
    for k in range(24):
        prefix='blocks.'+str(k)+'.'
        w[prefix+'drive.bias'][:N]=drive
        w[prefix+'gate.bias'][:N]=-bias
        rms=np.sqrt((k+1)/cfg.width+cfg.rms_eps)
        w[prefix+'gate.weight'][:N,slot(k)]=48*rms*codes
    return orig,w,p,codes,unit

def install(w,codes,unit,edges):
    for i,v in enumerate(edges):
        need(v.shape==(N,) and np.max(v)<=N and np.min(v)>=0,'labels')
        out=w[f'blocks.{i}.out.weight'][slot(i+1),:N]
        out[:]=0
        nz=np.flatnonzero(v)
        out[:,nz]=codes[v[nz]-1].T/unit

def read(w,p,codes,ids,steps=1):
    z=codes[ids-1].astype('<f4')
    x=np.repeat(z[:,None,:],steps,axis=1)
    chunks=[dense_history(w,p.config,x[i:i+128])[:,-1,:800] for i in range(0,len(x),128)]
    blocks=np.vstack(chunks).reshape(len(x),25,32)
    need(np.array_equal(blocks[:,0],z),'input')
    return blocks[:,1:]

def decode(raw,codes):
    x=raw.reshape(-1,32).astype(np.float64)
    out=[]
    for start in range(0,len(x),512):
        q=x[start:start+512]
        d=q@codes.T
        j=d.argmax(axis=1)
        near=np.linalg.norm(q-codes[j],axis=1)<.25
        null=np.linalg.norm(q,axis=1)<.25
        out.extend(np.where(near,j+1,np.where(null,0,-1)).tolist())
    return np.array(out).reshape(raw.shape[:2])

def trial(w,p,codes,edges,ids):
    raw=read(w,p,codes,ids)
    y=decode(raw,codes)
    aim=ids
    err=[]
    for i,links in enumerate(edges):
        aim=np.r_[0,links][aim]
        goal=np.vstack((np.zeros((1,32)),codes))[aim]
        err.append([int(np.count_nonzero(aim)),int(np.count_nonzero(y[:,i]!=aim)),
                    float(np.linalg.norm(raw[:,i]-goal,axis=1).max())])
    return y,err

def facts(records):
    a=np.zeros(N,dtype=np.int64)
    b=a.copy()
    for t in records:
        i=t['id']-1
        need(0<=i<N and b[i]==0,'address')
        a[i]=t['successor']
        b[i]=t['target']
    return [a]*23+[b]

def report(root,records,external,bias=36):
    orig,w,p,codes,unit=make(root,bias)
    ids=np.array([r['id'] for r in records])
    edges=facts(records)
    install(w,codes,unit,edges)
    pin=m.act.digest(w,p)
    primary,bounds=trial(w,p,codes,edges,np.arange(1,N+1))
    result=primary[ids-1,-1]
    need(sha256(external.read_bytes()).hexdigest()=='19605b4c70b4e518854965d11ace100660a5dd45a3086f5da01f1ab2c3b2e6bc','reference')
    with external.open(encoding='utf-8-sig') as f:
        ref={row['state']:row['capital'] for row in csv.DictReader(f)}
    need(len(ref)==50,'states')
    states=sorted(ref)
    by_name={t['area'][0]:t['id'] for t in records}
    seats={t['target']:t['seat'] for t in records}
    answers=[ref[states[i+23]] in seats.get(int(primary[by_name[state]-1,-1]),[])
             for i,state in enumerate(states[:-23])]
    negative=[by_name[n]-1 for n in states[-23:]]+[r['id']-1 for r in records if r['area'][0] not in ref]
    zeros=int(np.sum(primary[negative,-1]==0))
    ablated=[]
    for k in range(24):
        out=w[f'blocks.{k}.out.weight']
        a=out.copy()
        out[:]=0
        z=decode(read(w,p,codes,ids),codes)
        out[:]=a
        ablated.append([int(((z[:,-1]==result)&(result>0)).sum()),int((z[:,-1]==0).sum())])
    need(m.act.digest(w,p)==pin,'restore')
    warm=decode(read(w,p,codes,ids,2),codes)
    contrast=dict(factual=pin,nnz=sum(int(np.count_nonzero(x)) for x in w.values()),
        changed=sum(int(np.count_nonzero(x!=orig[k])) for k,x in w.items()),unit=unit,
        layers=bounds,positive=[sum(answers),len(answers)],negative=[zeros,len(negative)],
        repeated_changed=int(np.count_nonzero(warm[:,-1]!=result)),ablated=ablated)
    # Dense permutation stress uses a different mapping at each depth. Every query has a valid result.
    rng=np.random.default_rng(170401)
    perm=[1+rng.permutation(N) for _ in range(24)]
    install(w,codes,unit,perm)
    shuffled,details=trial(w,p,codes,perm,np.arange(1,N+1))
    contrast['stress']=dict(pin=m.act.digest(w,p),layers=details,
        unique=len(set(shuffled[:,-1].tolist())),nnz=sum(int(np.count_nonzero(x)) for x in w.values()))
    install(w,codes,unit,edges)
    need(m.act.digest(w,p)==pin,'rollback')
    return contrast

if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]),json.load(sys.stdin),Path(sys.argv[2]),int(sys.argv[3]) if len(sys.argv)>3 else 36),sort_keys=True))
