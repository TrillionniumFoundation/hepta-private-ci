"""Record-only replay, centered-logit counterexample and independent group check."""
from .head import Data, np, TOL, REF, audit
from .study import HERE, LAMBDAS, continuous, save
from pathlib import Path
import argparse
import csv


def sanity():
    x=np.diag([1.,.1])
    lam=.001
    d=Data(x,np.eye(2),np.array([.5,.5]))
    direct,_,f=d.write(lam)
    scale,_,g=d.write(lam,True)
    optimum,_,h=d.bp(lam,1e-12)
    for w,rec in ((direct,f),(scale,g),(optimum,h)):
        audit(d,w,lam,rec)
    assert f[0]>g[0]>h[0]+TOL
    np.testing.assert_allclose(np.abs(x@direct).sum(1),2*x.diagonal()**2/(x.diagonal()**2+4*lam))
    m=np.abs(x@optimum).sum(1)
    np.testing.assert_allclose(m*(1+np.exp(m)),x.diagonal()**2/lam,rtol=5.e-6)
    print('binary objectives',f[0],g[0],h[0],'margins',m)
    direction=np.array([[.2,-.7],[.8,.6]])
    eps=1.e-5
    num=(d.eval(direct+eps*direction,lam)[0]-d.eval(direct-eps*direction,lam)[0])/(2*eps)
    assert abs(num-(direction*f[1]).sum())<1e-9
    # Deliberately mixed classes, a pure group and unequal masses.
    groups=np.array([0,0,1,1,1,2,2,2,2])
    y=np.eye(3)[[0,2,1,1,1,0,1,2,2]]
    u=np.eye(3)[groups]
    counts=u.T@y
    count=counts.sum(1)
    flat=Data(u,y,np.full(len(y),1/len(y)))
    block=Data(None,counts/count[:,None],count/len(y))
    for lam in LAMBDAS:
        w,_,rec=block.group(lam)
        assert flat.eval(w,lam)[2]<1e-16
        audit(flat,w,lam,rec)
        _,_,b=flat.bp(lam,REF)
        assert abs(b[0]-rec[0])<REF+1e-11
    basis=(np.array([[-1.],[1.]]),.5)
    f=continuous(np.array([[-1.],[0.],[1.]]),basis)
    np.testing.assert_allclose(f,[[1.,0.],[.5,.5],[0.,1.]])


def read(path):
    with path.open() as f:
        return [{k:v if k in ('task','features','method','selection') else float(v)
                 for k,v in row.items()} for row in csv.DictReader(f)]


def split(rows,*keys):
    groups={}
    for r in rows:
        groups.setdefault(tuple(r[k] for k in keys),[]).append(r)
    return groups


def summarize(out):
    valid,test=read(out/'validation.csv'),read(out/'test.csv')
    a=['task','seed','features']
    by=split(test,*a,'method','lam')
    assert len(valid)==365 and len(by)==len(test)
    assert sum(int(r['matched'] or r['own']) for r in valid)==len(test)
    for (_,_,kind),runs in split(valid,*a).items():
        init='write' if kind=='hx' else 'group'
        for _,batch in split(runs,'method').items():
            assert tuple(r['lam'] for r in batch)==LAMBDAS
            best=min(batch,key=lambda r:r['val_ce'])
            assert [r for r in batch if r['own']]==[best]
        for _,batch in split(runs,'lam').items():
            common=next(r for r in batch if r['method']==init)['own']
            ref=next(r for r in batch if r['method']=='tight')
            assert len({(r['feature_ms'],r['width'],r['seam']) for r in batch})==1
            for r in batch:
                assert r['matched']==common
                assert r['audit_abs']<=1e-10*(1+r['own_gap'])
                assert abs(r['excess_lo']-max(0.,r['objective']-ref['objective']))<1e-11
                assert r['excess_lo']-1e-11 <= r['excess_hi'] <= r['own_gap']+1e-11
                if r['method'] in ('group','tight'):
                    assert r['own_gap']<=REF
                if r['method']=='bp':
                    assert r['own_gap']<=TOL
                if r['matched'] or r['own']:
                    item,=by[tuple(r[k] for k in (*a,'method','lam'))]
                    assert all(item[k]==v for k,v in r.items())
                    budget=r['feature_ms']+sum(b['fit_val_ms'] for b in runs if b['method']==r['method'])
                    assert abs(budget-item['full_grid_ms'])<1e-9
    residual=read(out/'residual.csv')
    assert len(residual)==70
    index=split(valid,'task','seed','method','lam')
    for r in residual:
        v,=index[r['task'],r['seed'],r['method'],r['lam']]
        assert r['selected']==v['own']
        assert abs(r['residual_hi']-v['own_gap'])<1e-7
        assert 0<=r['residual_lo']<=min(v['excess_hi'],r['residual_hi'])+1e-10
        assert (r['residual_lo']>TOL) == (v['excess_lo']>TOL)
        assert (r['residual_hi']<=TOL) == (r['lam']==.1)
        if r['selected']:
            assert r['residual_lo']>TOL
    rows=[]
    for selection in ('matched','own'):
        chosen=[r for r in test if r[selection]]
        for (task,kind,method),bs in split(chosen,'task','features','method').items():
            row=dict(selection=selection,task=task,features=kind,method=method,
                     runs=len(bs),certified=sum(r['own_gap']<=TOL for r in bs),
                     failed=sum(r['excess_lo']>TOL for r in bs))
            for k in ('excess_lo','excess_hi','own_gap','test_ce','test_acc','test_macro',
                      'feature_ms','fit_val_ms','full_grid_ms'):
                row[k]=float(np.mean([r[k] for r in bs]))
            rows.append(row)
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=HERE)
    p.add_argument('--write',action='store_true')
    a=p.parse_args()
    sanity()
    rows=summarize(a.out)
    if a.write:
        save(a.out/'summary.csv',rows)
    else:
        assert rows==read(a.out/'summary.csv')
    print('checked',len(rows))
