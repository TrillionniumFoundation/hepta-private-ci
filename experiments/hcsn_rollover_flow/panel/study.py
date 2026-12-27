"""Four outer actor folds on development only. Never estimate from historical holdout rows."""
from pathlib import Path
import argparse
import numpy as np
from joint.frame import data,PREFIX,kernel,krr,shape
from joint.study import save,reports,summarize
from joint.check import read
from sender.compare import readout
from sparse.channel import settings,transmit
from sparse.packet import BUDGETS,D
from smoothing.counter import cumulative
from smoothing.study import MODES,VARIANTS
from softgate.relax import TAU,TQ,run
from softgate.study import SEEDS

HERE=Path(__file__).resolve().parent
TEMPS=('gate','joint')
FOLDS=(0,1,2,3)
SPLIT_SEED=915613


def load_dev(root):
    x,y,who=data(root)
    x,y,who=x[:PREFIX],y[:PREFIX],who[:PREFIX]
    fold=(np.random.default_rng(SPLIT_SEED).permutation(64)%4)[who]
    assert all(len(np.unique(who[fold==j]))==16 for j in FOLDS)
    return x,y,who,fold


def channel_weights(x,y,fold):
    loss=np.empty((len(x),D))
    for i in range(D):
        z=shape(x[:,:,i:i+1])
        for f in np.unique(fold):
            hide=fold==f
            order=np.r_[np.where(~hide)[0],np.where(hide)[0]]
            score=krr(kernel(z[order],np.sum(~hide)),y[~hide],1.)
            loss[hide,i]=np.sum((score-y[hide])**2,axis=1)
    wt=.01+np.maximum(.75-loss.mean(0),0.)
    return wt/wt.mean()


def fit(X,w,b,m,omega,seed,v):
    tg,tq=VARIANTS[v]
    rng=np.random.default_rng(seed)
    theta=np.zeros((3,D));first=0.;second=0.
    for j in range(1,49):
        batch=X[rng.integers(len(X),size=48)]
        grad=run(batch,m,theta,w,b,omega,grad=True,tau=tg*TAU,temp=tq*TQ)[1]
        first=.9*first+.1*grad
        second=.999*second+.001*grad**2
        theta-=.035*(first/(1-.9**j))/(np.sqrt(second/(1.-.999**j))+1e-8)
        theta=np.clip(theta,-.5,.5)
    return theta


def train(x,y,fold,outer,out):
    assert outer not in fold and len(np.unique(fold))==3
    k=.16/np.maximum(np.diff(x,axis=1).std((0,1)),1.)
    X=(x[:,1:]-x[:,:1])*k
    omega=channel_weights(x,y,fold)
    archive=[]
    for b in BUDGETS:
        for m in MODES:
            w=settings(x,m,b[1],k)
            for v in TEMPS:
                params=np.mean([fit(X,w,b,m,omega,seed,v)for seed in SEEDS],axis=0)
                archive.append(dict(fold=outer,mode=m,temp=v,limit=b[0],n=len(x),
                                **{f'{key}{j:02}':val for key,a in
                                zip(('priority','width','scale','omega','base','k'),[*params,omega,w,k])
                                for j,val in enumerate(a)}))
            print('locked',outer,b[0],m,flush=True)
    save(out/f'lock{outer}.csv',archive)


def score(x,y,who,fold,out):
    all_pred={};per_fold=[];traffic=[];choices=[]
    for outer in FOLDS:
        hide=fold==outer
        n=np.sum(~hide)
        assert set(who[hide]).isdisjoint(set(who[~hide]))
        order=np.r_[np.where(~hide)[0],np.where(hide)[0]]
        z=x[order]
        ft=y[~hide]
        preds={'raw':readout(z,ft)}
        rows=read(out/f'lock{outer}.csv')
        assert len(rows)==12
        for row in rows:
            b=next(b for b in BUDGETS if b[0]==int(row['limit']))
            size=20+(11*b[2]+7)//8
            m,v=row['mode'],row['temp']
            theta,t,q,w,k=np.array([[float(row[f'{key}{i:02}'])for i in range(D)]
                           for key in ('priority','width','scale','base','k')])
            assert int(row['fold'])==outer and int(row['n'])==n
            if m=='dpcm':
                assert not q.any()
                decoded,mask,_=cumulative(z,k,w*np.exp(t),b,np.exp(theta))
            else:
                decoded,mask,num,err=transmit(z,m,k*np.exp(q),w*np.exp(t+q),b,np.exp(theta-2*q))
                assert num==size and err<1e-10
            name=f'{size}/{m}/{v}'
            preds[name]=readout(decoded,ft)
            traffic.append(dict(fold=outer,model=name,events=mask[n:].sum(2).mean(),
                                audio=mask[n:,:,:10].sum(2).mean(),limit=b[0],bytes=size))
        hold=y[hide]
        raw=preds['raw'].argmax(1)
        target=hold.argmax(1)
        for name,block in preds.items():
            value=all_pred.setdefault(name,np.full_like(y,np.nan))
            assert np.isnan(value[hide]).all()
            value[hide]=block
            p=block.argmax(1)
            choices.append(dict(fold=outer,model=name,n=len(target),correct=np.sum(p==target),
                                change=np.sum(p!=raw),fixed=np.sum((raw!=target)&(p==target)),
                                lost=np.sum((raw==target)&(p!=target))))
        per_fold.extend(reports(str(outer),preds,hold,who[hide])[0])
    assert all(np.isfinite(a).all() for a in all_pred.values())
    summary,actors=reports('development',all_pred,y,who)
    for r in actors:
        a=r['actor']
        r['fold']=int(fold[who==a][0])
        r['clips']=int((who==a).sum())
    save(out/'summary.csv',summary)
    save(out/'actors.csv',actors)
    save(out/'folds.csv',per_fold)
    save(out/'decisions.csv',choices)
    save(out/'activity.csv',traffic)
    save(out/'differences.csv',differences(all_pred,y,who,fold))


def differences(pred,y,who,fold):
    blocks=summarize(pred,y,who)
    ids=np.array([fold[who==j][0]for j in np.unique(who)])
    rows=[]
    for size in (48,75):
        for temp in TEMPS:
            for ref in ('raw','dpcm','leak'):
                key=f'{size}/hx/{temp}'
                other=ref if ref=='raw' else f'{size}/{ref}/{temp}'
                diff=(blocks[key]-blocks[other])*np.array([100,-1])
                for k,name in enumerate(('accuracy_pp','risk_reduction')):
                    v=diff[:,k]
                    rows.append(dict(model=key,reference=other,outcome=name,
                                 delta=v.mean(),wins=np.sum(v>1e-10),ties=np.sum(abs(v)<=1e-10),
                                 losses=np.sum(v< -1e-10),**{f'fold{f}':v[ids==f].mean() for f in FOLDS}))
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--replay',action='store_true')
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    x,y,a,f=load_dev(args.root)
    if not args.replay:
        for j in FOLDS:
            use=f!=j
            train(x[use],y[use],f[use],j,args.output)
    score(x,y,a,f,args.output)
