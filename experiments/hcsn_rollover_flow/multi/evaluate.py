"""Paired missing-modality and late fusion tests on the frozen CREMA-D summaries."""
from flow.paired import load, SEEDS, risk
from flow.kernel import write, forward, readout, ridge
import argparse
import csv
from pathlib import Path
import time
import numpy as np

MODES=('hx','poly','leak','linear')
INPUTS=('both','audio','video')
ARMS=('clean','masked','experts','motion')
DUAL = ('experts','motion')
PENS=(.00003,.0003,.003,.03)
ROOT=Path(__file__).resolve().parent


def views(x):
    # R9/direct/prelim.py: ten acoustic channels, then ten visual channels.
    a=x.copy()
    a[:,:,10:]=0.
    v=x.copy()
    v[:,:,:10]=0.
    return {'both':x,'audio':a,'video':v}


def motion(v,scale):
    d=np.zeros_like(v)
    d[:,1:,10:]=np.diff(v[:,:,10:],axis=1)/scale
    return np.clip(d,-5.,5.)


def features(model,x):
    mode,w=model
    if mode=='linear':
        return readout(x,'stats')
    return forward(x,w,mode,1.5,'stats')[1][1]


def fit(x,y,v,t,mode,seed):
    w=[None] if mode=='linear' else write(x,y,mode,1.5,'stats',seed,lam=.0003)
    model=(mode,w)
    a,b=features(model,x),features(model,v)
    heads=[ridge(a,y,p) for p in PENS]
    val=[risk(b@r,t)for r in heads]
    i=int(np.argmin(val))
    w[-1]=heads[i]
    return model,b@w[-1],PENS[i],sum(r.size for r in w)


def develop(x,y,n,mode,seed):
    data,labels=views(x[:n]),y[:n]
    valid,target=views(x[n:]),y[n:]
    output={}
    for arm in ARMS:
        start=time.perf_counter()
        models={};alpha=0.;pen2=0.
        if arm in DUAL:
            audio,p,pen,size=fit(data['audio'],labels,valid['audio'],target,mode,seed)
            tr,va=data['video'],valid['video']
            if arm=='motion':
                scale=np.maximum(np.diff(tr[:,:,10:],axis=1).std((0,1)),1.e-5)
                tr,va=motion(tr,scale),motion(va,scale)
            video,q,pen2,sz=fit(tr,labels,va,target,mode,seed)
            resid=p-q
            alpha=float(np.clip(np.sum((target-q)*resid)/max(np.sum(resid**2),1.e-12),0.,1.))
            size+=sz
            models={'audio':audio,'video':video}
            if arm=='motion': models['scale']=scale
            val=risk(alpha*p+(1-alpha)*q,target)
        else:
            if arm=='masked':
                data_x=np.concatenate([data[k] for k in INPUTS])
                data_y=np.tile(labels,(3,1))
                vx=np.concatenate([valid[k] for k in INPUTS])
                vy=np.tile(target,(3,1))
            else:
                data_x,data_y,vx,vy=data['both'],labels,valid['both'],target
            model,p,pen,size=fit(data_x,data_y,vx,vy,mode,seed)
            models={'shared':model}
            val=risk(p,vy)
        row=dict(mode=mode,seed=seed,training=arm,parameters=size+int(arm in DUAL),
                 validation_mse=val,ridge=pen,second_ridge=pen2,
                 audio_share=alpha if arm in DUAL else '',fit_s=time.perf_counter()-start)
        output[arm]=(row,models,alpha)
    return output


def evaluate(saved,x,y):
    test=views(x)
    labels=y.argmax(1)
    hits={};rows=[]
    for (mode,seed,arm),(meta,models,alpha) in saved.items():
        if arm in DUAL:
            z=dict(test)
            if arm=='motion': z['video']=motion(z['video'],models['scale'])
            pred={k:features(models[k],z[k])@models[k][1][-1] for k in ('audio','video')}
            pred['both']=alpha*pred['audio']+(1-alpha)*pred['video']
        else:
            m=models['shared']
            pred={k:features(m,v)@m[1][-1] for k,v in test.items()}
        for inp in INPUTS:
            z=pred[inp]
            hit=(z.argmax(1)==labels).astype(float)
            hits.setdefault((mode,arm,inp),[]).append(hit)
            rows.append(dict(mode=mode,seed=seed,training=arm,available=inp,
                             accuracy=hit.mean(),mse=risk(z,y),familiar=hit[:324].mean(),
                             novel=hit[324:].mean()))
    # First average repeated fits of the same example; no voting.
    return {k:np.mean(v,axis=0) for k,v in hits.items()},rows


def report(hits,actor):
    by_actor={}
    rows=[]
    for key,h in hits.items():
        mode,arm,inp=key
        by_actor[key]=np.array([h[actor==a].mean()for a in np.unique(actor)])
        assert len(by_actor[key])==27
        assert np.isclose(h.mean(),by_actor[key].mean())
        rows.append(dict(mode=mode,training=arm,available=inp,accuracy=h.mean(),
                         familiar=h[:324].mean(),novel=h[324:].mean()))
    ix=np.random.default_rng(20186).integers(0,27,size=(20000,27))
    paired=[]
    def compare(a,b,kind):
        da=by_actor[a]-by_actor[b]
        diff=100*da
        lo,hi=np.quantile(diff[ix].mean(1),[.025,.975])
        paired.append(dict(kind=kind,model_a='/'.join(a),model_b='/'.join(b),
                           delta_pp=diff.mean(),low=lo,high=hi,
                           wins=(diff>1.e-8).sum(),ties=(abs(diff)<=1.e-8).sum(),
                           losses=(diff< -1.e-8).sum()))
    for mode in MODES:
        for arm in ARMS:
            for inp in ('audio','video'):
                compare((mode,arm,'both'),(mode,arm,inp),'fusion')
        for inp in INPUTS:
            compare((mode,'motion',inp),(mode,'experts',inp),'motion')
            for arm in ('masked','experts','motion'):
                compare((mode,arm,inp),(mode,'clean',inp),'robustness')
    for arm in ARMS:
        for inp in INPUTS:
            for ref in MODES[1:]:
                compare(('hx',arm,inp),(ref,arm,inp),'kernel')
    return rows,paired


def save(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def run(root,out):
    x,y,actor,n,t=load(root,'av',13)
    assert (n,t,len(x))==(575,767,1307)
    saved={}
    for seed in SEEDS:
        for mode in MODES:
            if mode=='linear' and seed!=SEEDS[0]:
                continue
            for arm,value in develop(x[:t],y[:t],n,mode,seed).items():
                saved[mode,seed,arm]=value
            print(seed,mode,flush=True)
    save(out/'lock.csv',[v[0]for v in saved.values()])
    hits,trials=evaluate(saved,x[t:],y[t:])
    report_rows,pairs=report(hits,actor[t:])
    save(out/'trials.csv',trials)
    save(out/'summary.csv',report_rows)
    save(out/'paired.csv',pairs)
    actor_rows=[dict(mode=key[0],training=key[1],available=key[2],actor=i,
                     mean_hits=float(h[actor[t:]==i].sum()))
                for key,h in hits.items() for i in np.unique(actor[t:])]
    save(out/'actors.csv',actor_rows)
    for r in report_rows:
        print(r['mode'],r['training'],r['available'],round(r['accuracy'],4))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('root',type=Path)
    ap.add_argument('--output',type=Path,default=ROOT)
    args=ap.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    run(args.root,args.output)
