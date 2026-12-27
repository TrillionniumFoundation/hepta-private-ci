"""Independent computation using the 100 published descriptions. No agent."""
import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[k]='1'
import json
import sys
from pathlib import Path
import time
from collections import defaultdict
import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
import circuit
import data
import fit
import statistics_audit
from data import check,sha

METHODS=['wsp','lr','cold10','cold200','warm10','warm200','closed','gradient64']
METRICS=['auc','accuracy','brier','logloss']
SOURCES=['PROTOCOL.md','fit.py','circuit.py','data.py','statistics_audit.py','replicate.py']

def measure(p,y):
    check(p.shape==(len(y),2) and np.isfinite(p).all(),'finite')
    check(np.allclose(p.sum(1),1.,rtol=0,atol=1.e-13) and p.min()>=0,'probabilities')
    return [float(roc_auc_score(y,p[:,1])),float(np.mean(p.argmax(1)==y)),
            float(np.mean((p[:,1]-y)**2)),float(-np.log(p[np.arange(len(y)),y].clip(1.e-15,1)).mean())]

def average(rows):
    return np.mean(rows,axis=0).tolist()

def logistic(z,y,tr):
    return LogisticRegression(max_iter=5000).fit(z[tr],y[tr]).predict_proba(z)

def reconstruct(task,blind,i,d,y):
    tr,te=data.split(y,i)
    check(not set(tr)&set(te) and len(tr)==32 and len(te)==len(y)-32,'split')
    z,features=data.encode(d,tr)
    model=circuit.Declarations(features).reconstruct(data.source(task,blind,i).read_text())
    return model,z,tr,te

def learn(model,z,y,tr,i,times):
    x,t=z[tr],y[tr]
    p={}
    for name,m in [('warm',model),('cold',fit.random_like(model,i))]:
        start=time.process_time_ns()
        solutions=fit.bp(m,x,t)
        times[name].append((time.process_time_ns()-start)/1.e6)
        for steps,network in solutions.items():
            p[name+str(steps)]=fit.prob(network.logits(z))
    a,b,errors=fit.head(model,x,t)
    for k,m in [('closed',a),('gradient64',b)]:
        p[k]=fit.prob(m.logits(z))
    errors['prediction_gap']=float(np.max(abs(p['closed']-p['gradient64'])))
    errors['weight_gap']=float(max(np.max(abs(v-u)) for v,u in
                                   zip(a.W+a.b,b.W+b.b,strict=True)))
    errors['wsp_words']=sum(v.size for v in model.W+model.b)
    errors['wsp_nonzero']=sum(np.count_nonzero(v) for v in model.W+model.b)
    return p,errors

def replay(task,blind,i,frames,rows,times):
    d,y,flip=frames[blind]
    model,z,tr,te=reconstruct(task,blind,i,d,y)
    ds=data.name(task,blind)
    ref=rows[ds,i,'wsp']
    check(list(model.shape)==ref['arch'] and model.act==ref['act'],'structure')
    check(len(te)==ref['n_test'] and ref['n_train']==32,'sample counts')
    p,errors=learn(model,z,y,tr,i,times)
    check(errors['wsp_words']==ref['params'],'count')
    scores=model.logits(z)
    p['wsp']=fit.prob(scores)
    p['lr']=logistic(z,y,tr)
    stats={k:measure(p[k][te],y[te]) for k in METHODS}
    for method,key in [('wsp','wsp'),('lr','logreg/ridge'),('warm200','wsp+finetune'),
                       ('cold200','same_arch_random+adam')]:
        unit=rows[ds,i,key]
        errors[method+'_acc']=abs(stats[method][1]-unit['accuracy'])
        if 'roc_auc' in unit:
            errors[method+'_auc']=abs(stats[method][0]-unit['roc_auc'])
    if i<3:
        k=np.sort(np.random.default_rng(1000+i).choice(len(te),size=200,replace=False))
        for label,part in [('sub',te[k]),('rest',np.delete(te,k))]:
            pub=rows[ds,i,'wsp@'+label]
            check(len(part)==pub['n_test'],'subgroup')
            errors['wsp_'+label]=abs(measure(p['wsp'][part],y[part])[0]-pub['roc_auc'])
    # Geometry-only control. Exact signed permutations on the post-encoding space.
    moved,order,sign=fit.transport(model,z.shape[1],816792+i)
    alternate=moved.logits(z[:,order]*sign)
    errors['permutation_logits']=float(np.max(abs(alternate-scores)))
    errors['permutation_argmax']=int(np.sum(alternate.argmax(1)!=scores.argmax(1)))
    # Common support and mapped LR on identical training rows.
    _,other,_=frames[1-blind]
    common=np.intersect1d(te,data.split(other,i)[1])
    check(set(np.unique(y[common]))=={0,1},'test support')
    shared={k:measure(p[k][common],y[common])[0] for k in ('wsp','lr')}
    if blind==0:
        xb,yb,flipb=frames[1]
        za,_=data.encode(xb,tr)
        alt=logistic(za,yb,tr)[:,::(-1 if flipb else 1)]
        same=measure(alt[common],y[common])
        shared['lr_repaired']=same[0]
        errors['matched_lr_prob']=float(np.max(abs(alt[common]-p['lr'][common])))
    return stats,errors,shared

def collect(records,group,blind):
    return {k:average([records[t][blind]['full'][k] for t in group]) for k in METHODS}

def groups(records,group):
    def diffs(g):
        return [records[t]['named']['full']['wsp'][0]-records[t]['blind']['full']['wsp'][0] for t in g]
    def shared(g,a,b):
        return float(np.mean([records[t][a[0]]['shared'][a[1]]-records[t][b[0]]['shared'][b[1]] for t in g]))
    result=dict(tasks=list(group),versions={k:collect(records,group,k) for k in ('named','blind')},
                full_gap=float(np.mean(diffs(group))),
                wsp_common_gap=shared(group,('named','wsp'),('blind','wsp')),
                lr_common_gap=shared(group,('named','lr'),('blind','lr')),
                lr_same_train_gap=shared(group,('named','lr'),('named','lr_repaired')))
    if len(group)>1:
        vals=diffs(group)
        result['wins']=sum(x>0 for x in vals)
        result['drop_one']=[float(np.mean(np.delete(vals,i))) for i in range(len(vals))]
        result['wsp_minus_other_named']={}
        for arm in METHODS[1:]:
            d=[records[t]['named']['full']['wsp'][0]-records[t]['named']['full'][arm][0]
               for t in group]
            result['wsp_minus_other_named'][arm]=[float(np.mean(d)),sum(x>1.e-12 for x in d),
                                                 sum(x< -1.e-12 for x in d)]
    return result

def run():
    receipt=statistics_audit.receipt()
    pairs=data.audit()
    comparisons=statistics_audit.summary(receipt)
    records={}
    failures=defaultdict(list)
    times=defaultdict(list)
    rowcounts=[]
    for task in data.TARGET:
        frames=[data.rows(task,j) for j in range(2)]
        records[task]={}
        for j,label in enumerate(('named','blind')):
            rows=[]
            shared=[]
            for i in range(5):
                stat,err,point=replay(task,j,i,frames,receipt,times)
                rows.append(stat)
                shared.append(point)
                rowcounts.append(pairs['tasks'][task]['rows']-32)
                for key,val in err.items():
                    failures[key].append(float(val))
            records[task][label]=dict(full={k:average([s[k] for s in rows]) for k in METHODS},
                                      shared={k:float(np.mean([p[k] for p in shared])) for k in shared[0]})
        print(task,'reconstructed',file=sys.stderr,flush=True)
    blocks={'all':list(data.STUDY),'matched':[k for k in data.STUDY if all(pairs['tasks'][k]['same_order'])],
            'different':[k for k in data.STUDY if not all(pairs['tasks'][k]['same_order'])],'control':['fx_control']}
    aggregate={k:groups(records,g) for k,g in blocks.items()}
    wr=[r for key,r in receipt.items() if key[2]=='wsp']
    return dict(files={name:sha((data.HERE/name).read_bytes()) for name in SOURCES},
                source_manifest=pairs['sources'],pairing=sha((data.HERE/'pairing.json').read_bytes()),
                release=data.COMMIT,columns=METRICS,
                packages=dict(numpy=np.__version__,pandas=pd.__version__,scipy=scipy.__version__,
                              sklearn=sklearn.__version__,python=sys.version.split()[0]),
                counts=dict(replayed=len(rowcounts),test_rows=sum(rowcounts),
                            stored_records=len(receipt),tries=sum(r['tries'] for r in wr),
                            multi_try=sum(r['tries']>1 for r in wr),
                            earlier_chosen=sum(r['tries']>r['best_try'] for r in wr)),
                stored_comparisons=comparisons,
                checks={k:dict(n=len(v),mean=float(np.mean(v)),maximum=max(v),
                               above_1e_10=sum(z>1.e-10 for z in v)) for k,v in failures.items()},
                cpu_ms_median={k:float(np.median(v)) for k,v in times.items()},
                groups=aggregate,tasks=records)

if __name__=='__main__':
    data.chain()
    check(data.audit()==json.loads((data.HERE/'pairing.json').read_bytes()),'split audit')
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
