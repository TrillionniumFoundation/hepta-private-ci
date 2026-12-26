"""Verify and call a separate checkout. No weights or reference source are vendored."""
import os
for k in ('MKL_NUM_THREADS','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[k] = '1'
from pathlib import Path
from hashlib import sha256
from dataclasses import dataclass
from collections import Counter
from itertools import permutations, product
import importlib.util
import json
import sys
import copy
import numpy as np

if not __debug__:
    raise RuntimeError('Enable invariant checks')
HERE = Path(__file__).resolve().parent
COMMIT = 'faa5fa4f7fc5c0d82a7a47895ad7521d9cbc40dd'
ROOT = Path(os.environ.get('LOOPED_WSP_ROOT', '/tmp/loop-wsp-faa5fa4f'))
WEIGHTS = ROOT/'weights'
PINS = json.loads((HERE.parent/'looped/pins.json').read_text())
assert PINS['repo']=='mbzuai-oryx/LoopedWSP' and PINS['commit']==COMMIT
assert sha256((HERE/'PROTOCOL.md').read_bytes()).hexdigest()==(
    'cc1c672992dbbf46360a3be6d7ed597a92c6e8758154b73049316c65d55720ca')
VERIFIED = {}
for k in ('run.py','networks/graph.json','networks/graph.npz','networks/chains.json','networks/chains.npz'):
    VERIFIED[k] = sha256((WEIGHTS/k).read_bytes()).hexdigest()
    assert VERIFIED[k] == PINS['sha256']['weights/'+k]
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('pinned_looped_forward', WEIGHTS/'run.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
TASKS = ('graph','chains')
NET = {k:runner.load(k) for k in TASKS}
for task,n in NET.items():
    cfg = n['cfg']
    assert cfg['max_new']==1 and cfg['mask']=='none' and not cfg['position_field']
    assert cfg['readout']=='last' and cfg['end_id'] is None
    assert all(runner.loops(cfg['loops'],i,i)==i for i in range(1,cfg['max_tokens']+1))


def digest(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def sources(*names):
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in ('source.py',*names)}


@dataclass
class Case:
    task: str
    text: str
    answer: int
    trace: dict
    depth: int
    family: str

    def ids(self):
        io = NET[self.task]['cfg']['io']
        toks = runner.prompt(self.task,io,self.text)
        ref = runner.truth(self.task,toks,io)
        assert ref == ('unreachable' if self.task=='graph' and self.answer==64 else str(self.answer))
        return toks


def graph(nodes, edges, src, dest, rng, family):
    assert 0 <= min(nodes) <= max(nodes) < 64 and len(set(nodes))==len(nodes)
    assert all(u!=v and u in nodes and v in nodes for u,v in edges)
    assert len(set(edges))==len(edges)
    d = {i:64 for i in nodes}
    d[src]=0
    # Synchronous min-plus relaxation over edges, not the runner's queue search.
    for _ in range(len(nodes)-1):
        nxt = d.copy()
        for u,v in edges:
            nxt[v] = min(nxt[v], d[u]+1)
        if d==nxt:
            break
        d = nxt
    words = [str(x) for x in nodes] + [f'{i}>{j}' for i,j in edges]
    rng.shuffle(words)
    prompt = ' '.join(words)+f' ? {src} {dest}'
    return Case('graph',prompt,d[dest],d,(d[dest]+2 if d[dest]<64 else 1),family)


def chain(variables, values, rng, family):
    assert len(set(variables))==len(variables)==len(values)
    assert max(variables)<64 and min(variables)>=0 and 0<=min(values)<=max(values)<100
    ops = [f'x{variables[0]} = {values[0]}']
    trace = {}
    for j,x in enumerate(variables):
        if j:
            diff = values[j]-values[j-1]
            assert 1<=abs(diff)<=9
            sign = '+' if diff>0 else '-'
            ops.append(f'x{x} = x{variables[j-1]} {sign} {abs(diff)}')
        trace[x] = (j+1,values[j])
    rng.shuffle(ops)
    trace[64] = (len(variables)+1,values[-1])
    return Case('chains','; '.join(ops)+f'; ? x{variables[-1]}',values[-1],trace,len(variables)+1,family)


def make_chain(n, rng, target=None, family='random'):
    ids = rng.permutation(64)[:n].tolist()
    values = [int(rng.integers(100)) if target is None else target]
    for _ in range(n-1):
        value = values[-1]
        choices = [v for v in range(max(0,value-9),min(100,value+10)) if v!=value]
        values.append(int(rng.choice(choices)))
    return chain(ids,values[::-1],rng,family)


def make_graph(n,rng,family='random'):
    ids = rng.permutation(64)[:n].tolist()
    if family=='path':
        edges = list(zip(ids[:-1],ids[1:]))
    elif family=='isolated':
        edges = list(zip(ids[:-2],ids[1:-1]))
    elif family=='jump':
        edges = list(zip(ids[:-1],ids[1:])) + [(ids[j],ids[j+2]) for j in range(n-2)]
    else:
        options = list(permutations(ids,2))
        edges = [options[j] for j in rng.permutation(len(options))[:round(1.5*n)]]
    return graph(ids,edges,ids[0],ids[-1],rng,family)


def suite(task):
    rng = np.random.default_rng(301796621)
    if task=='graph':
        sizes = [make_graph(n,rng,f) for n in range(2,65) for f in ('path','random')]
        nodes = [0,31,63]
        arcs = list(permutations(nodes,2))
        for bits in range(64):
            edges = [e for j,e in enumerate(arcs) if bits & (1<<j)]
            for i,j in product(nodes,repeat=2):
                sizes.append(graph(nodes,edges,i,j,rng,'three_nodes'))
        return sizes
    return [make_chain(n,rng) for n in range(1,65) for _ in range(2)] + [
        make_chain(1+v%64,rng,v,'every_value') for v in range(100)]


def subset(task, seed=301796851):
    rng = np.random.default_rng(seed)
    sizes = (2,4,8,16,32,64)
    if task=='graph':
        return [make_graph(n,rng,f) for n in sizes for f in ('path','isolated','jump','random')]
    return [make_chain(n,rng,t,'precision') for n in sizes for t in (0,1,99,None)]


def load_dense(task):
    arrays = {}
    with np.load(WEIGHTS/'networks'/(task+'.npz'),allow_pickle=False) as pack:
        for key in pack.files:
            if key.endswith('.shape'):
                name = key[:-6]
                t = np.zeros(tuple(pack[key]))
                idx = pack[name+'.idx']
                assert len(np.unique(idx))==len(idx)
                t.flat[idx] = pack[name+'.val']
                assert np.isfinite(t).all()
                arrays[name] = t
    return arrays


def altered(task, tensors):
    # Construct new in-memory sparse matrices accepted by the verified official runner.
    candidate = copy.deepcopy(NET[task])
    for address,value in tensors.items():
        idx = np.flatnonzero(value)
        sparse = runner.Sparse(value.shape,idx,value.flat[idx])
        layer, mat = address.split('.')
        candidate['layers'][int(layer[1:])][mat] = sparse
    return candidate


def official(case, net=None):
    net = NET[case.task] if net is None else net
    ids = case.ids()
    ans = runner.generate(net,ids)
    assert len(ans)==1
    return ans[0]
