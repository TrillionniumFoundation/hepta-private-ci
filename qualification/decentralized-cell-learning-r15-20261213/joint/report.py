"""Count terminal outcomes, local optimality and pairwise contrasts."""
import gzip
import hashlib
import json
from pathlib import Path
import sys
import numpy as np

from joint import REPS, STEPS, DOMAINS


def metrics(row):
    a,x,y,b,u,v = row['result']
    return [a,b,a-(x+8*y)/16384,b-(u+8*v)/16384,row['names'],row['seen'],
            row['bound'],row['greedy'],row['hia']]


def sample(book,b):
    scores = []
    for d in DOMAINS:
        for i in REPS:
            group = book[d,i,b]
            v = {a:metrics(r) for a,r in group.items()}
            v['single_mean'] = np.mean([v[a] for a in '0123'],axis=0)
            v['dev'] = v[max('0123',key=lambda a:group[a]['dev'])]
            v['oracle'] = max([v[a] for a in '0123'],key=lambda x:x[3])
            scores.append(v)
    counts,domains,paired = {},{},{}
    for a in sorted(scores[0]):
        x = np.array([row[a] for row in scores]).reshape(len(DOMAINS),len(REPS),-1)
        counts[a] = x.sum(axis=0)
        domains[a] = x[:,:,1].mean(axis=1).tolist()
    rng = np.random.default_rng(159)
    ix = rng.integers(0,len(REPS),(5000,len(REPS)))
    for a in ('optimal','greedy','blind'):
        paired[a] = {}
        for k in sorted(counts):
            if k==a:
                continue
            delta = counts[a][:,1]-counts[k][:,1]
            q = np.percentile(delta[ix].mean(axis=1),[2.5,97.5])
            wdl = [int(sum(np.sign(delta)==z)) for z in (1,0,-1)]
            paired[a][k] = [float(delta.mean()),*q.tolist(),*wdl]
    return dict(totals={a:v.mean(axis=0).round(6).tolist() for a,v in counts.items()},
                terminal=domains,paired=paired,
                perfect={a:int(sum(v[:,1]==123)) for a,v in counts.items()})


def summary(path):
    h = hashlib.sha256()
    book,models,words,calls = {},set(),set(),0
    with gzip.open(path,'rb') as f:
        line = next(f)
        h.update(line)
        meta = json.loads(line)
        for line in f:
            h.update(line)
            batch = json.loads(line)
            words.update(batch['words'])
            for row in batch['records']:
                d,i,b,a = [row[k] for k in ('d','r','b','a')]
                models.add((d,row['tag']))
                g = book.setdefault((d,i,b),{})
                assert a not in g and d==batch['d']
                if a=='optimal':
                    assert row['seen']==row['bound']>=row['greedy']
                if b==64:
                    calls += row['hia']
                g[a] = row
    assert len(book)==4*len(REPS)*len(STEPS) and all(len(g)==11 for g in book.values())
    return dict(records=11*len(book),models=len(models),sha256=h.hexdigest(),kernel=meta,
                calls=calls,words=len(words),sections={str(b):sample(book,b) for b in STEPS})


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    result = summary(sys.argv[1])
    if '--verify' in sys.argv:
        assert json.loads(Path(__file__).with_name('results.json').read_text())==result
        print('ok')
    else:
        print(json.dumps(result,sort_keys=True,separators=(',',':')))
