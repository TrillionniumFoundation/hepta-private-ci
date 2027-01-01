"""Post-hoc model-set selection using per-fold validation probabilities only."""
from pathlib import Path
import hashlib,json,sys
import numpy as np

D=Path(sys.argv[1])
PLAN=D/'mix/DESIGN_ZH.md'
STUDY=D/'study'
FIRST=STUDY/'frozen.json'
EVAL=STUDY/'evaluation.json'
GRID=[.05,.1,.25,.5,1.,2.,4.]
GROUPS=[(arm,state) for arm in ['hcsn_full','gru','transformer','lif'] for state in ['initial','selected']]
NAMES=[a+'_'+b for a,b in GROUPS]
CAPS=[1,2,4,8]

def need(x,key):
    if not x:raise ValueError(key)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def save(p,v):
    with p.open('x')as f:json.dump(v,f,indent=1,sort_keys=True,allow_nan=False)
def input_ids():
    ids=dict(frozen=digest(FIRST),script=digest(Path(__file__)),design=digest(PLAN))
    need(ids['frozen']=='6ff4780a327d79ca376055f23a647b057c0d9942f980f9a5b6e15dd180e55fbe','source')
    return ids
def tags(i,j):
    a,state=GROUPS[j]
    return [f'{i}_{a}_seed{s}_{state}'for s in range(3)]
def lookup(i,source,heads):
    val=source['phase']=='fit'
    folder=STUDY/source['phase']
    coords=folder/f'fold{i}.npz'
    need(digest(coords)==source['folds'][i]['sample_sha'],'rows')
    with np.load(coords,allow_pickle=False)as a:
        y=a['y'][-2280:]
        g=a['g'][-2280:]
    who=((i+val)%4)*2+1
    need(np.unique(g).tolist()==[who,who+1] and np.array_equal(np.bincount(y),[120]*19),'split')
    probs=[]
    for group in range(8):
        seeds=[]
        for k in tags(i,group):
            decision=heads['rows'][k]['result']
            p=folder/(k+'.npz')
            need(digest(p)==source['rows'][k]['result']['archive'],'logits')
            with np.load(p,allow_pickle=False)as a:
                z=a['logits'][decision['best']]if val else a['logits']
            z=z/GRID[decision['temperature_index']]
            e=np.exp(z-z.max(1,keepdims=True))
            seeds.append(e/e.sum(1,keepdims=True))
        probs.append(np.mean(seeds,axis=0))
    probs=np.array(probs)
    need(probs.shape==(8,2280,19)and np.isfinite(probs).all(),'distribution')
    return y,g,probs
def group(mask):
    return [i for i in range(8)if mask>>i&1]
def predict(y,p,mask):
    q=p[group(mask)].mean(0)
    target=q[np.arange(len(y)),y]
    need(np.all(target>0),'strict positive targets')
    return q.argmax(1),-np.log(target)
def candidates(src):
    result=[]
    for i in range(4):
        y,g,p=lookup(i,src,src)
        rows=[]
        for mask in range(1,256):
            pred,nll=predict(y,p,mask)
            wins=pred==y
            hits=[int(wins[g==k].sum()) for k in np.unique(g)]
            rows.append(dict(mask=mask,count=mask.bit_count(),hits=sum(hits),worst=min(hits),
                             val_people=hits,ce=float(nll.mean())))
        selected={}
        for rule in ['mean','worst']:
            for count in CAPS:
                def rank(r):
                    top=[-r['worst']]if rule=='worst'else[]
                    return top+[-r['hits'],r['ce'],r['count'],r['mask']]
                selected[f'{rule}_{count}']=min([r for r in rows if r['count']<=count],key=rank)['mask']
        result.append(dict(fold=i,all=rows,selected=selected))
    return result

def evaluate(heads,doc,plan):
    masks={n:[1<<i]*4 for i,n in enumerate(NAMES)}
    for rule in plan[0]['selected']:
        masks[rule]=[r['selected'][rule]for r in plan]
    folds=[lookup(i,doc,heads)for i in range(4)]
    y,g=[np.concatenate([a[j]for a in folds])for j in range(2)]
    need(len(y)==9120 and np.unique(g,return_counts=True)[1].tolist()==[1140]*8,'population')
    metrics={}
    for key,picks in masks.items():
        results=[]
        calls=[]
        for i,mask in enumerate(picks):
            test_y,_,p=folds[i]
            results.append(predict(test_y,p,mask))
            which=[k for j in group(mask)for k in tags(i,j)]
            rows=doc['rows']
            costs={r['body']:r['feature_s']for name,r in rows.items()if name.startswith(f'{i}_')and not r['reused']}
            bodies=set(rows[k]['body']for k in which)
            calls.append(dict(logical=len(which),distinct=len(bodies),
                         historical_feature_s=sum(costs[k]for k in sorted(bodies)),
                         groups=[NAMES[j]for j in group(mask)]))
        pred,nll=[np.concatenate([z[j]for z in results])for j in range(2)]
        flags=pred==y
        per=[int(flags[g==k].sum())for k in range(1,9)]
        recall=[int(flags[y==k].sum())for k in range(19)]
        metrics[key]=dict(masks=picks,calls=calls,people=per,classes=recall,worst_person=min(per)/1140,
          worst_class=min(recall)/480,accuracy=float(flags.mean()),ce=float(nll.mean()),hits=int(flags.sum()),
          calls_total=sum(a['logical']for a in calls),unique_per_fold_sum=sum(a['distinct']for a in calls),
          historical_feature_s=sum(a['historical_feature_s']for a in calls))
    base=metrics['gru_initial']
    for k,v in metrics.items():
        delta=np.array(v['people'])-np.array(base['people'])
        need(delta.sum()==v['hits']-base['hits'],'delta')
        v.update(people_delta=delta.tolist(),omit_one_pp=((delta.sum()-delta)/7980*100).tolist(),
                 delta_pp=float(delta.sum()/9120*100))
    return metrics

def main(target):
    ids=input_ids()
    heads=read(FIRST)
    chosen=D/'mix/selected.json'
    if target=='select':
        frozen=dict(ids=ids,groups=NAMES,plan=candidates(heads))
        save(chosen,frozen)
        print([r['selected']for r in frozen['plan']])
    elif target=='report':
        pinned=read(chosen)
        need(pinned['ids']==ids and pinned['groups']==NAMES,'freeze')
        need(pinned['plan']==candidates(heads),'choices')
        need(digest(EVAL)=='b1d29f952e859c96449f907c1a6b5334996848b2e2a5e97590b1b43c5ef5ef06','test identity')
        data=read(EVAL)
        need(data['frozen']==ids['frozen'],'model identity')
        result=evaluate(heads,data,pinned['plan'])
        save(D/'mix/results.json',dict(ids=ids,decisions=digest(chosen),test=digest(EVAL),results=result))
        for k,r in result.items():
            print(k,r['hits'],round(r['accuracy'],4),round(r['ce'],5),min(r['people']),min(r['classes']),r['unique_per_fold_sum'],round(r['historical_feature_s'],3),r['masks'])
    else:raise ValueError('phase')
if __name__=='__main__':main(sys.argv[2])

