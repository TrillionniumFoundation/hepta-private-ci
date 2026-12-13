"""Grouped cross-fitting and exact innovation updates on out-of-actor scores."""
from pathlib import Path
import csv
import argparse
import itertools
import hashlib
import numpy as np
from .frame import MODES, PREFIX, data, make_views

HERE=Path(__file__).resolve().parent
FOLDS=(0,1,2,3)
PRIMARY=(
    ('hx/orth','hx/audio'),('hx/orth','hx/video'),('hx/orth','hx/convex'),
    ('hx/orth','stats/orth'),('hx/orth','poly/orth'),('hx/orth','leak/orth'),
    ('hx/orth','none/orth'),('hx/time0','hx/orth'),('hx/time0','hx/time6'),
    ('hx/time0','poly/time0'),('hx/orth','hx/audio_map'),
    ('hx/orth','hx/sum'),('hx/orth','no_call/orth'),('hx/orth','no_risk/orth'),
    ('hx/interaction','hx/orth'),('hx/interaction','poly/interaction'))
PEN=.003


def save(file,rows):
    with file.open('w',newline='') as f:
        wr=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        wr.writeheader()
        wr.writerows(rows)


def compose(pair):
    return '/'.join(pair)


def fit_map(s,y):
    """S is one cross-fitted score matrix per channel, stacked along columns."""
    u=np.column_stack(s)
    n=len(u)
    g=u.T@u/n+PEN*np.eye(u.shape[1])
    q=u.T@y/n
    w=np.linalg.solve(g,q)
    old=np.linalg.solve(g[:-4,:-4],q[:-4])
    cross=g[:-4,-4:]
    gain_basis=np.linalg.solve(g[:-4,:-4],cross)
    h=g[-4:,-4:]-cross.T@gain_basis
    b=q[-4:]-cross.T@old
    a=np.linalg.solve(h,b)
    assert np.allclose(w,np.vstack((old-gain_basis@a,a)),rtol=0.,atol=1e-11)
    objective=lambda x,t: np.sum((x@t-y)**2)/n + PEN*np.sum(t*t)
    gain=np.sum(a*b)
    assert abs(objective(u[:,:-4],old)-objective(u,w)-gain)<1e-12
    return w,gain


def methods(oof,y):
    models={}
    locks=[]
    def lock(mode,arm,keys,w,gain='',fraction=''):
        k=mode,arm
        models[k]=([(mode,t) for t in keys],w)
        row=dict(model=compose(k),inputs='+'.join(keys),coefficients=w.size,
                 last_block_gain=gain,audio_fraction=fraction,
                 digest=hashlib.sha256(w.astype('<f8').tobytes()).hexdigest())
        locks.append(row)
    for mode in ('stats',*MODES):
        a,v=oof[mode,'a'],oof[mode,'v']
        for key,name in (('a','audio'),('v','video'),('sum','sum')):
            lock(mode,name,[key],np.eye(4))
        d=a-v
        z=float(np.clip(np.sum(d*(y-v))/np.sum(d*d),0.,1.))
        lock(mode,'convex',['a','v'],np.vstack([z*np.eye(4),(1-z)*np.eye(4)]),fraction=z)
        arms=[('orth',['a','v']),('interaction',['a','v','tensor'])]
        if mode!='stats':
            arms.extend([('time'+str(j),['a','v','gap'+str(j)])for j in (0,3,6,9)])
        for name,keys in arms:
            w,gain=fit_map([oof[mode,k]for k in keys],y)
            lock(mode,name,keys,w,gain)
            if name=='orth':
                lock(mode,'audio_map',['a'],np.linalg.solve(a.T@a/len(y)+PEN*np.eye(4),a.T@y/len(y)))
    return models,locks


def predict(models,views):
    return {compose(k):np.column_stack([views[s] for s in keys])@w
            for k,(keys,w) in models.items()}


def nested(x,y,who,fit_method=methods):
    split=np.random.default_rng(915613).permutation(64)%len(FOLDS)
    folds=split[who]
    assert np.array_equal(np.bincount(split),np.repeat(16,4))
    # Pair exclusions are reusable in either order, as training actors are identical.
    scores={}
    for count in (2,1):
        for hide in itertools.combinations(FOLDS,count):
            mask=np.isin(folds,hide)
            order=np.r_[np.where(~mask)[0],np.where(mask)[0]]
            assert set(who[~mask]).isdisjoint(set(who[mask]))
            out=make_views(x[order],y[~mask])
            lookup={}
            for k,v in out.items():
                full=np.full_like(y,np.nan)
                full[mask]=v
                lookup[k]=full
            scores[hide]=lookup
            print("excluded dev folds",hide,flush=True)
    prediction={}
    locks=[]
    for outer in [*FOLDS,None]:
        fit=np.ones(len(folds),bool) if outer is None else folds!=outer
        inner={}
        for i in FOLDS:
            if i==outer:
                continue
            hide=(i,) if outer is None else tuple(sorted((i,outer)))
            m=folds==i
            for k,v in scores[hide].items():
                if k not in inner:
                    inner[k]=np.full_like(y,np.nan)
                inner[k][m]=v[m]
        tr={k:t[fit]for k,t in inner.items()}
        assert all(np.isfinite(t).all()for t in tr.values())
        models,meta=fit_method(tr,y[fit])
        for r in meta:
            locks.append(dict(role='lock' if outer is None else 'outer'+str(outer),**r))
        if outer is None:
            return prediction,locks,models
        s=predict(models,{k:v[~fit] for k,v in scores[(outer,)].items()})
        for k,v in s.items():
            if k not in prediction:
                prediction[k]=np.full_like(y,np.nan)
            prediction[k][~fit]=v
    raise RuntimeError


def summarize(pred,y,who):
    result={}
    actors=np.unique(who)
    for model,z in pred.items():
        assert np.isfinite(z).all()
        hit=(z.argmax(1)==y.argmax(1))
        loss=np.sum((z-y)**2,axis=1)
        result[model]=np.array([[hit[who==a].mean(),loss[who==a].mean()]for a in actors])
    return result


def reports(tag,pred,y,actor):
    v=summarize(pred,y,actor)
    rows=[];people=[]
    for k,r in v.items():
        rows.append(dict(split=tag,model=k,actors=len(r),n=len(y),accuracy=r[:,0].mean(),risk=r[:,1].mean()))
        for u,(acc,risk) in enumerate(r):
            people.append(dict(split=tag,model=k,actor=u,accuracy=acc,risk=risk))
    return rows,people


def run(root,out,release=False):
    x,y,actor=data(root)
    d=PREFIX
    train,locks,models=nested(x[:d],y[:d],actor[:d])
    rows,people=reports("development",train,y[:d],actor[:d])
    save(out/"lock.csv",locks)
    save(out/"summary.csv",rows)
    if not release:
        for r in rows:
            print(r["model"],round(r["accuracy"],4),round(r["risk"],4))
        return
    from .inference import comparisons, shuffle
    views=make_views(x,y[:d])
    z=predict(models,views)
    tests=[]
    for name,sl in [('all',slice(None)),('familiar',slice(324)),('new',slice(324,None))]:
        yt,who=y[d:][sl],actor[d:][sl]
        res={k:v[sl] for k,v in z.items()}
        r,p=reports(name,res,yt,who)
        rows+=r
        people+=p
        tests+=comparisons(name,summarize(res,yt,who),PRIMARY)
    save(out/'summary.csv',rows)
    for tag in ('all','familiar','new'):
        save(out/('actors_'+tag+'.csv'),[r for r in people if r['split']==tag])
    for part in range(2):
        save(out/f'actors_development_{part}.csv',
             [r for r in people if r['split']=='development' and r['actor']//32==part])
    save(out/'paired.csv',tests)
    save(out/'shuffle.csv',shuffle(models,views,y[d:],actor[d:]))
    print("Completed all locked arms",len(rows))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('--output',type=Path,default=HERE)
    parser.add_argument('--release',action='store_true')
    opts=parser.parse_args()
    opts.output.mkdir(exist_ok=True,parents=True)
    run(opts.root,opts.output,opts.release)
