"""Freeze -> plan -> evaluate. Never import the independent law before sealing."""
from inverse import (np,F,HERE,ROOT,PRIOR,instance,encoded,CLEAN,MODEL,clock,tag,
                     record,worlds,orbit,digest,serial,singleton,addition,UNIT,sys,json,
                     Counter,E6)
from arms import ARMS,PAID,PREFIX,job
from tariffs import guaranteed
from copy import deepcopy
import scipy
from math import ceil

SEED=2012169153
N=512
FILES=('CONFIRM.md','inverse.py','separator.py','separation.json','sparse.py',
       'guard.py','splice.py','arms.py','plan.py')
DEPS=["e6_contingent_refine/retry.py","e6_contingent_refine/actual.py","e6_contingent_refine/obstruction.py","e6_contingent_refine/bp.py","e6_contingent_refine/study.py","e6_contingent_refine/capsule.py","e6_contingent_refine/prior.py","e6_contingent_refine/tariffs.py","e6_contingent/addition.py","e6_contingent/expand.py","e6_contingent/run.py","e6_contingent/planning.py","e6_contingent/contingent.py","e6_contingent_refine/joint.py","e6_schedule/task.py","e6_schedule/native.py","e6_schedule/robust.py","e6_schedule/planner.py","e6_schedule/schedule_scoring.py","e6_dominance/scene.py","e6_dominance/bounds.py","e6_schedule/PROTOCOL.md","innovation_e6/edits.py","neuron_evidence/experiment.py","neuron_evidence/pinned.sha256","actuation_e6/policy.py","actuation_e6/certificate.py","e6_contingent_refine/proof5.json","e6_contingent_refine/proof6.json"]

def version():
    return dict(seed=SEED,n=N,model=E6,
        prior='88aa070d6e8fa71184e19994b33308b3341dcc67',
        runtime=[sys.version.split()[0],np.__version__,scipy.__version__],
        source={k:digest(HERE/k) for k in FILES},
        uses={k:digest(ROOT/k) for k in DEPS})

def neighbors(p):
    out=[]
    for key,domain in worlds.DOMAIN.items():
        for j,x in enumerate(p[key] if type(p[key]) is list else [p[key]]):
            for y in domain:
                if x==y:
                    continue
                a=deepcopy(p)
                if type(a[key]) is list:
                    a[key][j]=y
                else:
                    a[key]=y
                a['id']='inverse-neighbor-'+str(len(out))
                out.append(a)
    return out

def signatures(rows):
    return {tag({k:p[k] for k in worlds.DOMAIN}) for p in rows}

def source(dev):
    p=instance()[0]
    if dev:
        return dict(dev=[p]+worlds.sample(123151,5,'dev'))
    base=worlds.sample(SEED,N,'inverse')
    near=neighbors(p)
    sig=signatures(base+near+[p])
    assert len(sig)==len(base)+len(near)+1
    for seed,n in [(123151,60),(2012168753,512),(2012168853,512),(2012168953,512),
                   (2012169053,512),(64903751821,2048),(773019152,2048)]:
        assert not (sig-signatures([p]))&signatures(worlds.sample(seed,n,'exclude'))
    return dict(old=[p],near=near,iid=[next(orbit(a,False)) for a in base],
                stress=[next(orbit(a,True)) for a in base])

def prove(panel,kind,mode):
    tic=clock()
    assert encoded(MODEL)==CLEAN
    cold=clock()-tic
    rows=[]
    summary=Counter()
    for i,p in enumerate(panel):
        item=job(i,p,'full' if kind in ('old','near','dev') else 'quick')
        rows.append(item)
        summary.update(item['counts'])
        if (i+1)%32==0:
            print('planned',kind,i+1,flush=True)
    tic=clock()
    assert encoded(MODEL)==CLEAN
    cold+=clock()-tic
    name='cpu_'+kind+'.json'
    cols=['search']+list(PAID)
    costs=dict(cold=cold,columns=cols,ns=[[row['costs'][k] for k in cols] for row in rows])
    if mode=='verify':
        costs=json.loads((HERE/name).read_text())
    meter=record(name,costs,mode)
    assert costs['columns']==cols and len(costs['ns'])==len(rows)
    lower={m:sum(t['lo'][m] for t in rows)/(UNIT*len(rows)) for m in ARMS}
    seal=dict(worlds=tag(panel),n=len(panel),summary=summary,lower=lower,meter=meter,
              plans={k:tag([serial(t['plans'][k]) for t in rows]) for k in ARMS},
              proofs=tag([[t['proofs'],t['lo'],t['counts']] for t in rows]))
    if kind=='old':
        seal['witness']=record('world59.json',dict(p=tag(panel[0]),proofs=rows[0]['proofs']),mode)
    print('ready',kind,len(rows),lower,summary['edit_target'],summary['edit_accepted_flow'],flush=True)
    return rows,seal,costs

def bill(costs,rows):
    prices={}
    n=len(rows)
    cold=(costs['cold']+n-1)//n
    for i,k in enumerate(PAID,1):
        t=[v[0]+v[i]+cold for v in costs['ns']]
        vals=[F(r['lo'][k],UNIT) for r in rows]
        x=guaranteed(t,vals)
        x.update(total_s=sum(t)/1.e9,compile_s=sum(v[i] for v in costs['ns'])/1.e9,
                 search_s=sum(v[0] for v in costs['ns'])/1.e9)
        prices[k]=x
    return prices

def score(panel,rows,law,flip):
    from schedule_scoring import aggregate,worldscores
    env=addition.Flip(law,flip)
    f=flip if flip==.05 else 0.
    results=[worldscores(dict(p,failure_probability=p['failure_probability']+f),env,t['plans'])
             for p,t in zip(panel,rows,strict=True)]
    out={}
    local={}
    counters={}
    for k in ARMS:
        data=[q[k] for q in results]
        m,values,_=aggregate(data,None)
        counters[k]=values
        local[k]=np.asarray([addition.local(x) for x in data])
        d=local[k]-local['e6']
        diff=m['J']-out['e6']['J'] if k!='e6' else 0.
        if flip!=1.:
            thresholds=np.asarray([t['lo'][k] for t in rows])/UNIT
            assert (d>=thresholds-1.e-10).all() and diff>=thresholds.mean()-1.e-10
        assert (values[:,(1,3,4)]<=counters['e6'][:,(1,3,4)]+1.e-10).all()
        out[k]=dict(**m,dJ=diff,worst=float(d.min()),losses=int((d< -1.e-10).sum()),
                    zero=int((abs(d)<=1.e-10).sum()))
        if k.endswith('flow'):
            b=local[k.split('_')[0]+'_base']
            out[k].update(base_lost=int((local[k]<b-1.e-10).sum()),
                          base_won=int((local[k]>b+1.e-10).sum()))
    return out

def main(mode):
    if mode not in ('freeze','dev','verify','run'):
        raise ValueError('mode')
    if mode=='freeze':
        print(record('freeze.json',version(),mode))
        return
    env=record('freeze.json',version(),'dev' if mode=='dev' else 'verify')
    src=source(mode=='dev')
    data={}
    seal={}
    prices={}
    for kind,panel in src.items():
        rows,lock,meter=prove(panel,kind,mode)
        data[kind]=rows
        seal[kind]=lock
        prices[kind]=bill(meter,rows)
    key=record('plans.json',dict(freeze=env,studies=seal),mode)
    print('sealed',key,flush=True)
    from edits import OWN
    from experiment import E6 as archive
    laws=dict(learned=OWN,independent=addition.context.load_independent(addition.codec.decode(archive)['nominal_raw'],31))
    for kind,panel in src.items():
        result={}
        for name,law in laws.items():
            result[name]={k:score(panel,data[kind],law,q) for k,q in
                          [('clean',0.),('wide',.05),('reverse',1.)]}
        print(kind,record('metrics_'+kind+'.json',dict(plans=key,price=prices[kind],score=result),mode),
              result['learned']['clean']['edit_flow']['dJ'],flush=True)
if __name__=='__main__':
    main(sys.argv[1])
