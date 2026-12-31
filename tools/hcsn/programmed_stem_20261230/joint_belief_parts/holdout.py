"""One precommitted held panel. All predictors consume observations only."""
from pathlib import Path
import sys,json,hashlib,time
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/'joint_persist2'),str(D.parent/'joint_persist')]
from head import consume,load,model,evidence
from contract import compact,tasks,sha,need,np
from parts import design,ARMS,get,prediction,observations,field
from protocol import estimate,budget
PIN='51d80c1756309c0785edb03077e8b330d423f900'
FIRST=800000000000000+int(PIN[:6],16)*10000000
N=8192
def load_frozen():
    raw=(D/'FIELDS.json').read_bytes()
    need(sha(raw)=='849b488607c24cde55ea0b90a0deb252a5283b3fcd491e6e743bae831d0df67b')
    rec=json.loads(raw)
    need(np.array_equal(get(rec['bank'],'<f8').reshape(12,2),field()))
    models={k:get(v['stored'],'<f4').reshape(2,v['width']) for k,v in rec['cases'].items()}
    need(set(models)=={name+'_'+arm for name in ['hcsn','ewma'] for arm in ARMS})
    return models

def predict(obs,cells,legacy,models):
    a,d=bank=observations(obs)
    uniform=np.full_like(a,1/12)
    equal=uniform,d/a*uniform
    last=observations(obs[:,-1:])
    m=evidence(legacy,obs).sum(axis=2)
    out={'belief':d.sum(axis=1),'uniform_means':(d/a).mean(axis=1),
         'last':obs[:,-1].astype(float),'majority':obs.sum(axis=1).astype(float)}
    audit={}
    for name,u in zip(('hcsn','ewma'),compact(cells,obs)):
        H=model.features(u)
        audit[name]=H
        old=model.score(legacy[name+'_prior'],H)
        out[name+'_prior']=old
        mask=(m@legacy['reduction'][:4].astype(float)>=0)&(abs(old)<=legacy['reduction'][4])
        screen=np.column_stack((H,H[:,[0,3]]*mask[:,None]))
        out[name+'_pst2']=model.score(legacy[name+'_switch'],screen)
        for arm in ARMS:
            k=name+'_'+arm
            out[k]=prediction(design(H,bank,arm),models[k])
            if arm=='DMR':
                for tag,v,b in [('reset_old',np.zeros_like(H),bank),('uniform',H,equal),
                               ('last_update',H,last),('zero_belief',H,None)]:
                    mat=design(v,b if b is not None else bank,arm)
                    if b is None:mat[:,24:]=0
                    out[k+'_'+tag]=prediction(mat,models[k])
    need(all(np.isfinite(v).all() for v in out.values()))
    return out,audit

def evaluate(scores,truth,old):
    correct=np.where(scores>0,1,-1)==truth
    before=np.where(old>0,1,-1)==truth
    change=(correct.astype('i1')-before).reshape(-1,2).mean(axis=1)
    return dict(correct=int(correct.sum()),repaired=int((correct&~before).sum()),lost=int((~correct&before).sum()),
      changes=int((correct!=before).sum()),delta=float(change.mean()),ties=int((scores==0).sum()),
      score=sha(scores.astype('<f8').tobytes()),**estimate(change))

def one(scene,j,cells,legacy,models,dst):
    first=FIRST+100000*j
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
        need(np.array_equal(np.array([r[name] for r in rec]),audit[name][:16]),'projection')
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
    models=load_frozen()
    rows=[]
    for j,scene in enumerate(tasks.HELDOUT_SCENARIOS):
        z=one(scene,j,cells,legacy,models,dst)
        rows.append(z)
        print(j,z['scene'],z['arms']['hcsn_DMR']['delta'],z['arms']['hcsn_DMR']['simultaneous_lower'],flush=True)
    summary={}
    for k in rows[0]['arms']:
        values=[r['arms'][k] for r in rows]
        summary[k]=dict(delta=[v['delta'] for v in values],
            point=budget([v['delta'] for v in values]),lower=budget([v['simultaneous_lower'] for v in values]))
    bundle=dict(registered=PIN,pairs=N,full_steps=sum(r['full_steps'] for r in rows),rows=rows,summary=summary)
    with (dst/'HOLDOUT.json').open('x') as f:json.dump(bundle,f,sort_keys=True,indent=1)
    print('closed',bundle['full_steps'],summary['hcsn_DMR'],flush=True)
if __name__=='__main__':main(Path(sys.argv[1]))
