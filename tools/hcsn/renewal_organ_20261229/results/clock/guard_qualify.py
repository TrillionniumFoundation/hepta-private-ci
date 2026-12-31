"""Out-of-sample evaluation of the second persistent clock proposal.
Separate processes commit predictions, then regenerate labels to evaluate.
"""
from pathlib import Path
import hashlib,os,sys,json
import numpy as np
from clock_draw import draw,rows,save,sha
from guard_check import batch,KEYS,compare,reopen,SEAL2,Engine
from clock_bayes import decide
from seq_e import Hia,first_pass
METHODS=KEYS+('integrated',)
BLOCKS=64
COUNT=1024
J=2
def issue(d):
    payload=os.urandom(16).hex()
    name=d/'seed2.json'
    with name.open('x')as f:
        f.write(json.dumps(dict(trial=J,seal=SEAL2,seed=payload),sort_keys=True,indent=1)+'\n')
        f.flush();os.fsync(f.fileno())
    print(name.name,sha(name.read_bytes()),flush=True)
def stream(seed):
    a=json.loads(seed.read_bytes())
    if a['trial']!=J or a['seal']!=SEAL2 or len(bytes.fromhex(a['seed']))!=16:raise ValueError('draw')
    return np.random.Generator(np.random.PCG64(int(a['seed'],16)))
def loc(ix):
    return (2*ix[:,None]+np.arange(2)).reshape(-1)
def blind(d,proposal,seed,build,deps):
    engine=Engine(deps)
    cells,readers=reopen(proposal,SEAL2)
    rng=stream(seed)
    bits=[];hashes=[];inspections=[];tiny={};near={}
    for b in range(BLOCKS):
        data=draw(rng,COUNT)
        pr=np.zeros((2*COUNT,len(METHODS)),'i1')
        xx=[]
        for n in (32,96):
            ix,x=rows(data,n)
            if not len(ix):continue
            scores,act,v=batch(x,cells,readers)
            for k in ['parent','edited']:
                a=np.abs(scores[k])
                tiny[k]=min(tiny.get(k,float('inf')),float(a.min()))
                near[k]=near.get(k,0)+int((a<=1.e-10).sum())
            ix_extra=np.where((np.abs(scores['parent'])<=1.e-10)|(np.abs(scores['edited'])<=1.e-10))[0]
            lead=np.abs(act[:,:,1]).min(1)
            tiny['lead']=min(tiny.get('lead',float('inf')),float(lead.min()))
            near['lead']=near.get('lead',0)+int((lead<=1.e-10).sum())
            ix_extra=np.union1d(ix_extra,np.flatnonzero(lead<=1.e-10))
            if b in (0,31,63):
                alt=np.flatnonzero((scores['parent']>0)!=(scores['edited']>0))
                ix_extra=np.union1d(ix_extra,np.r_[np.arange(min(8,len(x))),alt[:2]])
            if len(ix_extra):xx.append(x[ix_extra])
            scores['integrated']=decide(x)
            pr[loc(ix)]=np.stack([np.where(scores[k]>0,1,-1)for k in METHODS],axis=1)
        if xx:inspections.append([b,compare(xx,cells,readers,build,engine)])
        if np.any(pr==0):raise ValueError('incomplete')
        bits.append(pr)
        hashes.append([sha(data[1].tobytes()),sha(pr.tobytes())])
        if b%8==7:print('done',b+1,flush=True)
    allp=np.concatenate(bits)
    with (d/'decisions.npy').open('xb')as f:np.save(f,allp,allow_pickle=False)
    save(d,'blind2.json',dict(j=J,seed_file=sha(seed.read_bytes()),proposal=SEAL2,methods=list(METHODS),
      blocks=hashes,shape=list(allp.shape),dtype='int8',min_abs=tiny,near=near,native=inspections,
      decisions=sha((d/'decisions.npy').read_bytes())))
def outcome(good,i,b=0):
    a=good[:,b];c=good[:,i]
    fix=int((~a&c).sum());bad=int((a&~c).sum())
    return dict(n=len(a),hit=int(c.sum()),gain=fix,loss=bad,net=fix-bad,changed=fix+bad)
def score(d,blinddir,expected,seed,deps):
    raw=(blinddir/'blind2.json').read_bytes()
    if sha(raw)!=expected:raise ValueError('commit')
    receipt=json.loads(raw)
    if (receipt['seed_file']!=sha(seed.read_bytes())or receipt['proposal']!=SEAL2 or
          receipt['methods']!=list(METHODS)or receipt['j']!=J):raise ValueError('commit')
    path=blinddir/'decisions.npy'
    if sha(path.read_bytes())!=receipt['decisions']:raise ValueError('decisions')
    pr=np.load(path,allow_pickle=False)
    if pr.shape!=(BLOCKS*COUNT*2,len(METHODS))or pr.dtype!=np.dtype('i1')or not np.isin(pr,[-1,1]).all():
        raise ValueError('format')
    rng=stream(seed);y=[];groups=[]
    for b in range(BLOCKS):
        q,x,_,t=draw(rng,COUNT)
        p=pr[b*2*COUNT:(b+1)*2*COUNT]
        if receipt['blocks'][b]!=[sha(x.tobytes()),sha(p.tobytes())]:raise ValueError('order')
        y.append(np.column_stack([t,-t]).ravel())
        groups.append(q.repeat(2))
    truth=np.concatenate(y);group=np.concatenate(groups)
    good=pr==truth[:,None]
    def tab(a):
        return {k:outcome(a,i)for i,k in enumerate(METHODS)}
    a=good[:,0];c=good[:,1]
    g=(c.astype('i1')-a).reshape(-1,2).sum(1)
    r=(a&~c).reshape(-1,2).sum(1)
    pairs=np.stack([g,r],axis=1).astype('i1')
    h=Hia(deps)
    gate=first_pass(pairs,J,engine=h,mode='full')
    ref=first_pass(pairs,J)
    if {k:v for k,v in gate.items()if k!='cost'}!={k:v for k,v in ref.items()if k!='cost'}:raise ValueError('gate')
    save(d,'score2.json',dict(j=J,seed_file=sha(seed.read_bytes()),blind=expected,proposal=SEAL2,
         truth=sha(truth.tobytes()),pair_feedback=sha(pairs.tobytes()),gate=gate,
         all=tab(good),prefix=tab(good[:2*gate['processed']]),per_scenario={str(i):tab(good[group==i])for i in range(24)},
         edited_vs_each={k:outcome(good,1,i)for i,k in enumerate(METHODS)}))
