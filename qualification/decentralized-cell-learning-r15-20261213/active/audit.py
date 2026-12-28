"""Verify original-run identities. Report repeated walks rather than repeated task counts."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
from statistics import mean
import sys

HERE = Path(__file__).resolve().parent
DOMAINS = ('blocks','ferry','gripper','miconic')
SECTIONS = {'original':[0], 'development':range(1,33), 'next':range(33,65)}
STEPS = (16, 32, 64)


def metrics(row):
    a, x, y, b, u, v = row['result']
    return (a,b,a-(x+8*y)/16384,b-(u+8*v)/16384,row['corrected'][3],row['names'],
            row['same'],row['exact'],row['composition'],sum(q>0 for q in row['allocation']))


def vector(values, op):
    return tuple(op(x) for x in zip(*values,strict=True))


def select(rows, wide):
    values = {a:metrics(x) for a,x in rows.items()}
    arms = list('0123')
    values['single_mean'] = vector([values[a] for a in arms],mean)
    values['dev'] = values[max(arms,key=lambda a: rows[a]['dev'])]
    values['dev64'] = values[max(arms,key=lambda a: wide[a]['dev'])]
    values['oracle'] = max([values[a] for a in arms],key=lambda x:x[3])
    return values


def run(book, reps, budget):
    parts = {d:[] for d in DOMAINS}
    for d in DOMAINS:
        for rep in reps:
            rows = book[d,rep,budget]
            parts[d].append(select(rows,book[d,rep,64]))
        if len(reps) > 1:
            for a in ('wake','retain'):
                def count(k):
                    return Counter(tuple(book[d,r,budget][k]['allocation']) for r in reps)
                assert count(a) == count(a+'_matched')
    keys = parts['blocks'][0]
    total = {k:[vector([parts[d][i][k] for d in DOMAINS],sum) for i in range(len(reps))]
             for k in sorted(keys)}
    by_domain = {d:{a:mean(item[a][1] for item in records) for a in keys}
                 for d,records in parts.items()}
    aggregates = {a:[round(x,5) for x in vector(v,mean)] for a,v in total.items()}
    bounds = {d:[sum(book[d,r,budget]['uniform'][k] <= budget for r in reps)
                 for k in ('min_names','min_model')] for d in DOMAINS}
    comparisons = {}
    if len(reps)>1:
        rng = random.Random(143)
        indices = [rng.choices(range(len(reps)), k=len(reps)) for _ in range(5000)]
        for arm in ('retain','wake'):
            comparisons[arm] = {}
            x = total[arm]
            for a in ('uniform','single_mean','dev','dev64','oracle','pairs',arm+'_matched'):
                delta = [i[1]-j[1] for i,j in zip(x,total[a],strict=True)]
                boot = sorted(sum(delta[k] for k in ix)/len(ix) for ix in indices)
                comparisons[arm][a] = [mean(delta),boot[124],boot[4874],
                                       sum(y>0 for y in delta),delta.count(0),sum(y<0 for y in delta)]
    return dict(totals=aggregates, terminal=by_domain, feasible=bounds, paired=comparisons)


def summary(rows):
    old = json.loads((HERE.parent/'student'/'results.json').read_text())
    book, model_keys = {}, set()
    for row in rows:
        d, r, n, a = (row[k] for k in ('domain','rep','budget','arm'))
        model_keys.add((d,row['tag']))
        bucket = book.setdefault((d,r,n),{})
        assert a not in bucket and sum(row['allocation'])==n
        bucket[a] = row
        if a not in ('menu','pairs'):
            assert row['min_names'] <= row['min_model']
            if row['same']:
                assert row['min_model'] <= n
            if row['names']:
                assert row['min_names'] <= n
    assert len(book) == 4 * 65 * 3 and all(len(group)==18 for group in book.values())
    for n in STEPS:
        for arm,key in [('uniform','candidate' if n==64 else f'mix{n}'),
                        ('solo','parent' if n==64 else f'solo{n}')]:
            batch = [book[d,0,n][arm if arm=='uniform' else str(old['fit'][d]['winner'])]
                     for d in DOMAINS]
            result = vector([r['result'] for r in batch], sum)
            orig = old['registered'][key]
            assert result[:3] == (orig['status']['success'],orig['expanded'],orig['calls'])
            assert sum(r['cases'] for r in batch)==123 and sum(r['allcases'] for r in batch)==127
    digest = hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return dict(rows=len(rows), models=len(model_keys), digest=digest,
                sections={name:{str(n):run(book,r,n) for n in STEPS}
                          for name,r in SECTIONS.items()})


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    with open(sys.argv[1]) as logs:
        result = summary([json.loads(s) for s in logs])
    if '--verify' in sys.argv:
        assert result == json.loads((HERE/'results.json').read_text())
        print('ok')
    else:
        print(json.dumps(result, sort_keys=True, separators=(',',':')))
