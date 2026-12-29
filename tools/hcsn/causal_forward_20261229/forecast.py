"""CPU-only prospective risk, without network or external actions."""
import hashlib,json,sys,tempfile
from pathlib import Path
from time import perf_counter
import numpy as np
ROOT=Path(__file__).resolve().parent
STEM=ROOT.parent/'causal_stem_20261229'
HISTORY=ROOT.parent/'causal_prospect_20261229'
RISK=ROOT.parent/'causal_risk_20261229'
sys.path[:0]=list(map(str,[STEM,HISTORY,RISK]))
from stem import SIZES,F,digest,check
from infer import verified_model
from native import Native
from policy import native_filter,oracle,controls
from history import verify
START='2026-12-29T09:00:00Z'
END='2026-12-30T09:00:00Z'
CUTOFF='2026-12-30T15:00:00Z'


def read(path):
    return json.loads(path.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def save(path,obj):
    path.write_text(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n')


def overlaps(panel,path):
    def sets(a,f):
        return [{r['repo'] for r in a},{(r['repo'],r['workflow']) for r in a},
                {i for r in a for i in f(r)}]
    a=sets(panel,lambda r:[e['run_id'] for e in r['events']])
    b=sets(read(path),lambda r:r['run_ids'] if 'run_ids' in r else [e[1] for e in r['events']])
    return dict(zip(['repo','workflow','run'],[len(x&y) for x,y in zip(a,b)]))


def patched_row(row,risk):
    check(row.dtype==F and row.ndim==1 and np.isfinite(row).all(),'parent')
    check(risk.ndim==1 and ((risk>=0)&(risk<=1)).all(),'risk')
    rows=np.tile(row*F(.25),(len(risk),1))
    rows[:,-1]+=(.75*(1-risk)).astype(F)
    return rows


def forecast(folder,op):
    history=HISTORY/'history.json'
    panel=read(history)
    meta=verify(panel,read(HISTORY/'history_sources.json'))
    meta['overlap']={path.name:overlaps(panel,path) for path in
                     [STEM/'panel.json',STEM/'reserve.json',RISK/'public_panel.json']}
    n=len(panel)
    last=np.array([len(r['events'])-1 for r in panel])
    observed=np.zeros((n,int(last.max()+1)),dtype=int)
    for i,r in enumerate(panel):
        observed[i,:last[i]+1]=[e['y'] for e in r['events']]
    at=np.arange(n),last
    tic=perf_counter()
    risk,single,recipe=native_filter(observed,op)
    paths=dict(hcsn_modes=risk,single=single,fp64=oracle(observed),**controls(observed))
    predicted={k:v[at].astype(float) for k,v in paths.items()}
    predicted.update(always=np.ones(n),never=np.zeros(n))
    q=predicted['hcsn_modes']
    check(np.max(abs(q-predicted['fp64']))<=5e-5,'physical filter')
    stages=dict(modes=dict(seconds=perf_counter()-tic,recipe=recipe,hia=dict(op.report)))
    x=np.zeros(observed.shape+(32,),F)
    x[:,:,0]=1-2*observed
    for size in SIZES:
        tic=perf_counter()
        m=verified_model(size)
        ci=verified_model(size,'ci')
        old=digest(m.head)
        h=m.run(x,native=op)[0][at]
        row=m.head[8]
        original=1-(h@row).astype('d')
        weights=patched_row(row,q)
        p=folder/(size+'.npz')
        with p.open('xb') as f:
            np.savez_compressed(f,edited=weights,base=row,history_sha256=sha(history),
                    source=np.array([r['repo'] for r in panel]),risk=q,profile=size)
        with np.load(p,allow_pickle=False) as store:
            check(np.array_equal(store['edited'],weights),'storage')
            blend=1-np.array([a@b for a,b in zip(h,store['edited'],strict=True)],float)
        formula=.25*original+.75*q
        dev=float(abs(formula-blend).max())
        check(dev<2e-6 and old==digest(m.head),'precision or mutation')
        predicted.update({size:original,size+'_ci':1-(h@ci.head[8]).astype('d'),
                          size+'_edited':blend,size+'_formula':formula})
        stages[size]=dict(seconds=perf_counter()-tic,head=old,parent=digest(row),ci=digest(ci.head[8]),
            rows=digest(weights),file=sha(p),width=m.d+1,max_formula_error=dev,
            hia_cumulative=dict(op.report))
        print(size,dev,flush=True)
    plan=[]
    for i,r in enumerate(panel):
        p={k:float(np.clip(v[i],0,1)) for k,v in predicted.items()}
        check(all(np.isfinite(x) for x in p.values()),'probability')
        plan.append(dict(repo=r['repo'],branch=r['branch'],workflow=r['workflow'],
            observations=len(r['events']),last_input=r['events'][-1]['run_id'],p_failure=p))
    save(folder/'forecasts.json',dict(start=START,end_exclusive=END,
        adjudication_exclusive=CUTOFF,history_sha256=sha(history),plan_sha256=sha(ROOT/'PLAN.md'),
        implementation_sha256=sha(ROOT/'forecast.py'),authority='DENY_ALL',
        external_actions=0,primary='hcsn_modes',comparators=['0.1B','jeffreys_transition'],rows=plan))
    save(folder/'receipts.json',dict(sources=meta,dense_and_filter=stages,valid=int((last+1).sum()),
        padded=int(x.shape[0]*x.shape[1]),steps_advanced_after_last_score_do_not_count=True))


if __name__=='__main__':
    out=Path(sys.argv[1])
    out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        forecast(out,Native(tmp))
