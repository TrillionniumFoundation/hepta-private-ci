"""Post-hoc softmax gauge diagnostic. A smaller Euclidean norm can leave exactly the same decisions."""
from replay import *

def gauge(a):
    H,d=cached(a.work)
    p,t,*_=inputs(a.archive,a.index)
    proof=json.loads((HERE/'separation.json').read_text())
    models,_=installed(t,p,proof)
    T=head(t)
    A=head(models['protected'])
    centered=A-A.mean(0)
    target=T-T.mean(0)
    best=float(np.sum(centered*target)/np.sum(centered**2))
    out={}
    # The centered common row has no effect on relative scores. A positive temperature preserves hard labels.
    for label,scale in [('centered',1.),('normalized',max(1./1024,best))]:
        W=scale*centered+T.mean(0)
        model=assign(t,W)
        actual=head(model)
        y=d['forced']
        diag,_,_=quantify(H,np.arange(len(H)),y,actual,0)
        patch=receipt(t,model)
        assert canonical(replay(patch,replay(patch,t),True))==canonical(t)
        out[label]=dict(scale=scale,unconstrained_scale=best,
                        frobenius=float(np.linalg.norm(actual-T)),
                        additional=support(t,model),total=support(p,model),model=canonical(model),**diag)
    return out

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    a=parser().parse_args()
    out=gauge(a)
    if a.verify:
        assert out==json.loads((HERE/'gauge.json').read_text())
        print('verified common shifts and positive rescaling')
    else:print(json.dumps(out,sort_keys=True,indent=2))
