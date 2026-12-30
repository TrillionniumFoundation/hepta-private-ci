"""A state-conditional, multi-output policy learned from public assistant+user action bags."""
from collections import Counter
import numpy as np
from world import ACTIONS, M, fetch, project, json, observe

def atoms(goal, z):
    f = {'goal:'+goal[0], 'abroad:'+str(goal[1])}
    for k,v in z.items():
        if k=='check_app_permissions':
            for p in ('storage','sms'):
                f.add(p+':'+str(p in v))
        elif k=='line':
            f.add('roaming:'+str(v[0]))
            f.add('status:'+v[1])
        else:
            for line in str(v).splitlines():
                f.add(k+':'+line)
    return f

def encode(keys, f):
    x = np.zeros(len(keys)+1)
    for k in f:
        if k in keys:
            x[keys[k]] = 1
    x[-1] = 1
    return x

def records(s):
    train = s.groups['train']
    idx = {k:i for i,k in enumerate(train)}
    out = []
    sources = sorted(p for p in M if '/results/' in p)
    for j,p in enumerate(sources):
        count = Counter()
        for a in json.loads(fetch(s.repo,p))['simulations']:
            if a['task_id'] not in idx:
                continue
            i = idx[a['task_id']]
            count[i] += 1
            found = set()
            for m in a['messages']:
                for t in m.get('tool_calls') or []:
                    name = project(t['name'],t['arguments'])
                    if name:
                        found.add(name)
            out.append(dict(i=i,source=j,ok=int(a['reward_info']['reward']==1),
                            y=[int(k in found) for k in ACTIONS]))
        assert count == Counter({i:4 for i in idx.values()})
    return out

def observations(s):
    obs = [atoms(s.goal(k), observe(s.reset(k))) for k in s.groups['train']]
    keys = {k:i for i,k in enumerate(sorted(set.union(*obs)))}
    return keys, np.stack([encode(keys,x) for x in obs])

def stats(x,y):
    return x.T@x,x.T@y

def fit(rows,x,random=False):
    a = x[[r['i'] for r in rows]]
    y = np.array([r['y'] for r in rows],float)
    if random:
        y = np.random.default_rng(2014).permutation(y)
    g,t = stats(a,y)
    w = np.linalg.solve(g + 2*np.eye(g.shape[0]),t)
    return w

def build(s):
    keys,x = observations(s)
    r = records(s)
    ok = [e for e in r if e['ok']]
    models = {'all':fit(r,x),'win':fit(ok,x),'shuffle':fit(ok,x,True),
              'prior':np.zeros((x.shape[1],len(ACTIONS)))}
    models['prior'][-1] = np.mean([e['y'] for e in ok],axis=0)
    shards = []
    for j in range(4):
        sub = [e for e in ok if e['source']==j]
        models['teacher'+str(j)] = fit(sub,x)
        shards.append(stats(x[[e['i'] for e in sub]],np.array([e['y'] for e in sub])))
    g,t = (sum(a) for a in zip(*shards))
    assert np.array_equal(np.linalg.solve(g+2*np.eye(len(g)),t),models['win'])
    return keys, models, dict(total=len(r),successful=len(ok),tasks=len(set(e['i']for e in ok)),
         success_by_source=[sum(e['source']==j for e in ok) for j in range(4)],
         distinct_states=len(set(map(tuple,x))),width=x.shape[1],outputs=len(ACTIONS),
         additive_fit=True)
