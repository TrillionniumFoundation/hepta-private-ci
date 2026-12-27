"""Read existing public, pinned E6 sources. The original files remain unchanged."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
PRIOR=HERE.parent/'e6_contingent'
sys.path.insert(0,str(PRIOR))
import addition
from task import (json,F,tag,serial,BASE,CTX,MODEL,BASE_WORDS,check,inputs,np,
                  baseline,retime,singleton,orbit,worlds,present,digest,E6)
from native import (matrices,solve,MAX,MARGIN,RADIUS,RIDGE,certify,encoded,CLEAN)
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256


def pins():
    assert addition.versions()==json.loads((PRIOR/'expanded_frozen.json').read_text())
    locks=json.loads((PRIOR/'expanded_plans.json').read_text())
    assert locks['environment']==tag(addition.versions())
    assert digest(PRIOR/'expanded_results.json')=='f4207e105341f4ce2ce3ebe8db4e98f5d381d1ab45ae75b0cbb14a09594021a5'
    return locks


def old_cases():
    locks=pins()
    with ProcessPoolExecutor(2) as pool:
        for name,panel in addition.source(False).items():
            assert tag(panel)==locks['panels'][name]
            tasks=list(pool.map(addition.choose,enumerate(panel),chunksize=4))
            for key,seal in locks['actions'][name].items():
                assert tag([serial(t['plans'][key]) for t in tasks])==seal
            assert tag([[t['proofs'],t['entries'],t['lower'],t['stats']] for t in tasks])==locks['evidence'][name]
            print('bound old',name,flush=True)
            for i,(p,t) in enumerate(zip(panel,tasks,strict=True)):
                attempted=[(w,z) for w,z in t['plans']['path'] if z!=t['plans']['e6'][0][1]]
                for (w,z),bp,d in zip(attempted,t['entries']['bp'],t['entries']['direct'],strict=True):
                    assert tag(serial(singleton(z)))==bp['tree']==d['tree'] and d['ok']
                    yield name,i,p,z,bp,d


def failures():
    hits=[]
    total=0
    for name,i,p,z,bp,d in old_cases():
        total+=1
        if bp['ok']:
            continue
        ids,A,b=matrices(p,z)
        try:
            solve(A,b,'bp')
        except (RuntimeError,np.linalg.LinAlgError) as exc:
            info=dict(name=name,index=i,tree=bp['tree'],weight=bp['weight'],exception=str(exc),
                      n=len(b),rank=int(np.linalg.matrix_rank(A)),direct_norm=d['l2'],
                      direct_gap=d['gap'],direct_unclipped=d['norm'])
            print(info,flush=True)
            hits.append(info)
        else:
            raise AssertionError('failure not reproduced')
    assert total==448 and len(hits)==2
    return dict(total=total,old=tag(pins()),hits=hits)


if __name__=='__main__':
    out=failures()
    path=HERE/'prior.json'
    if path.exists():
        assert json.loads(path.read_text())==out
    else:
        with path.open('x') as f:
            json.dump(out,f,sort_keys=True,indent=2)
            f.write('\n')
