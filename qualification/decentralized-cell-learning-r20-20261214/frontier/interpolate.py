"""Conditional upper bound for a budget of changed supervised old slots, plus attainable mixtures."""
from replay import *

def mix(left,right,i):
    assert 0<=i<=1024
    return (((1024-i)*left+i*right)/1024).astype('f4').astype('f8')

def measure(a):
    H,d=cached(a.work)
    p,t,*_=inputs(a.archive,a.index)
    proof=json.loads((HERE/'separation.json').read_text())
    nets,_=installed(t,p,proof)
    cert=json.loads((HERE/'certificate.json').read_text())
    lower=min(cert[k]['min_checked_margin'] for k in ('free','protected'))
    error=max(cert[k]['score_error_limit'] for k in ('free','protected'))
    assert lower>4*error
    old=d['split']==0
    truth=d['truth']
    forced=d['forced']
    changed=truth!=forced
    ix,slot=np.nonzero(changed)
    assert old[ix].all() and len(ix)==19 and len(np.unique(ix))==10
    hard=H[ix,slot]
    L=head(nets['protected'])
    R=head(nets['free'])
    keys=[]
    for i in range(1025):
        W=mix(L,R,i)
        pred=score(hard,W).astype('f4').argmax(1)
        cost=int((pred!=forced[ix,slot]).sum())
        bad=len(np.unique(ix[pred!=truth[ix,slot]]))
        keys.append((cost,len(H)-bad,i))
    sizes=sorted(changed.sum(1)[changed.any(1)].tolist())
    need=np.cumsum(sizes)
    best=[]
    for budget in range(len(ix)+1):
        cost,count,i=max((r for r in keys if r[0]<=budget),key=lambda r:(r[1],-r[0],-r[2]))
        upper=len(H)-len(sizes)+int((need<=budget).sum())
        assert count<=upper
        best.append(dict(budget=budget,numerator=i,cost=cost,hits=count,upper=upper))
    chosen={z['numerator']:z for z in best}
    for i,z in chosen.items():
        W=mix(L,R,i)
        out=[]
        for _,X in blocks(H,np.arange(len(H))):
            out.append(score(X,W).astype('f4').argmax(1).reshape(-1,48))
        pred=np.vstack(out)
        assert np.array_equal(pred[~changed],truth[~changed])
        assert int((pred!=forced).sum())==z['cost']
        assert int((pred==truth).all(1).sum())==z['hits']
    return dict(costs=sizes,distinct_best=len(chosen),step_denominator=1024,verified=best,
                common_min=lower,error_limit=4*error)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    a=parser().parse_args()
    result=measure(a)
    if a.verify:
        assert json.loads((HERE/'interpolation.json').read_text())==result
        print('verified intermediate edit budgets')
    else:print(json.dumps(result,indent=2,sort_keys=True))
