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
sys.path.insert(0,str(d.parent/'signal197'))
from least import descriptors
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
    part=[]
    start=metrics()
    route=name=='mean_8'
    if route:
        folder=d.parent/'release203'
        payload=(folder/'v2.bin').read_bytes()
        if t.digest(payload)!='7836a31734dabef746d43d8641b0fb025f4456aefdfbb74d8a8b3a8681862c42':
            raise ValueError('release')
        manifest=t.read(folder/'v2.bin.json')
    records=[]
    for i,pick in enumerate(reference['masks']):
        x,y,g,_,_=inputs[i]
        use=(np.arange(len(y))%4==0) if route else np.zeros(len(y),dtype=bool)
        pred=np.full(len(y),-1,dtype='<i8')
        cost=0.
        if use.any():
            before=metrics()
            member=manifest['frames'][i]
            j=member['offset']
            blob=payload[j:j+member['bytes']]
            required(t.digest(blob)==member['sha256'],'member')
            _,_,mu,sd,w,bias=np.split(np.frombuffer(blob,dtype='<f8',offset=16),np.cumsum([9,9,144,144,144*19]))
            scores=(descriptors(x.numpy()[use])-mu)/sd@w.reshape(144,19)+bias
            pred[use]=scores.argmax(1)
            cost=float(metrics()[0]-before[0])
        keep=torch.from_numpy(~use)
        live=x[keep]
        group=[]
        for j in m.group(pick):
            seeds=[]
            for key in m.tags(i,j):
                seeds.append(consume(live,key,arms[key.split('_',1)[1]],fit,test,part))
            group.append(np.mean(seeds,axis=0))
        pred[~use]=np.mean(group,axis=0).argmax(1)
        records.append((x,y,g,pred,use,cost))
        print(name,i,len(live),int(np.sum(pred==y)),flush=True)
    span=(metrics()-start).tolist()
    summary=[]
    for i,(x,y,g,pred,use,cost)in enumerate(records):
        correct=(pred==y)
        summary.append(dict(fold=i,inputs=t.digest(x.numpy().tobytes()),predictions=t.digest(pred.tobytes()),
           hits=int(correct.sum()),n=len(y),s=int(use.sum()),feature_wall=cost,
           by_subject=[int(correct[g==n].sum())for n in sorted(set(g))],
           by_class=[int(correct[y==k].sum())for k in range(19)]))
    return dict(arm='routed'if route else 'baseline',span=span,calls=len(part),records=summary,
       body_rows=sum(len(y[~use])*3*int(mask).bit_count()for mask,(_,y,g,pred,use,cost)in zip(reference['masks'],records)),
       hits=sum(v['hits']for v in summary),rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
       script=t.sha(Path(sys.argv[3])/'active.py'))

if __name__=='__main__':
    code='mean_8' if sys.argv[4]in ['1','2']else'gru_initial'
    data=run(code)
    t.emit(Path(sys.argv[3])/(sys.argv[4]+'.json'),data)
    print('done',data['arm'],data['span'],data['hits'],flush=True)
