"""Project pinned, public telecom trajectories onto a separate binary-query vocabulary."""
from pathlib import Path
import os,sys,hashlib,json
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS'):
    os.environ[name]='1'
import numpy as np
HERE=Path(__file__).resolve().parent

def sibling(n,suffix):
    root=HERE.parents[1]/f'decentralized-cell-learning-r{n}-{suffix}'
    return root if root.is_dir() else (HERE.parent/f'r{n}').resolve()

R14=sibling(14,'20261213')
R15=sibling(15,'20261213')
TELE=HERE.parent/'telecom' if (HERE.parent/'telecom').exists() else HERE.parent/'r20'/'telecom'
sys.path[:0]=[str(TELE),str(R14/'shadow')]
from world import ACTIONS,Suite,M,fetch,project,observe,act
from learn import records
from repair import features
from node import digest as r14_digest

SENSORS=('air','missing','mobile','phone_roaming','mode','saver','wifi','vpn','apn','mmsc','sms',
         'storage','line_roaming','exhausted','abroad','data','mms','service','service_on','active','locked')
INTERACTIONS=(('air',),('missing','locked'),('mobile','data','mms'),('phone_roaming','abroad'),
              ('saver','data'),('wifi','mms'),('vpn',),('mode','data'),('sms','mms'),('storage','mms'),
              ('line_roaming','abroad'),('exhausted',),('apn','mmsc'),('apn','mmsc'))
FLAGS=['sensor_'+s for s in SENSORS]+['ask_'+s for s in ACTIONS]+[
    f'ask_{j}_and_{s}' for j,terms in enumerate(INTERACTIONS) for s in terms]
assert len(FLAGS)==61 and len(ACTIONS)==len(INTERACTIONS)==14
WORDS=dict(flags=FLAGS,actions=['wait','include']+[f'unused_{j}' for j in range(2,27)])
def fingerprint(z):
    return hashlib.sha256(json.dumps(z,sort_keys=True,separators=(',',':')).encode()).hexdigest()
SCHEMA=fingerprint(WORDS)
DOMAIN='telecom.initial.action-presence.fourteen.v1'
def bound(m):
    return fingerprint([DOMAIN,SCHEMA,m]) if m else None

def state(s,k):
    f=features(s.goal(k),observe(s.reset(k)))
    assert tuple(f)==SENSORS
    return ''.join(str(int(f[i])) for i in SENSORS)

def queries(z):
    assert len(z)==21 and set(z)<=set('01')
    out=[]
    for i in range(14):
        ask=''.join(str(int(j==i)) for j in range(14))
        terms=''.join(z[SENSORS.index(s)] if i==j else '0' for j,group in enumerate(INTERACTIONS) for s in group)
        out.append(z+ask+terms)
    assert len(set(out))==14 and all(len(q)==61 for q in out)
    return out

def vector(y):
    return ''.join(map(str,y))

def matrix(z):
    return np.array([list(map(int,q))+[1] for q in queries(z)],dtype='i8')

def history(s):
    # Use the existing projector verbatim, then align assistant-message counts by a second pass.
    rows=records(s)
    idx={k:i for i,k in enumerate(s.groups['train'])}
    trace=[]
    for j,path in enumerate(sorted(p for p in M if '/results/' in p)):
        counters={}
        for sim in json.loads(fetch(s.repo,path))['simulations']:
            if sim['task_id'] not in idx:continue
            i=idx[sim['task_id']]
            cnt=counters[i]=counters.get(i,0)+1
            r=rows[len(trace)]
            calls={project(t['name'],t['arguments']) for m in sim['messages'] for t in (m.get('tool_calls') or ())}
            assert (i,j,int(sim['reward_info']['reward']==1))==(r['i'],r['source'],r['ok'])
            assert r['y']==[int(a in calls) for a in ACTIONS]
            turns=sum(m['role']=='assistant' for m in sim['messages'])
            trace.append(dict(**r,turns=turns,trial=cnt-1))
    assert len(trace)==len(rows)==1184
    assert len({(r['source'],r['i'],r['trial']) for r in trace})==1184
    return trace

def dataset(repo):
    s=Suite(repo)
    x=[state(s,k) for k in s.groups['train']]
    xt=[state(s,k) for k in s.groups['test']]
    batches={}
    for i,z in enumerate(x):batches.setdefault(z,[]).append(i)
    order=sorted(batches,key=lambda z:fingerprint(['arrival.v1',z]))
    assert len(order)==68 and len(xt)==40
    rows=history(s)
    shards={}
    for r in rows:shards.setdefault((r['source'],r['i']),[]).append(r)
    assert len(shards)==296 and all(len(v)==4 for v in shards.values())
    return s,x,xt,[(z,batches[z]) for z in order],shards

def events(z,batch):
    ev,fb=[],[]
    for r in batch:
        episode=(r['source']*74+r['i'])*4+r['trial']
        anchor=14*episode
        for j,(q,y) in enumerate(zip(queries(z),r['y'])):
            ev.append(dict(id=anchor+j,episode=episode if not j else None,flags=q,action=WORDS['actions'][y]))
        fb.append(dict(anchor=anchor,success=r['ok'],turns=min(64,r['turns'])))
    return ev,fb

if __name__=='__main__':
    print(json.dumps(WORDS,indent=2,sort_keys=True))
