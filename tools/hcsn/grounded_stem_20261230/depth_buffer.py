"""History-dependent relation chains. No host operation between layers or between frames."""
from pathlib import Path
import csv,sys,json
import numpy as np
from hashlib import sha256
import depth_walk as d
from depth_walk import need,N,slot

def build(root,gain=320):
    orig,w,p,codes,unit=d.make(root,39,.50756,.7446)
    del orig
    S=p.config.effective_residual_scale
    eps=p.config.rms_eps
    j=np.arange(32)
    b=np.sqrt(32.)
    # x = signs/sqrt(32). Initial projection also writes the cancelling term.
    w['input_projection.weight'][32+j,j]=-.26
    for i in range(2):
        for k in w:
            if k.startswith(f'blocks.{i}.'):
                w[k][:]=0
    r0=np.sqrt((1+.26**2)/1024+eps)
    r1=np.sqrt(1/1024+eps)
    for m,sign in enumerate([1,-1]):
        z=j+m*32
        w['blocks.0.drive.weight'][z,j]=sign*2*r0*b
        w['blocks.0.time.bias'][z]=10
        w['blocks.0.out.weight'][j+32,z]=sign/(3*S*b)
        # Dual thresholds create a distinct null for the first frame.
        w['blocks.1.drive.bias'][z]=.50756
        w['blocks.1.gate.weight'][z,j+32]=sign*gain*r1*b
        w['blocks.1.gate.bias'][z]=-gain*.01375
        w['blocks.1.out.weight'][j+64,z]=sign/(S*.7446*b)
    for k in range(2,24):
        rms=np.sqrt(k/1024+eps)
        w[f'blocks.{k}.gate.weight'][:N,slot(k)]=48*rms*codes
    return p,w,codes,unit

def compose(w,codes,unit,edges):
    need(len(edges)==22,'length')
    for i,v in enumerate(edges,2):
        need(v.shape==(N,) and np.max(v)<=N and np.min(v)>=0,'id')
        out=w[f'blocks.{i}.out.weight'][slot(i+1),:N]
        out[:]=0
        a=np.flatnonzero(v)
        out[:,a]=codes[v[a]-1].T/unit

def trial(p,w,codes,ids,edges):
    x=codes[ids-1].astype('<f4')
    n,t=ids.shape
    # No state reset within a sequence. Decode only after the full model pass.
    z=np.concatenate([d.dense_history(w,p.config,x[j:j+8])[:,:,:800].copy()
                     for j in range(0,n,8)]).reshape(n,t,25,32)
    y=d.decode(z[:,:,2:].reshape(-1,23,32),codes).reshape(n,t,23)
    prev=np.zeros_like(ids)
    prev[:,1:]=ids[:,:-1]
    cur=ids
    bins=[]
    delta=np.sqrt(32.)*z[:,:,1]
    margin=float((delta[:,1:]*np.sign(x[:,:-1])).min())
    for i in range(23):
        if i:
            v=np.r_[0,edges[i-1]]
            prev,cur=v[prev],v[cur]
        ref=np.vstack((np.zeros((1,32)),codes))[prev]
        err=np.linalg.norm(z[:,:,i+2]-ref,axis=2)
        a=y[:,:,i]
        bins.append(dict(layer=i+2,active=int((prev!=0).sum()),wrong=int((prev!=a).sum()),
            max=float(err.max()),invalid=int((a==-1).sum())))
    final=y[:,:,-1]
    # Only informative rows across the two explanations (correct lag vs same-frame look-up).
    diff=(cur!=prev)
    diff[:,0]=False
    return final,dict(layers=bins,total=int(ids.size),warm=n*(t-1),distinct=int(len(np.unique(ids[:,:-1]))),
        initial=float(abs(delta[:,0]).max()),lag_min=margin,lag_max=float(abs(delta[:,1:]).max()),
        informative=int(diff.sum()),lag_hit=int((final[diff]==prev[diff]).sum()),
        present_hit=int((final[diff]==cur[diff]).sum()),wrong=int((final!=prev).sum()),
        cold_refused=int((final[:,0]==0).sum()),cold=n,answers=int((prev!=0).sum()))

def run(root,records,path):
    np.seterr(over='raise',invalid='raise')
    p,w,codes,unit=build(root)
    need(sha256(path.read_bytes()).hexdigest()=='19605b4c70b4e518854965d11ace100660a5dd45a3086f5da01f1ab2c3b2e6bc','CSV')
    with path.open(encoding='utf-8-sig') as f:
        ref={r['state']:r['capital'] for r in csv.DictReader(f)}
    states=sorted(ref)
    nonstate=[x['id'] for x in records if x['area'][0] not in ref]
    index={x['area'][0]:x['id'] for x in records}
    values={x['target']:x['seat'] for x in records}
    ids=np.array([index[s] for s in states]+nonstate)
    rng=np.random.default_rng(52701)
    facts=d.facts(records)[2:]
    compose(w,codes,unit,facts)
    pin=d.m.act.digest(w,p)
    # All states, all 13 non-state rows. Independent expected labels use CSV sort order.
    up=np.r_[ids,ids[:1]]
    batches=np.stack([up,np.roll(up,7),np.flip(up),rng.permutation(up)])
    y,qa=trial(p,w,codes,batches,facts)
    good=[ref[states[i+21]] in values.get(int(y[0,i+1]),[]) for i in range(29)]
    negative=int((y[0,30:]==0).sum())
    probes=np.array([[index[states[i]],ids[-1]] for i in range(29)])
    # Same visible final event, 29 different preceding events. Test each deletion.
    actual,ctl=trial(p,w,codes,probes,facts)
    # Destructive intervention can drive a dormant sigmoid beyond the F32 exp range.
    # Retain the original failed intervention and its exact trigger as a separate control.
    old_a=w['blocks.1.gate.weight'].copy()
    old_b=w['blocks.1.gate.bias'].copy()
    old_c=w['blocks.0.out.weight'].copy()
    w['blocks.0.out.weight'][:]=0
    w['blocks.1.gate.weight']*=340/320
    w['blocks.1.gate.bias'][:64]=-340*.01375
    try:
        trial(p,w,codes,probes,facts)
        raise ValueError('expected overrange on F32 build')
    except FloatingPointError as exc:
        failure=str(exc)
        need('overflow' in failure,'failure class')
    finally:
        w['blocks.1.gate.weight'][:]=old_a
        w['blocks.1.gate.bias'][:]=old_b
        w['blocks.0.out.weight'][:]=old_c
    disabled=[]
    for i in range(24):
        mat=w[f'blocks.{i}.out.weight']
        save=mat.copy()
        mat[:]=0
        pred,_=trial(p,w,codes,probes,facts)
        mat[:]=save
        disabled.append(dict(same=int((actual[:,-1]==pred[:,-1]).sum()),
            refused=int((pred[:,-1]==0).sum()),unique=int(len(set(pred[:,-1].tolist())))))
    need(d.m.act.digest(w,p)==pin,'undo')
    prev=np.stack([rng.permutation(N)+1 for _ in range(3)]).reshape(27,113)
    # Guarantee each key is tested as a predecessor at least once.
    prev=np.column_stack([prev,prev[:,0]])
    perm=[rng.permutation(N)+1 for _ in range(22)]
    compose(w,codes,unit,perm)
    cross,stress=trial(p,w,codes,prev,perm)
    shuffle=d.m.act.digest(w,p)
    compose(w,codes,unit,facts)
    need(d.m.act.digest(w,p)==pin,'rollback')
    return dict(gain=320,ablated_gain340=failure,pin=pin,qa=qa,positive=[sum(good),len(good)],negative=[negative,len(y[0,30:])],
           probes=ctl,unique=int(len(set(actual[:,-1].tolist()))),knockouts=disabled,
           nonzero=sum(int(np.count_nonzero(a)) for a in w.values()),
           stress=stress,permuted=shuffle,undone=True)

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),json.load(sys.stdin),Path(sys.argv[2])),sort_keys=True))
