"""Verify paired exchange of schedules. Resample whole disjoint pairs."""
import gzip
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from run import PAIRS, EXCHANGE, STEPS, DOMAINS

HERE = Path(__file__).resolve().parent


def metrics(row):
    a,x,y,b,u,v = row['result']
    return [a,b,a-(x+8*y)/16384,b-(u+8*v)/16384,row['names'],row['same'],
            sum(q>0 for q in row['allocation'])]


def panel(book,b):
    singles = list('0123')
    views = []
    for d in DOMAINS:
        for i in PAIRS:
            for j in [i,i+1]:
                r = book[d,j,b]
                for k in EXCHANGE:
                    assert r[k+'_matched']['allocation']==book[d,2*i+1-j,b][k]['allocation']
                values = {a:metrics(x) for a,x in r.items()}
                values['single_mean'] = np.mean([values[k] for k in singles],axis=0)
                values['oracle'] = max([values[k] for k in singles],key=lambda x:x[3])
                values['dev'] = values[max(singles,key=lambda k:r[k]['dev'])]
                views.append(values)
    total,domains = {},{}
    rng = np.random.default_rng(153)
    indices = rng.integers(0,len(PAIRS),size=(5000,len(PAIRS)))
    for a in sorted(views[0]):
        raw = np.array([v[a] for v in views]).reshape(4,-1,7)
        total[a] = raw.sum(axis=0)
        domains[a] = raw[:,:,1].mean(axis=1).tolist()
    means = {a:v.mean(axis=0).round(6).tolist() for a,v in total.items()}
    contrast = {}
    for name in EXCHANGE:
        kind = name.split('_')[0]
        contrast[name] = {}
        for ctrl in [*singles,name+'_matched',kind+'_single',kind+'_fixed','single_mean',
                     'uniform','wake','retain','pairs','dev','oracle']:
            diff = (total[name][:,1]-total[ctrl][:,1]).reshape(-1,2).mean(axis=1)
            q = np.percentile(diff[indices].mean(axis=1),[2.5,97.5])
            wdl = [int(np.sum(np.sign(diff)==s)) for s in [1,0,-1]]
            contrast[name][ctrl] = [float(diff.mean()),*q.tolist(),*wdl]
    return dict(totals=means,terminal=domains,paired=contrast)


def summary(path):
    book,models = {},set()
    digest = hashlib.sha256()
    with gzip.open(path,'rb') as f:
        first = next(f)
        digest.update(first)
        plans = json.loads(first)
        for line in f:
            digest.update(line)
            row = json.loads(line)
            d,i,b,a = [row[k] for k in ('domain','rep','budget','arm')]
            models.add((d,row['tag']))
            group = book.setdefault((d,i,b),{})
            assert a not in group and sum(row['allocation'])==b
            group[a] = row
    assert len(book)==4*256*3 and all(len(r)==21 for r in book.values())
    return dict(plans=plans,models=len(models),rows=21*len(book),sha256=digest.hexdigest(),
                data={str(b):panel(book,b) for b in STEPS})


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    result = summary(sys.argv[1])
    if '--verify' in sys.argv:
        assert result==json.loads((HERE/'results.json').read_text())
        print('ok')
    else:
        print(json.dumps(result,sort_keys=True,separators=(',',':')))
