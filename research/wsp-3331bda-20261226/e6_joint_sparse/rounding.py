"""Select integer supports from a mixture, compare gradient and gradient-free refill."""
from patches import *
from itertools import product
from math import prod
import mine


def masks(items):
    menu=[]
    for i in range(49):
        choices=set()
        mass=0
        for row in items:
            if row['i']!=i:continue
            mass+=row['p']
            slots=[196+i*86+j for j,v in row['u']]+[i+j*49 for j,v in row['d']]
            choices.add(tuple(slots))
        # Proposal heuristic only. Recompute the final two-layer network exactly.
        if mass<(1<<40)-1024:choices.add(())
        assert choices
        menu.append(sorted(choices))
    return menu


def direct(c):
    doc=json.loads((ROOT/'menu.json').read_bytes())
    assert mine.run('10')==doc
    menu=masks(doc['donors'])
    candidates=[]
    for group in product(*menu):
        ids=np.array(sorted(j for slots in group for j in slots))
        if len(ids)!=36:continue
        z=move(c,ids,np.zeros(4324),G,24)
        candidates.append((quality(c,z),ids,z))
    candidates.sort(key=lambda t:t[0])
    best=candidates[0]
    history=[]
    for q,ids,z in candidates[:8]:
        x,ii=exchange(c,z,ids,n=9,steps=6)
        norm=quality(c,x)
        history.append([float(q),float(norm)])
        if norm<best[0]:best=(norm,ii,x)
    norm,ids,x=best
    z=move(c,ids,np.zeros(4324),G,24)
    retries=[]
    for m in (G,3.5e-5,4.e-5,4.5e-5):
        z0=move(c,ids,np.zeros(4324),m,24)
        fixed,steps=lattice(c,ids,z0)
        gap=float(forward(c,np.asarray(fixed,dtype=float))[0].min())
        retries.append([m,len(steps),float(np.linalg.norm(fixed)),gap])
        if gap>=LIMIT and np.linalg.norm(fixed)<=R:break
    return ids,z,fixed,steps,retries,history,candidates,prod(map(len,menu))


def compare(c,candidates):
    rows=[]
    for _,ids,x in candidates:
        z,r=gradient(c,ids,margin=G)
        rows.append([tag(ids.tolist()),float(np.linalg.norm(x)),float(forward(c,x)[0].min()),
                     bool(r.success),float(np.linalg.norm(z)),float(forward(c,z)[0].min())])
    return rows


def run_final():
    c=initial('10')[0]
    with (patch.object(core,'derivative',forbidden),patch.object(core,'minimize',forbidden),
          patch.object(scipy.optimize,'minimize',forbidden),patch.object(shrink,'sqp',forbidden),
          patch.object(shrink,'minimize',forbidden),patch.object(shrink,'derivative',forbidden),
          patch.object(problem,'derivative',forbidden),patch.object(problem,'minimize',forbidden)):
        ids,z,fp,steps,retries,history,candidates,size=direct(c)
    baseline=compare(c,candidates)
    trial=candidates[0][2]
    hold,r=gradient(c,ids,margin=G)
    reports={'direct':verify('10',z),'naive':verify('10',rounded_delta(z,np.float16)),
             'repaired':verify('10',fp),'sqp':verify('10',hold),'without_swaps':verify('10',trial)}
    for name,report in reports.items():
        if name!='naive':assert report['accepted'] and report['total']==36
    assert r.success
    code=encode(fp)
    assert verify('10',decode(code))==reports['repaired']
    assert np.flatnonzero(decode(code)).tolist()==ids.tolist()
    table=score_table('10',decode(code))
    finite=[contract(table,b)for b in (17,18,24,36)]
    assert all(v['passed']for v in finite)
    cross=verify('627',decode(code))
    old=json.loads((ROOT/'upper.json').read_bytes())['results']['10']['positions']
    new=ids.tolist()
    return dict(results=reports,positions=new,removed=sorted(set(old)-set(new)),
          added=sorted(set(new)-set(old)),comparators=finite,transfer=cross,patch=code,
          steps=steps,retries=retries,swap_history=history,sqp_steps=int(r.nit),
          paired=baseline,cartesian=size,
          files={p:digest(ROOT/p) for p in ('rounding.py','mine.py','menu.json','upper.json',
                    'patches.py','swaps.py','problem.py')})


if __name__=='__main__':
    print(json.dumps(run_final(),indent=2,sort_keys=True,allow_nan=False))
