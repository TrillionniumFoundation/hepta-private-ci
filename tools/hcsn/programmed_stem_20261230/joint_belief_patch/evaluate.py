"""Held evaluation from fixed fields. The first six settings are the sole primary panel."""
from pathlib import Path
import json,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
sys.path.insert(0,str(D.parent/'joint_belief_gate'))
from gate import NAMES,load,consume,np,get,check,model,compact,evidence,tasks,prediction,observations,sha,estimate,budget
from patch import lift,combine,lookup
import hashlib
PIN='5411b2c26e2eac71ec919c7657897b3f093cb19c'
FIRST=1600000000000000+int(PIN[:6],16)*10000000
SHIFT=(tasks.Scenario('static_noisy','static',96,.575),
       tasks.Scenario('markov_noisy','markov',80,.7,.15),
       tasks.Scenario('late_single','forced',72,.8,switches=(68,)),
       tasks.Scenario('late_double','forced',96,.75,switches=(24,92)))
def decode():
    raw=(D/'FIELDS.json').read_bytes()
    check(sha(raw)=='66f8b37520dc1653c1b748d74b2259fa23f0e576621ba72e20b7390ab4c0dd26')
    f=json.loads(raw)
    words=get(f['templates'],'<u8').view('u1').reshape(4,8)
    memory=2*np.unpackbits(words,axis=1,bitorder='little').astype('i1')-1
    check(f['radius']==12)
    return dict(memory=memory,**{k:get(z['weights'],'<f4').reshape(2,28) for k,z in f['readouts'].items()})

def predict(obs,cells,legacy,models):
    mass=evidence(legacy,obs).sum(axis=2)
    out={'belief':observations(obs)[1].sum(axis=1)}
    audit={}
    for name,u in zip(NAMES,compact(cells,obs)):
        h=model.features(u)
        audit[name]=h
        old=lift(h,mass,legacy,name)
        out[name+'_prior']=prediction(h,legacy[name+'_prior'])
        out[name+'_pst2']=prediction(old,legacy[name+'_switch'])
        for r in (0,6,12,18,24):
            v=lookup(obs,models['memory'],r)
            _,z,rollback=combine(old,models[name],v)
            check(np.array_equal(rollback,out[name+'_pst2']))
            out[name+'_r'+str(r)]=z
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
        if '_r' in k:
            post=evaluate(s,y,outs[arm+'_pst2'])
            entries[k]['versus_pst2']={q:post[q] for q in ('lost','repaired','changes','delta')}
            v=lookup(xs,models['memory'],int(k.split('_r')[1]))
            entries[k]['activated']=int((v!=0).sum())
    return dict(scene=scene.name,first=first,n=n,horizon=scene.length,full_steps=sum(r['core_calls'] for r in rec),
        input=ids.hexdigest(),symbols=sha(xs.tobytes()),labels=sha(y.tobytes()),max_belief_difference=err,arms=entries)

def main(dst):
    dst.mkdir()
    cells=load()
    legacy=consume(cells)
    models=decode()
    rows=[]
    for j,scene in enumerate(tasks.HELDOUT_SCENARIOS+SHIFT):
        z=one(scene,j,cells,legacy,models,dst)
        rows.append(z)
        print(j,z['scene'],z['arms']['hcsn_r12']['delta'],z['arms']['hcsn_r12']['simultaneous_lower'],flush=True)
    summary={}
    for k in rows[0]['arms']:
        values=[r['arms'][k] for r in rows[:6]]
        summary[k]=dict(delta=[v['delta'] for v in values],
            point=budget([v['delta'] for v in values]),lower=budget([v['simultaneous_lower'] for v in values]),
            shift=[r['arms'][k]['delta'] for r in rows[6:]])
    bundle=dict(registered=PIN,pairs=8192,full_steps=sum(r['full_steps'] for r in rows),rows=rows,summary=summary)
    with (dst/'RESULTS.json').open('x') as f:json.dump(bundle,f,sort_keys=True,indent=1)
    print('closed',bundle['full_steps'],summary['hcsn_r12'],flush=True)
if __name__=='__main__':main(Path(sys.argv[1]))
