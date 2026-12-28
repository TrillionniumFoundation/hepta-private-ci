"""Exploratory after observing the 40-case panel. No oracle information at inference."""
import run
import collections
from itertools import combinations
from pathlib import Path
import argparse, json, hashlib
import numpy as np
from world import ACTIONS, Suite, observe, act, READS
from learn import records

def features(goal, z):
    # Sensors in their public order. No task identity, hidden state or target.
    net = z['check_network_status']
    apn = z['check_apn_settings']
    return dict(air='Airplane Mode: ON' in net, missing='No SIM card' in z['check_sim_status'],
        mobile='Mobile Data Enabled: Yes' in net, phone_roaming='Data Roaming Enabled: Yes' in net,
        mode='2g_only' in z['check_network_mode_preference'],
        saver=' is ON' in z['check_data_restriction_status'],
        wifi='turned ON' in z['check_wifi_calling_status'],
        vpn='VPN is ON' in z['check_vpn_status'],
        apn='Name: broken' in apn, mmsc='Not Set' in apn,
        sms='sms' in z['check_app_permissions'], storage='storage' in z['check_app_permissions'],
        line_roaming=z['line'][0], exhausted=z['exhausted'], abroad=goal[1],
        data=goal[0]=='data', mms=goal[0]=='mms', service=goal[0]=='service',
        service_on='Connection: connected' in net, active='ACTIVE' in z['line'][1],
        locked='locked' in z['check_sim_status'])

def execute(w, seq):
    for i in seq:
        act(w,ACTIONS[i])

def reduce_train(s, rows):
    # Only actions seen in a successful training trajectory. Search for
    # a deletion-minimal, still successful subsequence of a canonical proposal.
    train = s.groups['train']
    candidates = collections.defaultdict(set)
    for r in rows:
        if r['ok']:
            candidates[r['i']].add(tuple(i for i,b in enumerate(r['y']) if b))
    clean = {}
    queries = 0
    costs = 0
    for i,cs in sorted(candidates.items()):
        k = train[i]
        cache = {}
        def wins(seq):
            nonlocal queries, costs
            if seq not in cache:
                w = s.reset(k)
                execute(w,seq)
                cache[seq] = s.score(w,k)
                queries += 1
                costs += len(seq)
            return cache[seq]
        for seq in sorted(cs,key=lambda x:(len(x),x)):
            if not wins(seq):
                continue
            while True:
                old = seq
                for j in reversed(seq):
                    alt = tuple(v for v in seq if v!=j)
                    if wins(alt):
                        seq = alt
                if old==seq:break
            assert wins(seq) and not any(wins(tuple(v for v in seq if v!=j)) for j in seq)
            clean[i]=[int(j in seq) for j in range(len(ACTIONS))]
            break
    return clean,dict(with_success=len(candidates),usable=len(clean),trials=queries,actions=costs)

def fit(x,y):
    # Every output represents a constant, literal, two-way AND, or two-way OR.
    n,p = x.shape
    literals = [(j,b) for j in range(p) for b in (0,1)]
    values = [np.zeros(n,bool),np.ones(n,bool)]
    tests = [('const',0),('const',1)]
    for i,a in enumerate(literals):
        values.append(x[:,a[0]]==a[1])
        tests.append(('one',a))
    for a,b in combinations(literals,2):
        if a[0]==b[0]:continue
        u,v = x[:,a[0]]==a[1],x[:,b[0]]==b[1]
        values.extend([u&v,u|v])
        tests.extend([('and',a,b),('or',a,b)])
    err = (np.stack(values)[:,:,None]!=y[None,:,:]).sum(axis=1)
    idx = err.argmin(axis=0)
    return [tests[i] for i in idx],err.min(axis=0).tolist()

def predict(z,rules):
    ret=[]
    for i,(op,*a) in enumerate(rules):
        if op=='const':
            yes=a[0]
        else:
            res=[z[j]==v for j,v in a]
            yes=any(res) if op=='or' else all(res)
        if yes:ret.append(i)
    return ret

def derive(s):
    rows=records(s)
    clean,info=reduce_train(s,rows)
    obs=[features(s.goal(k),observe(s.reset(k))) for k in s.groups['train']]
    x=np.array([list(u.values()) for u in obs],int)
    models={}
    def train(name, pairs):
        indices,y=zip(*pairs)
        r,err=fit(x[list(indices)],np.array(y))
        models[name]=dict(n=len(y),errors=err,rules=r)
    train('clean',sorted(clean.items()))
    train('raw',[(r['i'],r['y']) for r in rows if r['ok']])
    train('shuffled',zip(sorted(clean),np.random.default_rng(702).permutation([clean[i] for i in sorted(clean)])))
    for j in range(4):
        train('raw'+str(j),[(r['i'],r['y']) for r in rows if r['ok'] and r['source']==j])
    return dict(features=list(obs[0]),actions=list(ACTIONS),info=info,models=models)

def student(rules):
    def apply(w,goal):
        z=list(features(goal,observe(w)).values())
        seq=predict(z,rules)[:12]
        execute(w,seq)
        return [ACTIONS[i] for i in seq],len(READS)+2
    return apply

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('repo')
    p.add_argument('output',type=Path)
    a=p.parse_args()
    a.output.mkdir(exist_ok=True,parents=True)
    s=Suite(a.repo)
    m=derive(s)
    (a.output/'policy.json').write_text(json.dumps(m,indent=2,sort_keys=True)+'\n')
    print(m['info'],m['models']['clean'],flush=True)
    extra={k:student(v['rules'])for k,v in m['models'].items()}
    results=run.evaluate(s,{}, {}, ['test','extra'],a.output,extra)
    (a.output/'sparse.json').write_text(json.dumps(results,indent=2,sort_keys=True)+'\n')
