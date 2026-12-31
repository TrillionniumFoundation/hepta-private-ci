"""Held evaluation from fixed fields. The first six settings are the sole primary panel."""
from pathlib import Path
import json,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from gate import *
from examine import decode
import hashlib
PIN='d36be0a68bc7c177e1dd1bd0462118aa2d1cf416'
FIRST=1200000000000000+int(PIN[:6],16)*10000000
SHIFT=(tasks.Scenario('static_noisy','static',96,.575),
       tasks.Scenario('markov_noisy','markov',80,.7,.15),
       tasks.Scenario('late_single','forced',72,.8,switches=(68,)),
       tasks.Scenario('late_double','forced',96,.75,switches=(24,92)))
def predict(obs,cells,legacy,models):
    a,d=bank=observations(obs)
    uniform=np.full_like(a,1/12)
    equal=uniform,d/a*uniform
    last=observations(obs[:,-1:])
    mass=evidence(legacy,obs).sum(axis=2)
    recent_mass=evidence(legacy,obs[:,-1:]).sum(axis=2)
    out={'belief':d.sum(axis=1),'majority':obs.sum(axis=1).astype(float),'last':obs[:,-1].astype(float)}
    audit={}
    for name,u in zip(NAMES,compact(cells,obs)):
        H=model.features(u)
        audit[name]=H
        out[name+'_prior']=prediction(H,legacy[name+'_prior'])
        h=design(H,bank,'DMR')
        out[name+'_dmr']=prediction(h,models[name+'_DMR'])
        g=switch(legacy,name,h,mass)
        for arm in ARMS:
            k=name+'_'+arm
            out[k]=prediction(matrix(h,g,arm),models[k])
        k=name+'_local'
        for suffix,v,z,gate in [
            ('closed',H,bank,np.zeros(len(g))),('open',H,bank,np.ones(len(g))),
            ('reset_core',np.zeros_like(H),bank,None),('uniform',H,equal,None),('last_update',H,last,None)]:
            alt=design(v,z,'DMR')
            if gate is None:
                alt_mass={'uniform':np.full_like(mass,.25),'last_update':recent_mass,'reset_core':mass}[suffix]
                gate=switch(legacy,name,alt,alt_mass)
            out[k+'_'+suffix]=prediction(matrix(alt,gate,'local'),models[k])
        w=models[k].copy()
        w[:,24:84]=0
        out[k+'_no_residual']=prediction(matrix(h,g,'local'),w)
        check(np.array_equal(out[k+'_no_residual']>0,out[name+'_pst2']>0))
    need(all(np.isfinite(v).all() for v in out.values()))
    return out,audit
need=check
def evaluate(scores,truth,old):
    correct=np.where(scores>0,1,-1)==truth
    before=np.where(old>0,1,-1)==truth
    change=(correct.astype('i1')-before).reshape(-1,2).mean(axis=1)
    return dict(correct=int(correct.sum()),repaired=int((correct&~before).sum()),lost=int((~correct&before).sum()),
      changes=int((correct!=before).sum()),delta=float(change.mean()),ties=int((scores==0).sum()),
      score=sha(scores.astype('<f8').tobytes()),**estimate(change))

def one(scene,j,cells,legacy,models,dst):
    first=FIRST+100000*j
    N=8192 if j<6 else 4096
    n=2*N
    xs=np.zeros((n,scene.length),dtype='i1')
    y=np.zeros(n,dtype='i1')
    ids=hashlib.sha256()
    rec=[]
    for i in range(N):
        for off,sign in enumerate((1,-1)):
            v,t=tasks.episode(scene,first+i,sign)
            xs[2*i+off]=v[:,0]
            y[2*i+off]=t[-1]
            ids.update(bytes.fromhex(tasks.input_hash(v)))
            if i<8:
                bank=model.ObservationBank(cells)
                for x in v:bank.observe(x)
                rec.append(bank.terminal(ablate=False))
    need(np.array_equal(y[::2],-y[1::2]) and np.array_equal(xs[::2],-xs[1::2]))
    outs,audit=predict(xs,cells,legacy,models)
    for name in ('hcsn','ewma'):
        need(np.array_equal(np.array([r[name] for r in rec]),audit[name][:16]))
    err=float(np.max(abs(outs['belief'][:16]-[r['baselines']['unknown_bayes'] for r in rec])))
    need(err<1e-10)
    np.savez(dst/(str(j)+'.npz'),x=xs,y=y,**outs)
    entries={}
    for k,s in outs.items():
        arm='ewma' if k.startswith('ewma_') else 'hcsn'
        entries[k]=evaluate(s,y,outs[arm+'_prior'])
    return dict(scene=scene.name,first=first,n=n,horizon=scene.length,full_steps=sum(r['core_calls'] for r in rec),
        input=ids.hexdigest(),symbols=sha(xs.tobytes()),labels=sha(y.tobytes()),max_belief_difference=err,arms=entries)

def main(dst):
    dst.mkdir()
    cells=load()
    legacy=consume(cells)
    _,frozen=decode(D/'FIELDS.json')
    models={**load_frozen(),**frozen}
    rows=[]
    for j,scene in enumerate(tasks.HELDOUT_SCENARIOS+SHIFT):
        z=one(scene,j,cells,legacy,models,dst)
        rows.append(z)
        print(j,z['scene'],z['arms']['hcsn_local']['delta'],z['arms']['hcsn_local']['simultaneous_lower'],flush=True)
    summary={}
    for k in rows[0]['arms']:
        values=[r['arms'][k] for r in rows[:6]]
        summary[k]=dict(delta=[v['delta'] for v in values],
            point=budget([v['delta'] for v in values]),lower=budget([v['simultaneous_lower'] for v in values]),
            shift=[r['arms'][k]['delta'] for r in rows[6:]])
    bundle=dict(registered=PIN,pairs=8192,full_steps=sum(r['full_steps'] for r in rows),rows=rows,summary=summary)
    with (dst/'RESULTS.json').open('x') as f:json.dump(bundle,f,sort_keys=True,indent=1)
    print('closed',bundle['full_steps'],summary['hcsn_local'],flush=True)
if __name__=='__main__':main(Path(sys.argv[1]))
