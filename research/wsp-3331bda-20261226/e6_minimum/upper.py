"""Constructive upper bound and its validation inside the original actor."""
from core import *
from search import discover,solve_hidden,tune
from unittest.mock import patch
import native,rescue,core
import scipy.optimize


def public_witness(p,t,x):
    if np.linalg.norm(x)>R:
        return None
    actor,rec=joint_read(x)
    if present(p,actor)!=t:
        return None
    proof=joint_check(p,t,x)
    if not proof:
        return None
    changed=np.column_stack((actor.network['w1'],actor.network['b1']))!=H
    proof['locations']=np.argwhere(changed).tolist()
    assert np.count_nonzero(changed)==np.count_nonzero(x[196:])
    return proof


def gradient(p,t,c,coords):
    x,res=sqp(c,coords)
    assert res.nfev<=2048
    proof=public_witness(p,t,x)
    return dict(l2=float(np.linalg.norm(x)),margin=float(forward(c,x)[0].min()),
                calls=int(res.nfev),status=int(res.status),passed=bool(proof),proof=proof)


def blocked(*args,**kwargs):
    raise AssertionError('gradient call in the direct path')


def discover_without_gradients(c):
    with (patch.object(core,'minimize',blocked),patch.object(scipy.optimize,'minimize',blocked),
          patch.object(native,'minimize',blocked),patch.object(rescue,'minimize',blocked),
          patch.object(core,'derivative',blocked)):
        return discover(c)


def run():
    p,t,c=get()
    x,positions,values,search=discover_without_gradients(c)
    receipt=public_witness(p,t,x)
    assert receipt and len(receipt['locations'])==6
    coords=[divmod(j,86) for j in positions]
    ablations=[]
    for i,coordinate in enumerate(coords):
        subset=coords[:i]+coords[i+1:]
        y=x.copy()
        y[196+positions[i]]=0.
        ablations.append(dict(removed=coordinate,uncorrected_gap=float(forward(c,y)[0].min()),
                              retuned=gradient(p,t,c,subset)))
    assert all(not trial['retuned']['passed'] for trial in ablations)
    success=gradient(p,t,c,coords)
    assert success['passed']
    paths=[]
    for a in [3,8]:
        r=t[a]
        s=check(p,t)[0][r.path]
        pred=BASE.predict(p,s)
        new=joint_read(x)[0].predict(p,s)
        mass,bank,pub=BASE.represent(p,s)
        assert pred['bank']==new['bank'] and pred['mass']==new['mass']
        paths.append(dict(tick=s['tick'],last_reliability=pub[8],second_forecast=bank[4],
                          old_logit=pred['logit'],new_logit=new['logit'],label=int(r.q)))
    rows=[]
    for i in sorted(set(j for j,k in coords)):
        feature=c.features[[9,16]]
        d=x[196:].reshape(48,86)[i]
        raw=c.pre[[9,16],i]
        after=raw+feature@d
        rows.append(dict(unit=i,before=raw.tolist(),after=after.tolist(),
                         hidden_before=np.tanh(raw).tolist(),hidden_after=np.tanh(after).tolist()))
    return dict(search=search,receipt=receipt,delta=values.tolist(),sqp=success,
                ablations=ablations,paths=paths,preactivation=rows,
                source={k:digest(HERE/k) for k in ('core.py','search.py','upper.py',
                    '../e6_multiread/rescue.py','../e6_multiread/misses.json')})


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
