"""Post-main controls. Transfer an aligned direction or only a low-rank prior."""
from data import *
from collections import defaultdict,Counter
import train as m
from serve import Reader


def clipprior(a,b,common):
    prior=np.zeros((62,27))
    prior[:,common]=b[:,common]
    correction=np.linalg.solve(a.g,4*prior)
    assert np.max(abs(np.linalg.solve(a.g,a.t+4*prior)-(a.b+correction)))<1e-9
    assert not np.count_nonzero(correction[:,~np.isin(np.arange(27),common)])
    assert np.linalg.matrix_rank(correction)<=len(common)
    return a.b+correction


def pack(name,t,w,b,test):
    z,_=m.basis(np.column_stack((w,b)))
    obj=m.artifact(name,t,z,z.T@w,z.T@b,test)
    for j,label in enumerate(DOMAIN):
        ref=w if j==t else b
        reader=Reader(obj,label)
        pred=np.array([reader(u.tolist()) for u in flags[test[j]]])
        direct=X[test[j]]@ref
        assert np.max(abs(pred-direct))<1e-9
        assert np.array_equal(pred.argmax(1),direct.argmax(1))
    return obj


def run():
    study=json.loads((HERE/'scores.json').read_text())
    combined={}
    instances={}
    for t,label in enumerate(DOMAIN):
        panels={}
        for budget in m.BUDGETS:
            v=defaultdict(lambda:np.full((len(m.SEEDS),N,4),np.nan))
            shared=Counter()
            for f,train,test in folds():
                for i,seed in enumerate(m.SEEDS):
                    rng=np.random.default_rng(seed+9973*f+53*t)
                    candidates=np.unique(owner[train[t]])
                    rng.shuffle(candidates)
                    ids=candidates if budget=='full' else candidates[:budget]
                    tr=train[t][np.isin(owner[train[t]],ids)]
                    other=train[1-t]
                    a,b=m.Local(tr),m.Local(other)
                    p=m.Local(other,rng.permutation(other))
                    together=np.flatnonzero((a.t[-1]>0)&(b.t[-1]>0))
                    shared[' '.join(map(str,together))]+=1
                    estimate=np.zeros_like(a.b)
                    estimate[-1]=a.t[-1]/a.n
                    z=dict(local=a.b,split8=a.rank(8),shared8=m.joint(a,b)[1](8)[0])
                    for tag,don in [('keep_wait',b),('scramble_wait',p)]:
                        rank,at=a.anchored(don.b[:,[0]])
                        assert rank==1
                        z[tag]=at(7)[0]
                        assert np.linalg.matrix_rank(z[tag],tol=1e-8)<=8
                    for arm,cols in [('wait',[0]),('common',together)]:
                        for key,source_matrix in [('prior',b.b),('random',p.b),('frequency',estimate)]:
                            z[key+'_'+arm]=clipprior(a,source_matrix,cols)
                    for alpha in (1,16):
                        z['lambda'+str(alpha)]=np.linalg.solve(a.g+(alpha-4)*np.eye(62),a.t)
                    for name,w in z.items():
                        v[name][i,test[t]]=m.scores(X[test[t]]@w,test[t])
                        v[name][i,test[1-t]]=m.scores(X[test[1-t]]@b.b,test[1-t])
                    if (f,seed,budget)==(0,29,4):
                        instances[label]={name:pack(name,t,z[name],b.b,test)
                                          for name in ('keep_wait','prior_wait','prior_common')}
            assert all(np.isfinite(x).all() for x in v.values())
            metrics={}
            for name,x in v.items():
                obs=x[:,domain==t]
                metrics[name]=dict(target=m.measure(obs.mean(0)),seed=[m.measure(a) for a in obs],
                      source=[m.measure(x.mean(0)[(domain==t)&(source==k)]) for k in range(4)])
            for name in ('local','split8','shared8'):
                assert metrics[name]['target']==study[label][str(budget)]['metrics'][name]['target']
            ci={'keep_wait':m.contrasts(v,t,'keep_wait',['split8','shared8','scramble_wait','local'])}
            for tag in ('wait','common'):
                ci['prior_'+tag]=m.contrasts(v,t,'prior_'+tag,
                    ['local','random_'+tag,'frequency_'+tag,'lambda1','lambda16'])
            panels[str(budget)]=dict(metrics=metrics,contrasts=ci,overlap=shared)
        combined[label]=panels
    combined['partial_sha256']=m.sha((HERE/'partial.md').read_bytes())
    return {'partial.json':json.dumps(combined,sort_keys=True,separators=(',',':'))+'\n',
            'partial_models.json':json.dumps(instances,sort_keys=True,separators=(',',':'))+'\n'}


if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    for name,raw in run().items():
        p=HERE/name
        if '--write' in sys.argv:p.write_text(raw)
        else:assert p.read_text()==raw
    print('verified common-column and wait-only transfer; reloaded all six new models')
