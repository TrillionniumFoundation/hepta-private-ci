"""Measure two previously identified readouts with matching CPU and archive inputs."""
from pathlib import Path
import sys,time,json,resource
import numpy as np
import torch
d=Path(sys.argv[1])
sys.path.insert(0,str(d))
import transfer as t
sys.path.insert(0,str(d/'mix'))
import subsets as m

def required(ok,k):
    if not ok:raise ValueError(k)
def metrics():
    u=resource.getrusage(resource.RUSAGE_SELF)
    return np.array([time.monotonic(),u.ru_utime,u.ru_stime])
def soft(z,temp):
    q=z/temp
    e=np.exp(q-q.max(1,keepdims=True))
    return e/e.sum(1,keepdims=True)
def consume(x,key,item,fit,test,part):
    h=fit['rows'][key]
    head=d/'study/fit'/(key+'.npz')
    before=metrics()
    model,body=t.representation(item)
    required(h['body']==body==test['rows'][key]['body'],'frozen body')
    hr=h['result']
    required(t.sha(head)==hr['archive'],'frozen head')
    with np.load(head,allow_pickle=False)as p:
        mean=p['mean'];sd=p['sigma'];w=p['coefs'][hr['best']]
    t0=metrics()
    with torch.inference_mode():
        f=t.forward_batches(model,x,features=True).numpy().copy()
    t1=metrics()
    z=(f.astype('float64')-mean)/sd
    logits=np.column_stack((z,np.ones(len(z))))@w
    probs=soft(logits,t.GRID[hr['temperature_index']])
    t2=metrics()
    part.append(dict(key=key,load=(t0-before).tolist(),encoder=(t1-t0).tolist(),readout=(t2-t1).tolist(),
       feature=t.digest(f.tobytes()),logits=t.digest(logits.tobytes()),probability=t.digest(probs.tobytes())))
    return probs
def run(name):
    torch.set_num_threads(2)
    selection=d/'mix/results.json'
    required(t.sha(selection)=='16d0c6b9df1eb8a8de8a6dd4db2979d88d460940e2d9899d87d8b7c06d83481e','choice')
    reference=t.read(selection)['results'][name]
    required(name in ['mean_8','gru_initial'],'method')
    fit=t.read(d/'study/frozen.json');test=t.read(d/'study/evaluation.json')
    required(t.sources()==fit['source']==test['source'],'code')
    required(t.sha(d/'study/frozen.json')==test['frozen']==m.input_ids()['frozen'],'checkpoints')
    required(t.sha(d/'study/evaluation.json')==t.read(selection)['test'],'test')
    plan=t.setup()
    required(plan==fit['plan']==test['plan'],'order')
    raw=t.preload()
    inputs=[t.fold(raw,i,'test')for i in range(4)]
    arms={a['key']:a for a in plan}
    results=[];part=[]
    start=metrics()
    for i,pick in enumerate(reference['masks']):
        x,y,g,_,_=inputs[i]
        group=[]
        for j in m.group(pick):
            seeds=[]
            for key in m.tags(i,j):
                seeds.append(consume(x,key,arms[key.split('_',1)[1]],fit,test,part))
            group.append(np.mean(seeds,axis=0))
        p=np.mean(group,axis=0)
        results.append((p.argmax(1),-np.log(p[np.arange(len(y)),y]),y,g))
    span=(metrics()-start).tolist()
    high=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    need=len(part)
    required(need==reference['calls_total']==reference['unique_per_fold_sum'],'calls')
    for record in part:
        key=record['key']
        orig=test['rows'][key]
        required(orig['feature_pin']==record['feature'],'exact features')
        archive=d/'study/test'/(key+'.npz')
        required(t.sha(archive)==orig['result']['archive'],'saved logits')
        with np.load(archive,allow_pickle=False)as z:
            required(t.digest(z['logits'].tobytes())==record['logits'],'exact scores')
    pred,cost,y,g=[np.concatenate([r[i]for r in results])for i in range(4)]
    correct=pred==y
    required(reference['people']==[int(correct[g==k].sum())for k in range(1,9)],'people')
    required(reference['classes']==[int(correct[y==k].sum())for k in range(19)],'classes')
    required(abs(reference['ce']-cost.mean())<1e-12,'loss')
    sums={k:np.sum([row[k]for row in part],axis=0).tolist()for k in ['encoder','load','readout']}
    return dict(method=name,span=span,components=sums,high_kib=high,body_calls=len(part),
        pins=part,elapsed_fields=['wall_s','user_s','system_s'],hits=int(correct.sum()),n=len(correct),
        predictions=t.digest(pred.tobytes()),host=t.profile('cpu'),script=t.sha(d/'mix/measure.py'))
if __name__=='__main__':
    result=run(sys.argv[3])
    t.emit(d/'mix/timing'/sys.argv[4],result)
    print(sys.argv[4],result['span'],result['high_kib'],result['hits'],flush=True)

