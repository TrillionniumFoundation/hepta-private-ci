"""Common public representation. The planner has no world-owner labels or private function index."""
import collections
import hashlib
import json
import math
import os
import random

TRAIN=('statistics','counting','ordering')
TEST=('reductions','accumulations','slicing')
N_FEATURES=8

def encoded(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def digest(b):
    return hashlib.sha256(b).hexdigest()
def seed_from(seed,*names):
    return random.Random(hashlib.sha256(seed+encoded(names)).digest())
def save(path,value):
    b=encoded(value)+b'\n'
    with path.open('xb') as f:
        f.write(b);f.flush();os.fsync(f.fileno())
    return digest(b)
def open_value(path,pin=None):
    b=path.read_bytes()
    if pin is not None and digest(b)!=pin:raise ValueError('changed immutable input')
    return json.loads(b)
def key(x):return encoded(x).decode()
def features(args,outputs,query):
    groups=collections.defaultdict(list)
    for i,value in enumerate(outputs):groups[key(value)].append(i)
    n=len(outputs);counts=[len(ids) for ids in groups.values()]
    modal=sum(max(collections.Counter(key(query[i]) for i in ids).values()) for ids in groups.values())
    sep=sum(query[i]!=query[j] and outputs[i]!=outputs[j] for i in range(n) for j in range(i))
    diversity=len(set(args))
    return [-len(args),len(args),len(groups),-sum(t*t for t in counts),-max(counts),diversity,sep,modal]
def probe(order,world):
    return max(range(len(world['probes'])),key=lambda i:tuple(world['features'][i][k] for k in order)+(-i,))
def select_hypothesis(world,probe_index,actual):
    outputs=world['public_probe_table'][probe_index];survivors=[i for i,s in enumerate(outputs) if s==actual]
    if not survivors:raise ValueError('no consistent public hypothesis')
    q=world['public_query_table'];hist=collections.Counter(key(q[i]) for i in survivors)
    best=min(survivors,key=lambda i:(-hist[key(q[i])],i))
    return best,survivors
def proposed(operator,order,offset,limit):
    candidates=[]
    for step in range(len(operator)):
        feat=operator[(offset+step)%len(operator)]
        child=[feat]+[j for j in order if j!=feat]
        if child!=order:candidates.append(child)
        if len(candidates)==limit:return candidates
    raise ValueError('insufficient proposals')
