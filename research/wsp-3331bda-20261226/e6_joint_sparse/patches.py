"""Generate sparse native patches, compare constrained gradients and audit reloading."""
from swaps import *
from fixed import score_table,contract
from moving import forbidden,rounded_delta
from unittest.mock import patch
import core,scipy.optimize,shrink,problem


def propose(key):
    c,_,_=initial(key)
    with (patch.object(core,'derivative',forbidden),patch.object(core,'minimize',forbidden),
          patch.object(scipy.optimize,'minimize',forbidden),patch.object(shrink,'sqp',forbidden),
          patch.object(shrink,'minimize',forbidden),patch.object(shrink,'derivative',forbidden),
          patch.object(problem,'derivative',forbidden),patch.object(problem,'minimize',forbidden)):
        rows=run(key,(0,44,0))
        track=[[len(ids),float(np.linalg.norm(z)),float(forward(c,z)[0].min())]for ids,z in rows]
        ok=[(ids,z) for ids,z in rows if np.linalg.norm(z)<R and forward(c,z)[0].min()>=LIMIT]
        ids,x=min(ok,key=lambda r:(len(r[0]),np.linalg.norm(r[1])))
        retries=[]
        for m in [G,3.5e-5,4.e-5,5.e-5,6.e-5]:
            z=x if m==G else move(c,ids,x,m,16)
            fixed,steps=lattice(c,ids,z)
            gap=float(forward(c,np.asarray(fixed,dtype=float))[0].min())
            retries.append([m,len(steps),float(np.linalg.norm(fixed)),gap])
            if gap>=LIMIT and np.linalg.norm(fixed)<=R:break
    return ids,x,fixed,steps,track,retries


def test(key):
    c=initial(key)[0]
    ids,x,fixed,steps,track,retries=propose(key)
    record=verify(key,x)
    assert record['accepted'] and record['total']==len(ids)
    naive=verify(key,rounded_delta(x,np.float16))
    repaired=verify(key,fixed)
    code=encode(fixed)
    assert verify(key,decode(code))==repaired and repaired['accepted']
    assert np.flatnonzero(decode(code)).tolist()==ids.tolist()
    swapped=verify('10' if key=='627' else '627',fixed)
    table=score_table(key,decode(code))
    finite=[contract(table,b) for b in (17,18,24,36)]
    assert all(row['passed'] for row in finite)
    grad,r=gradient(c,ids,margin=G)
    baseline=verify(key,grad)
    assert r.success and baseline['accepted']
    removed=[]
    for j in ids:
        y,v=gradient(c,ids[ids!=j],margin=G)
        removed.append([int(j),bool(v.success),float(np.linalg.norm(y)),float(forward(c,y)[0].min())])
    return dict(positions=ids.tolist(),patch=code,steps=steps,history=track,retries=retries,binary64=record,
           naive=naive,repaired=repaired,transfer=swapped,comparators=finite,
           sqp=baseline,sqp_steps=int(r.nit),sqp_one_removed=removed)


def main():
    return dict(results={key:test(key)for key in ('627','10')},margin=G,
                files={p:digest(ROOT/p) for p in ('problem.py','swaps.py','patches.py',
                '../e6_exact_min/moving.py','../e6_exact_min/moving.json',
                '../e6_exact_min/fixed.py','../e6_exact_min/proof_read.py')})


if __name__=='__main__':
    print(json.dumps(main(),indent=2,sort_keys=True,allow_nan=False))
