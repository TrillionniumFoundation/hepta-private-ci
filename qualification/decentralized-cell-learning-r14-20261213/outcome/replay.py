"""Matched, delayed reveal of archived simulator rewards. No online account access."""
import csv
import gzip
import hashlib
import json
import subprocess
import sys
from collections import defaultdict, Counter
from fractions import Fraction as F
from pathlib import Path
from statistics import mean

D = Path(__file__).resolve().parent
BASE = D.parents[1] / 'decentralized-cell-learning-r13-20261212' / 'organic'
PIN = 'd92229001ad574251e4696545abcae1e74c3edaf'
ARMS = 'cfmo'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def extract(repo):
    original = json.loads((BASE/'archive.json').read_text())['archives']
    split = (BASE/'split.json.gz').read_bytes()
    assert sha(split) == json.loads((BASE/'projection.json').read_text())['files']['split.json.gz']
    groups = json.loads(gzip.decompress(split))
    tasks, clusters, names, hashes = {}, {}, {}, {}
    criteria = defaultdict(set)
    for domain in ('airline', 'retail', 'telecom'):
        for letter in ARMS:
            key = domain+'_'+letter
            path = original['airline_'+letter]['path'].replace('_airline_', '_'+domain+'_')
            raw = subprocess.check_output(['git', '-C', repo, 'show', PIN+':'+path])
            hashes[path] = sha(raw)
            if key in original:
                assert hashes[path] == original[key]['sha256']
            z = json.loads(raw)
            episodes = z['simulations']
            for task in z['tasks']:
                criteria[domain, task['id']].add(sha(json.dumps(task['evaluation_criteria'],sort_keys=True).encode()))
            rows = [r for r in groups if r[:2] == [domain, letter]]
            assert len(episodes) == (456 if domain != 'airline' else 200)
            if rows:
                assert len(rows) == len(episodes)
            for n, e in enumerate(episodes):
                tag = domain, e['task_id']
                if rows:
                    g, q = rows[n][2:4]
                    assert names.setdefault(tag, q) == q
                    assert clusters.setdefault(q, g) == g
                    assert rows[n][6] == sum(m['role']=='user' for m in e['messages'][:-1])
                else:
                    assert domain == 'telecom'
                    q = sha(str(tag).encode())[:24]
                    names[tag] = q
                value = e['reward_info']['reward']
                assert value in (0, 1)
                arm = tasks.setdefault(q, {'domain':domain, 'results':{}})['results'].setdefault(letter,{})
                assert e['trial'] not in arm
                arm[e['trial']] = (int(value),sum(m['role']=='assistant' for m in e['messages']))
    assert len(set(names.values())) == len(names) == 278
    assert len(set(clusters.values())) == 87 and len(clusters) == 164
    for q, task in tasks.items():
        task['group'] = clusters.get(q)
        assert set(task['results']) == set(ARMS)
        for arm, trials in task['results'].items():
            assert set(trials) == set(range(4))
            task['results'][arm] = [trials[i] for i in range(4)]
    return dict(tasks=tasks, source_sha256=hashes, criteria_variants=dict(Counter(map(len, criteria.values()))))


def best(u):
    return max(range(4), key=lambda a:u[a])


def row(task):
    return [(F(sum(r for r,n in task['results'][a]),4),
             F(sum(min(n,64) for r,n in task['results'][a]),1024)) for a in ARMS]


def combine(items):
    return [[mean(t[a][k] for t in items) for k in (0,1)] for a in range(4)]


def value(pair):
    return pair[0] - pair[1]


def metrics(pairs):
    r,c = map(mean, zip(*pairs))
    return dict(reward=float(r), cost=float(c), utility=float(r-c), n=len(pairs))


def trial(archive, out):
    pool = defaultdict(list)
    extra = []
    for task in archive['tasks'].values():
        if task['group'] is None:
            extra.append(row(task))
        else:
            pool[task['group']].append(task)
    order = sorted(pool, key=lambda g:sha(('r14/'+g).encode()))
    domain = {g:pool[g][0]['domain'] for g in order}
    assert all(t['domain']==domain[g] for g in order for t in pool[g])
    sums = defaultdict(lambda: [F(0)]*4)
    stats = defaultdict(list)
    choices = []
    pairs = []
    for j,g in enumerate(order):
        d = domain[g]
        p = best(sums['all'])
        c = best(sums[d]) if d in sums else p
        # No outcomes from this group are given to either selector before its decision.
        obs = [row(t) for t in pool[g]]
        m = combine(obs)
        if j >= 16:
            choices.append(d[0]+ARMS[p]+ARMS[c])
            pairs.append([sha(('r14/'+g).encode()), 1-m[p][0], 1-m[c][0], m[p][1], m[c][1]])
            for k,a in [('parent',p),('candidate',c),*zip(ARMS,range(4))]:
                stats[k].append(m[a])
            stats['uniform'].append(list(map(mean,zip(*m))))
            stats['oracle'].append(list(map(mean,zip(*(max(o,key=value) for o in obs)))))
        for k in [d,'all']:
            sums[k] = [x+value(y) for x,y in zip(sums[k],m)]
    with (out/'paired.csv').open('w', newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow('cluster_id parent_loss candidate_loss parent_cost candidate_cost'.split())
        w.writerows(pairs)
    diffs = [p-c+pc-cc for _,p,c,pc,cc in pairs]
    return dict(archive=archive['criteria_variants'], tasks=len(archive['tasks']), clusters=len(pool),
                evaluated=len(pairs), choices=dict(Counter(choices)), changes=sum(x[1]!=x[2] for x in choices),
                win_tie_loss=[sum((z>0)-(z<0)==sgn for z in diffs) for sgn in [1,0,-1]],
                mean_gain=str(mean(diffs)), measures={k:metrics(v) for k,v in stats.items()},
                frozen_winner=ARMS[best(sums['all'])],
                telecom={k:metrics([x[a] for x in extra]) for a,k in enumerate(ARMS)},
                paired_sha256=sha((out/'paired.csv').read_bytes()))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('enable assertions')
    dest=Path(sys.argv[1])
    dest.mkdir(exist_ok=True,parents=True)
    if len(sys.argv)>2:
        panel=extract(sys.argv[2])
        (dest/'panel.json').write_text(json.dumps(panel,sort_keys=True,separators=(',',':'))+'\n')
    else:
        panel=json.loads((D/'panel.json').read_text())
    result=trial(panel,dest)
    (dest/'result.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps(result,sort_keys=True))
