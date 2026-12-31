"""Third registered decision. Grade only after the full ordered decisions are independently pinned."""
from pathlib import Path
import os,sys,json
import numpy as np
from clock_draw import draw,rows,save,sha
from clock_tail import load,select,verify,Engine,reopen,SEAL2,require
from seq_e import Hia,first_pass
from guard_qualify import loc,outcome
METHODS=('guard2','conditional','original','unconstrained','ewma_safe','unknown_bayes','integrated','majority')
BLOCKS=64
COUNT=1024
J=3
SEAL3='34aa74876e4bc8ab6e509e35d8c91562c06621b14dd91294eaf993f6d8ea9a21'
def issue(d):
    payload=os.urandom(16).hex()
    name=d/'seed3.json'
    with name.open('x')as f:
        f.write(json.dumps(dict(trial=J,seal=SEAL3,seed=payload),sort_keys=True,indent=1)+'\n')
        f.flush();os.fsync(f.fileno())
    print(name.name,sha(name.read_bytes()),flush=True)
def stream(seed):
    a=json.loads(seed.read_bytes())
    if a['trial']!=J or a['seal']!=SEAL3 or len(bytes.fromhex(a['seed']))!=16:raise ValueError('draw')
    return np.random.Generator(np.random.PCG64(int(a['seed'],16)))
def blind(d,proposal,field,seed,build,deps):
    engine=Engine(deps)
    cells,c=reopen(proposal,SEAL2)
    bank=load(field,SEAL3)
    rng=stream(seed)
    bits=[];hashes=[];inspections=[]
    tiny=1.;count=flagged=tied=0
    for b in range(BLOCKS):
        data=draw(rng,COUNT)
        pr=np.zeros((2*COUNT,len(METHODS)),'i1')
        xx=[]
        for n in (32,96):
            ix,x=rows(data,n)
            if not len(x):continue
            result,margin,offered,close=select(x,cells,c,bank)
            tiny=min(tiny,float(margin.min()))
            flagged+=offered;tied+=close
            extra=np.flatnonzero(margin<=1.e-10)
            count+=len(extra)
            if b in (0,31,63):
                changed=np.flatnonzero(result[:,0]!=result[:,1])
                extra=np.union1d(extra,np.r_[np.arange(min(8,len(ix)*2)),changed[:4]])
            if len(extra):xx.append((x[extra],result[extra,:2]))
            pr[loc(ix)]=result
        if xx:inspections.append([b,verify(xx,cells,c,bank,build,engine)])
        require(not np.any(pr==0),'incomplete')
        bits.append(pr)
        hashes.append([sha(data[1].tobytes()),sha(pr.tobytes())])
        if b%8==7:print('done',b+1,flush=True)
    allp=np.concatenate(bits)
    with (d/'decisions.npy').open('xb')as f:np.save(f,allp,allow_pickle=False)
    save(d,'blind3.json',dict(j=J,seed_file=sha(seed.read_bytes()),proposal=SEAL3,methods=list(METHODS),
          blocks=hashes,shape=list(allp.shape),dtype='int8',min_abs=tiny,near=count,native=inspections,
          integer_rechecks=flagged,near_conditional=tied,decisions=sha((d/'decisions.npy').read_bytes())))
def score(d,blinddir,expected,seed,deps):
    raw=(blinddir/'blind3.json').read_bytes()
    if sha(raw)!=expected:raise ValueError('commit')
    receipt=json.loads(raw)
    if (receipt['seed_file']!=sha(seed.read_bytes())or receipt['proposal']!=SEAL3 or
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
    save(d,'score3.json',dict(j=J,seed_file=sha(seed.read_bytes()),blind=expected,proposal=SEAL3,
         truth=sha(truth.tobytes()),pair_feedback=sha(pairs.tobytes()),gate=gate,
         all=tab(good),prefix=tab(good[:2*gate['processed']]),per_scenario={str(i):tab(good[group==i])for i in range(24)},
         edited_vs_each={k:outcome(good,1,i)for i,k in enumerate(METHODS)}))
