"""Recompute all original direct misses, without consulting scores."""
from reduced import plan,tag,serial,HERE,json,digest,Counter,sys
from writer import emit
import runpy
fixed=runpy.run_path(str(HERE/'confirm.py'))
panels=fixed['panels']


def main():
    out={}
    source=json.loads((HERE/'results.json').read_bytes())
    assert source['pins']==fixed['hashes']()
    for key,P in panels().items():
        if key=='standard':
            continue
        failures={}
        count=Counter()
        fingerprints=[]
        for j,p in enumerate(P):
            arms,_=plan(p)
            target=arms['reduced']
            if target==arms['e6']:
                continue
            assert len(target)==1
            job,rows=emit(p,arms)
            count['targets']+=len(rows)
            count['passed']+=sum(item['passed'] for item in rows)
            fingerprints.append((j,job.receipt,rows))
            if job.fallback=='reduced':
                continue
            failures[str(j)]=dict(fallback=job.fallback,is_new=target!=arms['one'],
                                  norm=rows[0]['details'].get('uncut'),
                                  reason=rows[0]['details']['reason'],
                                  goal=tag(serial(target)))
        stats=source['panels'][key]['compiler']['direct']
        assert all(stats[k]==value for k,value in count.items())
        assert len(failures)==source['panels'][key]['counts']['direct_target_failures']
        out[key]=dict(counts=dict(count),failed=failures,seal=tag(fingerprints))
        print(key,list(failures),file=sys.stderr,flush=True)
    return dict(results=out,pins={f:digest(HERE/f) for f in ('misses.py','REFIT.md','results.json')})


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=2))
