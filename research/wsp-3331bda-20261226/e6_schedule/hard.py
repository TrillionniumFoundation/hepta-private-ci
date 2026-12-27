"""Post hoc optimizer sensitivity on exactly the original list of deterministic tasks."""
from task import (F,np,tag,digest,HERE,worlds,Counter,orbit,baseline,retime,serial,
                  singleton,deterministic,present,BASE,BASE_WORDS,json,sys)
from native import matrices,proposal,certify,MAX,RADIUS,MARGIN
from audit import source,templates
from scipy.optimize import minimize
import copy

assert digest(HERE/'result.json')=='73ddf9b8aaa81a2f6f79b6e5f4a5938eec23cc6b67c7e1680a91788031a544e5'


def hard(p,t):
    system=matrices(p,t)
    if system is None:
        return None,dict(reason='screen')
    _,A,b=system
    # The min-norm solution of A d >= b has no component orthogonal to all rows.
    Q=np.linalg.qr(A.T,mode='reduced')[0]
    small=A@Q
    count=0
    def cost(x):
        nonlocal count
        count+=1
        if count>MAX:
            raise RuntimeError('gradient calls')
        return float(.5*x@x),x
    try:
        result=minimize(cost,np.zeros(small.shape[1]),jac=True,method='SLSQP',
                        constraints=[dict(type='ineq',fun=lambda z:small@z-b,jac=lambda z:small)],
                        options=dict(maxiter=MAX,ftol=1e-11))
    except RuntimeError:
        return None,dict(reason='budget')
    assert count==result.nfev<=MAX
    d=Q@result.x
    radius=float(RADIUS)*(1-2**-33)
    norm=float(np.linalg.norm(d))
    if not np.isfinite(norm):
        return None,dict(reason='nonfinite')
    if norm>radius:
        d*=radius/norm
    passed,info=certify(p,t,d.reshape(4,49))
    return (d if passed else None),dict(status=int(result.status),uncut=norm,
                                         calls=count,steps=int(result.nit),**info)


def raw_valid(p,t,d):
    # A light diagnostic for locating the previous misses. It is never used as
    # an acceptance test for the additional SLSQP candidates.
    if d is None:
        return False
    words=BASE_WORDS.copy()
    words[d!=0]+=d[d!=0]
    actor=copy.copy(BASE)
    actor.network=dict(BASE.network,w2=words[:,:48],b2=words[:,48])
    return present(p,actor)==t


def targets(row,proof):
    original,positive,old=baseline(row)
    strong=retime(row,old)
    candidates=list(dict.fromkeys(t for w,t in deterministic(strong) if t!=original))
    if proof and proof[1]:
        times={j for r in strong for j in r.ticks}|{6}
        table=templates(row,times)
        for j,w in proof[1]:
            if table[j]!=original and table[j] not in candidates:
                candidates.append(table[j])
    return candidates


def summarize(x):
    return dict(n=len(x),mean=float(np.mean(x)),max=float(max(x)),min=float(min(x)))


def run():
    report=source()
    bottom=worlds.sample(report['seed'],report['n'],'schedule-compiler')
    panels={}
    for name,stress in [('iid',False),('stress',True)]:
        old=report['results'][name]
        counts=Counter()
        trace=[]
        failures=[]
        distances={'bp':[],'gradient':[],'hard':[]}
        calls=[]
        for j,row in enumerate(bottom):
            p=next(orbit(row,stress))
            for t in targets(p,old['certificates'].get(str(j))):
                counts['targets']+=1
                ref,a=proposal(p,t,'direct')
                assert raw_valid(p,t,ref)
                rec={'index':j,'tree':tag(serial(singleton(t)))}
                for method in ('bp','gradient'):
                    d,diagnostic=proposal(p,t,method)
                    ok=raw_valid(p,t,d)
                    if not ok:
                        counts[method+'_miss']+=1
                        rec[method]=diagnostic
                    else:
                        distances[method].append(float(np.linalg.norm(d-ref)))
                z,info=hard(p,t)
                if z is None:
                    rec['hard']=info
                    counts['hard_miss']+=1
                else:
                    distances['hard'].append(float(np.linalg.norm(z-ref.ravel())))
                    calls.append(info['calls'])
                    counts['hard_pass']+=1
                    counts['hard_nonzero_status']+=int(info['status']!=0)
                if len(rec)>2:
                    failures.append(dict(**rec,supplement_pass=z is not None))
                trace.append([j,rec['tree'],info])
        assert counts['targets']==old['counts']['direct_all_attempts']
        for method in ('bp','gradient'):
            assert counts[method+'_miss']==old['counts'][method+'_target_disagreement']
        print(name,counts,file=sys.stderr,flush=True)
        panels[name]=dict(counts=dict(counts),distances={k:summarize(v) for k,v in distances.items()},
                          hard_calls=summarize(calls),exceptions=failures,seal=tag(trace))
    return dict(source={k:digest(HERE/k) for k in ('HARD.md','hard.py','audit.py','result.json')},
                panels=panels)


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
