"""Score actual end states and sustained all-task success."""
import gzip
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

from run import REPS,STEPS,DOMAINS


def metrics(info):
    a,x,y,b,u,v = info['result']
    return (a,b,a-(x+8*y)/16384,b-(u+8*v)/16384,info['missing'],info['extra'],info['exact'])


def panel(book,alt,indices):
    out = {}
    keys = sorted(book[alt,REPS.start,STEPS[0],DOMAINS[0]])
    data = {a:np.array([[[book[alt,r,b,d][a] for d in DOMAINS] for r in REPS]
                        for b in STEPS]) for a in keys}
    total = {a:x.sum(axis=2) for a,x in data.items()}
    for i,b in enumerate(STEPS):
        paired = {}
        base = total['optimal_min'][i,:,1]
        for a in keys:
            diff = base-total[a][i,:,1]
            q = np.percentile(diff[indices].mean(axis=1),[2.5,97.5])
            paired[a] = [float(diff.mean()),*q.tolist(),*[int(sum(np.sign(diff)==z)) for z in [1,0,-1]]]
        out[str(b)] = dict(totals={a:x[i].mean(axis=0).round(6).tolist() for a,x in total.items()},
                           perfect={a:int(sum(x[i,:,1]==123)) for a,x in total.items()},
                           sustained={a:int(sum((x[i:,:,1]==123).all(axis=0))) for a,x in total.items()},
                           paired=paired)
    return dict(data=out,domains16={a:x[2,:,:,1].mean(axis=0).tolist() for a,x in data.items()})


def summary(path):
    h = hashlib.sha256()
    book,models = {},0
    with gzip.open(path,'rb') as f:
        head = next(f)
        h.update(head)
        for line in f:
            h.update(line)
            domain = json.loads(line)
            stats = {k:metrics(v) for k,v in domain['values'].items()}
            models += len(stats)
            for alt,r,a,b,key in domain['records']:
                rows = book.setdefault((alt,r,b,domain['domain']),{})
                assert a not in rows
                rows[a] = stats[key]
    assert len(book)==2*4*len(REPS)*len(STEPS) and all(len(g)==22 for g in book.values())
    ix = np.random.default_rng(161).integers(0,len(REPS),(5000,len(REPS)))
    return dict(records=22*len(book),models=models,sha256=h.hexdigest(),kernel=json.loads(head),
                original=panel(book,0,ix),alternate=panel(book,1,ix))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    result = summary(sys.argv[1])
    if '--verify' in sys.argv:
        assert json.loads(Path(__file__).with_name('results.json').read_text())==result
        print('ok')
    else:
        print(json.dumps(result,sort_keys=True,separators=(',',':')))
