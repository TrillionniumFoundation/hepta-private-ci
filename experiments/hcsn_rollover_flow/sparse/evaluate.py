"""Equal physically packed event budgets; every parameter estimated on the prefix."""
import argparse
from pathlib import Path
import numpy as np
from scipy.special import logsumexp
from joint.frame import data,kernel,krr,PREFIX
from joint.study import reports,summarize,save
from joint.inference import comparisons
from sender.compare import readout
from sender.allocation import weights
from sender.feedback import feedback
from sender.codec import roundtrip
from .channel import settings,transmit,MODES,CENTER,DT,GAIN,flow
from .packet import T,D,BUDGETS

HERE=Path(__file__).resolve().parent
CORE=('hx','leak','dpcm')
PAIRS=tuple((f'{size}/{m}',f'{size}/{r}')for size in (48,75)
            for m,r in [('task/hx','plain/hx'),('task/hx','task/dpcm'),
                        ('task/hx','task/leak'),('task/hx','task/poly'),
                        ('task/hx','task/hx_delta'),('task/hx','cross/hx'),
                        ('task/hx','dense/hx'),('task/hx','dense/dpcm'),
                        ('task/hx_delta','task/leak_delta'),
                        ('address/hx','address/dpcm'),('address/hx','address/leak')])
THRESHOLDS=(('level/hx','level/leak'),('level/hx','level/dpcm'),
             ('level/hx','center/hx'),('level/hx','switch/hx'),
             ('level/hx','path/hx'),('switch/hx','switch/leak'),
             ('switch/hx','switch/dpcm'))


def save_results(out,key,pred,y,actor,pairs):
    rows,actors=reports('all',pred,y,actor)
    for row in rows:
        logits=4.*pred[row['model']]
        loss=(logsumexp(logits,axis=1)-np.sum((y+.25)*logits,axis=1))/np.log(2.)
        row['bits']=float(2.-loss.mean())
        who=np.unique(actor)
        for rec in actors:
            if rec['model']==row['model']:
                rec['bits']=float(2.-loss[actor==who[rec['actor']]].mean())
    save(out/(key+'summary.csv'),rows)
    save(out/(key+'actors.csv'),actors)
    save(out/(key+'paired.csv'),comparisons('all',summarize(pred,y,actor),pairs))


def level(x,train,k):
    pred={'raw':readout(x,train),'first':krr(kernel(x[:,0],len(train)),train,.5)}
    d=np.diff(x,axis=1)*k
    counts=[]
    for m in CORE:
        s=(DT*d)if m=='dpcm' else flow(d,m,GAIN)[0]
        level=s+CENTER<=0
        prev=np.pad(level[:,:-1],((0,0),(1,0),(0,0)))
        swap=level!=prev
        state=np.cumsum(swap.astype(int),axis=1)%2
        assert np.array_equal(state,level)
        for name,z in [('level',level),('center',s<=0),('switch',swap),('path',s)]:
            xnew=np.pad(z.astype(float),((0,0),(1,0),(0,0)))
            pred[name+'/'+m]=readout(xnew,train)
            if name!='path':
                packet=np.packbits(z.reshape(len(x),-1),axis=1)
                back=np.unpackbits(packet,axis=1,count=T*D).reshape(z.shape)
                assert packet.shape[1]==28 and np.array_equal(back,z)
                counts.append(dict(model=name+'/'+m,bytes=packet.shape[1],
                                   active_fraction=z[len(train):].mean()))
    return pred,counts


def lock(x,y,actor,out):
    k=.16/np.maximum(np.diff(x,axis=1).std((0,1)),1.)
    task=weights(x,y,actor)
    configs=[]; rows=[]
    for budget in BUDGETS:
        for m in MODES:
            w=settings(x,m,budget[1],k)
            configs.append((budget,m,w))
            for i in range(D):
                rows.append(dict(limit=budget[0],mode=m,channel=i,weight=task[i],width=w[i],scale=k[i]))
    save(out/'lock.csv',rows)
    return k,task,configs


def run(root,out,release):
    x,y,actor=data(root)
    n=PREFIX
    k,task,configs=lock(x[:n],y[:n],actor[:n],out)
    if not release:
        return
    pred={};records=[]
    for budget,m,w in configs:
        for method in ('plain','task','cross'):
            if method=='cross' and m not in CORE:
                continue
            pr=1. if method=='plain' else task
            z,mask,size,err=transmit(x,m,k,w,budget,pr,method=='cross')
            name=f'{size}/{method}/{m}'
            pred[name]=readout(z,y[:n])
            records.append(dict(model=name,bytes=size,check=err,limit=budget[0],
                                avg_events=mask[n:].sum(2).mean(),max_events=mask[n:].sum(2).max(),
                                audio_events=mask[n:,:,:10].sum(2).mean(),
                                empty=np.mean(mask[n:].sum(2)==0),
                                scaled_mse=np.mean(((z[n:,1:]-x[n:,1:])*k)**2)))
            if method=='task' and m in CORE:
                addr=np.pad(mask.astype(float),((0,0),(1,0),(0,0)))
                pred[f'{size}/address/{m}']=readout(addr,y[:n])
                b=1 if size==48 else 2
                ref=roundtrip(x,'innovation',b,n) if m=='dpcm' else feedback(x,m,b,n)
                assert ref[1]['bytes']==size
                pred[f'{size}/dense/{m}']=readout(ref[0],y[:n])
            print(name,(pred[name].argmax(1)==y[n:].argmax(1)).sum(),flush=True)
    save(out/'activity.csv',records)
    save_results(out,'',pred,y[n:],actor[n:],PAIRS)
    pred,counts=level(x,y[:n],k)
    save(out/'threshold_activity.csv',counts)
    save_results(out,'threshold_',pred,y[n:],actor[n:],THRESHOLDS)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--release',action='store_true')
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    run(args.root,args.output,args.release)
