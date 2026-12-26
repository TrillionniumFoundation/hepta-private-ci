"""Check the committed synthetic reports using just Python 3.10+."""
import json
import math
from pathlib import Path

BASE=Path(__file__).resolve().parent


def values(name):
    return json.loads((BASE/(name+'.json')).read_bytes())


def close(x,y,tol=1e-10):
    assert abs(x-y)<tol,(x,y)


def compare(stats,truth):
    z=0.
    for m,e,t in zip(stats['mean'],stats['se'],truth,strict=True):
        assert math.isfinite(m) and math.isfinite(e) and e>=0
        if e==0:
            assert m==t
        z=max(z,abs(m-t)/max(1e-15,e))
    close(z,stats['max_z'])
    assert z<6
    return z


def quadrature(report,row):
    err=max(abs(x-y) for x,y in zip(report['gradient'],row['gradient'][0],strict=True))
    close(err,report['gradient_error'],1e-14)
    assert err<1e-8
    close(report.get('value',report.get('pay')),row['expected'][-2])


def check():
    ref=values('reference')
    torch=values('torch_check')
    alt=values('numpy_check')
    assert len(ref['rows'])==4
    assert ref['source']=='c91f2a7b4a3a038b6d055940bcc75f438b11483f2aac5f5f7509f0226ac9b147'
    assert ref['limit']==14 and torch['draws']==alt['draws']==65536
    assert torch['cap_rejection']
    for smoke in torch['smoke'].values():
        assert len(smoke['counts'])==3
        assert all(0<=n<=m<=2048 for m,n in smoke['counts'])
        assert 0<smoke['gradient_norm']<math.inf
    for row,test,quad,mc in zip(ref['rows'],torch['cases'],alt['quadrature'],
                               alt['independent_time'],strict=True):
        K=ref['limit']
        x,b,m,s,t,r,lam=row['parameters']
        g=b-r
        d=b-x+K*g
        z=(d-max(m,0)*t)/(s*math.sqrt(t))
        h=g/(s*math.sqrt(t))
        exact=math.exp(-z*z/2)/(-math.expm1(-h*(z+h/2)))
        close(row['tail_bound']/exact,1.)
        assert row['analytic_remainder']['gradient_component']<3e-19
        assert 0<=row['overflow']<=exact and row['gradient_stability']<2e-8
        n,v,p2,h2,A,f,L=row['expected']
        close(v,x+m*t-g*n)
        close(f,.7*v+.33*n+.12*p2)
        close(L,f+.17*A)
        close(row['mean_bias'],row['end_voltage']-v)
        assert 0<=A<=n and row['payoff_error']<1e-10 and row['mass_error']<1e-10
        for obj in (test['quadrature'],quad):
            quadrature(obj,row)
        compact=[n,v,p2,f]
        timed=[n,v,p2,h2,A,L]
        zscores=[]
        for key,targets,i in [('count',compact,0),('timed',timed,1)]:
            trial=test[key]
            zscores.extend([compare(trial['moments'],targets),
                            compare(trial['score'],[0.]*7),
                            compare(trial['gradient'],row['gradient'][i])])
        zscores.extend([compare(mc['moments'],timed),
                        compare(mc['gradients'],row['gradient'][1]),
                        compare(mc['mean_score'],[0.]*7),
                        compare(test['subdivision'],[n,v,A])])
        print('mean count',n,'bias',row['mean_bias'],'largest standardized error',max(zscores))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    check()
