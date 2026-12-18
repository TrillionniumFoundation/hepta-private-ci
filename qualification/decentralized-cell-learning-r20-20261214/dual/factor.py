"""Full-width readout via an explicit, separately costed basis of training inputs."""
from packed import (np,sys,json,corpus,read,greedy,UNIT,LAM,decide,rate,Tiny,
                    device_math,floor_readback,old_tests,distribution,sha)
def run(root,tau):
    x,y,_,q,t,ids=corpus(tau)
    for stage in read('dual/purge.json')['trail']:
        assert len(x)==stage['train']
        a,b=x.T@x,x.T@y
        idx=greedy(a,b)
        ev={r.tobytes() for r in q[:,idx]}
        keep=np.array([r.tobytes() not in ev for r in x[:,idx]])
        x,y=x[keep],y[keep]
    assert keep.all() and len(x)==115
    z,i,d=np.unique(x,axis=0,return_inverse=True,return_counts=True)
    assert (z[:,-1]==1).all() and len(z)==45 and np.array_equal(z[i],x)
    sums=np.eye(len(z))[i].T@y
    coef=np.linalg.solve(d[:,None]*(z@z.T)+LAM*np.eye(len(z)),sums)
    full=np.linalg.solve(a+LAM*np.eye(len(a)),b)
    error=float(abs(z.T@coef-full).max())
    assert error<1e-9
    code=np.pad(np.rint(coef*UNIT).astype(np.int64).T.ravel(),(0,5)).reshape(14,10).T
    score=q@full
    assert np.array_equal(decide(score),decide(q@np.rint(full*UNIT)))
    results={}
    for arm in ('parent','candidate'):
        model=Tiny(root,arm)
        g,n,truth,base=device_math(model)
        for gain in (1,2,4,8):
            after,rel,info=floor_readback(root,model,base+n@code*(gain/UNIT),g,truth)
            restored=np.rint(n.T@rel*(UNIT/gain)).astype(np.int64)
            if np.array_equal(restored,code) and info['domain_bound']<.25:break
        assert np.array_equal(restored,code) and info['domain_bound']<.25
        assert np.array_equal(np.rint(2*g.T@rel),truth*2)
        recovered=restored.T.ravel()[:135].reshape(3,45).T
        pred=(q@z.T)@recovered
        assert np.array_equal(decide(pred),decide(score))
        assert old_tests(model,after)['changed']==0
        assert distribution(model,after)['changed_scalars']==480
        info.update(gain=gain,baseline_decisions_unchanged=len(pred),
                    semantic=rate(decide(pred),t,ids),max_score_error=float(abs(pred/UNIT-score).max()))
        results[arm]=info
    return dict(basis_bits=int(z[:,:-1].size),exact_solution_difference=error,models=results)
if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=2))
