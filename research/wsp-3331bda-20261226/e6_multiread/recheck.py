"""Resolve each reject on the exact original schedule. No score accesses."""
from reduced import HERE,json,digest,plan,tag,serial,Counter,exposures
from dispatch import compile_schedule,direct_public
from rescue import jobs,present
from unittest.mock import patch


def run():
    manifest=json.loads((HERE/'rescue.json').read_bytes())
    counts={}
    hashes=[]
    for name,i,r,p,t,c in jobs():
        expected=next(x for x in manifest['results'][name] if x['index']==i)
        stats=counts.setdefault(name,Counter())
        stats['old_misses']+=1
        stats['incremental']+=int(r['is_new'])
        arms,_=plan(p)
        for method in ('direct','gradient'):
            if method=='direct':
                with (patch('writer.minimize',side_effect=AssertionError),
                      patch('native.minimize',side_effect=AssertionError),
                      patch('rescue.minimize',side_effect=AssertionError)):
                    job=direct_public(p)
            else:
                job,_=compile_schedule(p,arms,method)
            assert job.fallback=='reduced'
            assert tag(serial(arms['reduced']))==job.receipt
            code=job.choices[0][1]
            n=len(code.words)//8
            key={('direct',196):'direct',('gradient',196):'sqp',
                 ('direct',244):'last_reliability',('gradient',244):'joint_sqp'}[method,n]
            stats[method+'_'+str(n)]+=1
            assert code.archive==expected[key]['archive']
            actor=job.activate(p)
            assert exposures(p,present(p,actor))==exposures(p,t)
            hashes.append([name,i,method,code.archive])
    return dict(seal=tag(hashes),counts=counts,pins={f:digest(HERE/f) for f in (
        'results.json','misses.json','rescue.json','dispatch.py','recheck.py')})


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True))
