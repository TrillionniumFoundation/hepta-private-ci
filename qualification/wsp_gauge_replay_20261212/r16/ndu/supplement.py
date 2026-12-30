"""Forecast additional disjoint hours. Phase 1 only imports the frozen readouts and input fields."""
from reference import *
from score import sealed
from strata import description
from dual_runs import forecast
from argparse import ArgumentParser
NEW='BCF'
def extract(k,doc):
    d={s:doc[k+'_'+s]for s in ('t','ix','cost','age','z','code','post')}
    x=B(key=k,time=d['t'],ix=d['ix'].astype(int),**{s:d[s]for s in d if s not in ('t','ix')})
    x.mark=x.time[x.ix];x.anchor=x.mark-x.age;x.h=x.time[::4]//DAY;x.days=np.unique(x.h)
    x.n=len(x.ix);x.hr=len(x.h);x.j=x.ix%4
    m=doc[k+'_fresh']
    assert m.shape==x.time.shape and m.dtype==bool and np.all(m.reshape(-1,4)==m[::4,None])
    x.fresh=m[::4]
    assert x.z.shape==(x.n,7) and x.post.shape==(x.n,3)
    assert np.all(np.diff(x.ix)>0)and np.all(np.diff(x.time.reshape(-1,4),axis=1)==CLOCK)
    assert x.age.min()>=0 and x.age.max()<=5000 and (x.time.reshape(-1,4)//DAY==x.h[:,None]).all()
    assert np.isfinite(np.c_[x.post,x.z,x.age,x.cost,x.code]).all()
    assert x.cost.min()>=0 and np.isin(x.code,[0,1,2,3]).all()
    key=next((z for z in [k+'_due_mid',k.lower()+'_due_mid',k+'_mid']if z in doc),None)
    assert key is not None
    mid=doc[key]
    if mid.shape==x.time.shape:mid=mid[x.ix]
    assert mid.shape==(x.n,) and np.all(mid==np.rint(mid)) and mid.min()>=1
    ticks=x.cost*mid/20000.
    assert np.max(abs(ticks-np.rint(ticks)))<1.e-5 and ((mid-np.rint(ticks))%2==0).all()
    return encode(x,parent(),mid)
def freeze_new(file):
    s=sealed();w=restored();L=library(parent())
    doc=np.load(file,allow_pickle=False)
    f={};allf={};summary={}
    prior=set().union(*[set(read(k).time//3600000)for k in ALL])
    seen=set()
    for k in NEW:
        x=extract(k,doc);hours=set(x.time//3600000)
        assert not hours&prior and not hours&seen;seen.update(hours)
        if k=='F':assert x.mark.min()>read('T').mark.max()+311000
        t=tables(x,w);a=walk(x,t);assert np.array_equal(a,execute(x,t))
        for j,n in enumerate(s['weight_arms']):
            assert np.array_equal(t[j],evaluate(x,w[n])[0])
        f[k+'_table']=t;f[k+'_acts']=a;allf[k]=batch(x,L)
        summary[k]=dict(hours=x.hr,dates=len(x.days),observed=x.n,strata=description(x),depth=np.bincount(x.depth,minlength=9),
                        begin=int(x.time.min()),end=int(x.time.max()),nominal_trades=abs(a[s['arms'].index(s['primary'])]).sum())
    np.savez_compressed(O/'new_frozen.npz',**f);np.savez_compressed(O/'new_family.npz',**allf)
    dual_digest=forecast(NEW,lambda k:extract(k,doc),'new_dual_')
    q=dict(dual=dual_digest,dual_method=sha(D/'dual_runs.py'),dual_fit=sha(O/'dual_seal.json'),effects=sha(D/'effects.py'),panels=summary,parent_seal=sha(O/'seal.json'),inputs=sha(file),compiler=sha(Path(__file__)),
           reference=sha(D/'reference.py'),score=sha(D/'score.py'),strata=sha(D/'strata.py'),settler=sha(D/'settle_new.py'),split=sha(D/'split_extension.py'),primary=s['primary'],arms=s['arms'],
           predictions={k:sha(O/k)for k in ('new_frozen.npz','new_family.npz')})
    js('new_seal.json',q);print('sealed',sha(O/'new_seal.json'),summary)
if __name__=='__main__':
    parser=ArgumentParser();parser.add_argument('file',type=Path)
    freeze_new(parser.parse_args().file)
