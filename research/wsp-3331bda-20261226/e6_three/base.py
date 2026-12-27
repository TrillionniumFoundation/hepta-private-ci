"""Access only the public E6 development panel and already constructed readout records."""
from pathlib import Path
import sys
HERE_3=Path(__file__).resolve().parent
CORES=HERE_3.parent/'e6_readout_cores'
sys.path.insert(0,str(CORES))
from access import *
from exclusion import limits
from shared import present,F,Trace
from route import link
from frontier import index

assert OUT==CORES
assert digest(CORES/'four.json')=='0a9688450eeccbd6ed1e9bcebfc1bb6d22d30fe4ebd8a8b57bca42261cbb0735'
assert digest(CORES/'rebuilt.json')=='b0e35080c7c413524bacd81dbbd9d9ad04c1de362de69d67b0e6a1f8c5744c86'

SEED=11704391483
N_HOLD=768
def write3(name,x,mode):
    raw=(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    assert len(raw)<84000
    p=HERE_3/name
    if mode=='run':
        with p.open('xb') as f:f.write(raw)
    elif mode=='verify':
        assert p.read_bytes()==raw
    else:assert mode=='dev'
    print(name,len(raw),tag(x),flush=True)
def read3(name):
    return json.loads((HERE_3/name).read_text())

def vectors(name):
    if name=='partial':
        group=read('partial.json')['bank']
    elif name in ('four','rebuilt'):
        group=get(name+'.json')
    elif name=='supported':group=read('supported_4.json')
    else:group=read3(name+'.json')['parts']
    return [rawdelta(r) for r in group]

def player(y):
    return reload_actor(y.reshape(4,49))

def coverage(tasks,X):
    ids=[[] for _ in X]
    masks=[]
    for t in tasks:
        masks.append(0)
    for k,x in enumerate(X):
        a,receipt=player(x)
        for j,t in enumerate(tasks):
            if physical(t.p,a,t.tree) is not None and check_gap(t,a)>=F(GAP):
                masks[j]|=1<<k
    for j,m in enumerate(masks):
        if m:ids[(m&-m).bit_length()-1].append(j)
    return ids,masks

def evidence(tasks,X):
    ids,masks=coverage(tasks,X)
    keep=[(i,t) for i,t in enumerate(tasks) if masks[i]]
    group={i:j for j,(i,t) in enumerate(keep)}
    positions=[[group[i] for i in g] for g in ids]
    parts=certificate([t for i,t in keep],positions,X)
    return dict(n=len(tasks),hit=len(keep),masks=masks,parts=parts,
                keys=tag([t.key for t in tasks]))
def report(obj):
    print('receipt',obj['hit'],[t['n'] for t in obj['parts']],
        [round(t['archive']['l2'],8) for t in obj['parts']],
        min(t['fp'] for t in obj['parts']),flush=True)
