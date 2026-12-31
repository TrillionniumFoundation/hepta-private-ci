"""Blind 15-condition paired test, retaining raw predictions for independent recomputation."""
from pathlib import Path
import sys,json,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from guarded import check,sha,np,open_fields,load,consume,infer
from contract import tasks,model
from scipy.special import betaincinv
PIN='20aa5bb37e318648954f36fed37f9a2c1dd1f221'
FIRST=3100000000000000+int(PIN[:6],16)*10000000
WEIGHTS='11eeda98f3c75ed177d16ddc0acb125d2923f79642c9966221d927afdaa95eea'
EXTRA=(
 tasks.Scenario('static_noisy','static',96,.575),
 tasks.Scenario('markov_noisy','markov',80,.7,.15),
 tasks.Scenario('late_single','forced',72,.8,switches=(68,)),
 tasks.Scenario('late_double','forced',96,.75,switches=(24,92)),
 tasks.Scenario('static_weak','static',80,.525),
 tasks.Scenario('rapid','markov',128,.9,.375),
 tasks.Scenario('triple','forced',96,.85,switches=(16,40,72)),
 tasks.Scenario('last_eight','forced',128,.7,switches=(120,)))
LIMITS=[.05,-.02,-.02,.05]+[-.02]*10
def lower(k,n):
    if not k:return 0.
    return float(betaincinv(k,n-k+1,.05/60))
def compare(z,b):
    d=z.astype('i1')-b
    changes=d.reshape(-1,2).sum(axis=1)
    n=len(changes)
    ab=[[int((changes>=t).sum()),int((changes<=-t).sum())] for t in (1,2)]
    low=sum(lower(g,n)+lower(n-l,n)-1 for g,l in ab)/2
    gains=int((d>0).sum());losses=int((d<0).sum())
    check((gains-losses)==sum(a-b for a,b in ab))
    return dict(gain=gains,loss=losses,delta=float(d.mean()),lower=low,counts=ab)
def one(dst,cells,legacy,models,scene,j):
    n=16384
    seed=FIRST+100000*j
    x=np.empty((2*n,scene.length),'i1')
    y=np.empty(2*n,'i1')
    raw=hashlib.sha256()
    reference=[]
    for i in range(n):
        for a,sign in enumerate((1,-1)):
            obs,target=tasks.episode(scene,seed+i,sign)
            x[2*i+a]=obs[:,0]
            y[2*i+a]=target[-1]
            raw.update(bytes.fromhex(tasks.input_hash(obs)))
            if i<8:
                bank=model.ObservationBank(cells)
                for r in obs:bank.observe(r)
                reference.append(bank.terminal(ablate=False))
    check(np.array_equal(x[::2],-x[1::2]) and np.array_equal(y[::2],-y[1::2]))
    preds,feats,votes=infer(x,cells,legacy,models)
    for k in ['hcsn','ewma']:check(np.array_equal(feats[k][:16],[r[k] for r in reference]))
    check(all(np.isfinite(v).all() for v in preds.values()))
    with (dst/(str(j)+'.npz')).open('xb') as fd:np.savez(fd,x=x,y=y,vote=votes['guard'],**preds)
    ok={k:np.where(v>0,1,-1)==y for k,v in preds.items()}
    scores={}
    for k,z in ok.items():
        rep='ewma' if k.startswith('ewma') else 'hcsn'
        scores[k]=dict(correct=int(z.sum()),ties=int((preds[k]==0).sum()),digest=sha(preds[k].astype('<f8').tobytes()),
                 **{b:compare(z,ok[rep+'_'+b]) for b in ('prior','pst2','history')})
    return dict(seed=seed,n=n,scene=scene.name,horizon=scene.length,arms=scores,raw=raw.hexdigest(),
                x=sha(x.tobytes()),y=sha(y.tobytes()),hits={k:int((z!=0).sum()) for k,z in votes.items()},
                steps=sum(r['core_calls'] for r in reference))
def counterfactual(dst,cells,legacy,models,p,j):
    n=4096
    seed=FIRST+100000*j
    scene=tasks.Scenario('paired','static',128,p)
    x=np.empty((n*2,128),'i1')
    y=np.empty(2*n,'i1')
    ids=hashlib.sha256()
    for i in range(n):
        for a,sign in enumerate((1,-1)):
            obs,t=tasks.episode(scene,seed+i,sign)
            check((t==sign).all())
            x[2*i+a]=obs[:,0]
            y[2*i+a]=t[-1]
            ids.update(bytes.fromhex(tasks.input_hash(obs)))
    check(np.array_equal(x[::2],-x[1::2]) and np.array_equal(y[::2],-y[1::2]))
    out={}
    packed={'x':x,'y':y}
    for k in (0,1,4,8,16):
        alt=x.copy()
        if k:alt[:,-k:]*=-1
        predictions,_,_=infer(alt,cells,legacy,models)
        for key,score in predictions.items():
            choice=np.where(score>0,1,-1).astype('i1')
            packed[key+'_'+str(k)]=choice
            if k:
                ok=packed[key+'_0']==y
                flipped=choice==-y
                out[key][str(k)]=dict(reversed=int(flipped.sum()),joint=int((ok&flipped).sum()),
                           balanced=float((ok.mean()+flipped.mean())/2))
            else:out[key]=dict(static=int((choice==y).sum()))
    with (dst/(str(j)+'.npz')).open('xb') as fd:np.savez(fd,**packed)
    return dict(seed=seed,n=n,reliability=p,arms=out,raw=ids.hexdigest(),
                x=sha(x.tobytes()),y=sha(y.tobytes()),forecast=sha(b''.join(v.tobytes() for name,v in sorted(packed.items()))))
def main(folder):
    models=open_fields(WEIGHTS)
    cells=load()
    legacy=consume(cells)
    folder.mkdir()
    rows=[]
    for j,s in enumerate(tasks.HELDOUT_SCENARIOS+EXTRA):
        r=one(folder,cells,legacy,models,s,j)
        rows.append(r)
        a=r['arms']['hcsn_guard']
        print(j,s.name,round(a['prior']['lower'],6),round(a['history']['lower'],6),flush=True)
    accept={}
    for k in rows[0]['arms']:
        accept[k]=dict(primary=all(r['arms'][k]['prior']['lower']>=v for r,v in zip(rows,LIMITS,strict=True)),
                  last=rows[-1]['arms'][k]['history']['lower']>=.10)
    train=json.loads((D/'FIELDS.json').read_bytes())['readouts']['hcsn']['cases']['guard']['certificate']
    gate=train['certified']==354 and train['cost']<=4 and all(accept['hcsn_guard'].values())
    counter=[counterfactual(folder,cells,legacy,models,p,j) for j,p in enumerate([.6,.7,.8],14)]
    result=dict(counter=counter,plan=PIN,weights=WEIGHTS,rows=rows,accept=accept,gate=gate,steps=sum(r['steps'] for r in rows))
    with (folder/'RESULTS.json').open('xb') as f:f.write((json.dumps(result,sort_keys=True,indent=1)+'\n').encode())
    print('primary',gate,result['steps'],flush=True)
if __name__=='__main__':main(Path(sys.argv[1]))
