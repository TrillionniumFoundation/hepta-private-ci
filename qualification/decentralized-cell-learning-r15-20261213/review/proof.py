"""A feedback-vertex-set formula and integer witnesses for complete Blocks World stacks."""
import csv
import hashlib
import heapq
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
R15 = Path(os.environ.get('R15', HERE.parent)).resolve()
sys.path.insert(0, str(R15/'student'))
from solver import problem, domain, bind, env_step
from panel import cases

if not __debug__:
    raise RuntimeError('assertions required')


def graph(obj, f, g):
    def path(rel, start):
        below = set()
        x = start
        while x in rel:
            x = rel[x]
            assert x not in below
            below.add(x)
        return below
    for rel in (f, g):
        assert set(rel) | set(rel.values()) <= set(obj)
        assert len(set(rel.values())) == len(rel)
    left = {x: path(f, x) for x in obj}
    right = {x: path(g, x) for x in obj}
    unstable = {x for x in obj if any(f.get(y) != g.get(y) for y in left[x] | {x})}
    return {x: {y for y in unstable if y in left[x] or x in right[y]
                or not left[x].isdisjoint(right[y])} for x in unstable}


def actions(obj, f, g, vertices, split):
    """Construct the first/last event DAG directly from immediate stack edges."""
    assert split <= vertices & set(f) & set(g)
    def first(x):
        return (x, 0)
    def last(x):
        return (x, int(x in split))
    events = set(map(first, vertices)) | set(map(last, vertices))
    after = {k: set() for k in events}
    above = {a:x for x,a in f.items()}
    for x in vertices:
        if x in split:
            after[first(x)].add(last(x))
        if f.get(x) in vertices:
            after[first(x)].add(first(f[x]))
        if g.get(x) in vertices:
            after[last(g[x])].add(last(x))
        elif x in g and g[x] in above:
            w = above[g[x]]
            assert w in vertices
            after[first(w)].add(last(x))
    degree = {k:0 for k in events}
    for links in after.values():
        for k in links:
            degree[k] += 1
    ready = [k for k in degree if degree[k] == 0]
    heapq.heapify(ready)
    out, s = [], dict(f)
    while ready:
        event = heapq.heappop(ready)
        x, stage = event
        childless = set(obj)-set(s.values())
        assert x in childless
        prior = s.pop(x, None)
        target = g.get(x) if event == last(x) else None
        assert prior != target
        out.append(('pick-up',(x,)) if prior is None else ('unstack',(x,prior)))
        if target is None:
            out.append(('put-down',(x,)))
        else:
            assert target in childless and target != x
            s[x] = target
            out.append(('stack',(x,target)))
        for nxt in after[event]:
            degree[nxt] -= 1
            if degree[nxt] == 0:
                heapq.heappush(ready,nxt)
    assert s == g and len(out) == 2*len(events)
    return out


def instances(root):
    folder = Path(root)/'classical/blocks'
    env = domain(folder/'domain.pddl')
    expected = {p.name for _,p in cases(root,'blocks')[8:]}
    with (R15/'compose/forest.csv').open() as data:
        for r in csv.DictReader(data):
            expected.remove(r['file'])
            obj, s, t = problem(folder/r['file'])
            def support(state):
                return {x[1]:x[2] for x in state if x[0]=='on'}
            f,g = support(s),support(t)
            def exact(rel):
                return {('on',x,y) for x,y in rel.items()} | {('ontable',x) for x in set(obj)-rel.keys()}
            assert s == exact(f) | {('handempty',)} | {('clear',x) for x in set(obj)-set(f.values())}
            if len(g) == len(obj)-1:
                assert t == {('on',x,y) for x,y in g.items()}
            else:
                assert t == exact(g) | {('handempty',)}
            assert (len(obj),len(obj)-len(g)) == (int(r['n']),int(r['roots']))
            yield r,obj,f,g,env,s,t
    assert not expected


def verify(root, create=False):
    path = HERE/'witnesses.json'
    if create:
        from generate import solve
        evidence = {}
    else:
        evidence = json.loads(path.read_text())
    count = improved = saved = feasible = multi = total = 0
    for row,obj,f,g,env,s,t in instances(root):
        count += 1
        edges = graph(obj,f,g)
        vertices = set(edges)
        loops = {x for x in vertices if x in edges[x]}
        assert len(vertices) == len(obj)-int(row['stable']) and len(loops) == int(row['forced_extra'])
        assert int(row['lower']) == 2*(len(vertices)+len(loops))
        if len(g) == len(obj)-1:
            cut,cycles = [],[]
        else:
            multi += 1
            file = row['file']
            if create:
                cut,cycles = solve(edges,loops)
            else:
                cut,cycles = evidence[file]['cut'], evidence[file]['cycles']
        # Independent lower bound: every indicated cycle consumes a distinct extra move.
        covered = loops.copy()
        for cycle in cycles:
            assert len(cycle) >= 2
            for x,y in zip(cycle, cycle[1:]+cycle[:1]):
                assert x not in covered and y in edges[x]
                covered.add(x)
        assert len(set(cut)-loops) == len(cycles) == len(cut)
        split = loops | set(cut)
        plan = actions(obj,f,g,vertices,split)
        for op,args in plan:
            s = env_step(bind(env[op],args),s)
        assert t <= s and ('handempty',) in s
        assert len(plan) == 2*(len(vertices)+len(loops)+len(cycles))
        old = int(row['executed_uncapped'])
        assert old >= len(plan)
        feasible += int(len(plan)<=256)
        assert row['under256']==('solved' if len(plan)<=256 else 'infeasible')
        if len(g)<len(obj)-1:
            entry = dict(cut=cut,cycles=cycles,length=len(plan),previous=old,
                         sha256=hashlib.sha256(repr(plan).encode()).hexdigest())
            if create:
                evidence[file] = entry
            else:
                assert entry == evidence[file]
            improved += old>len(plan)
            saved += old-len(plan)
            total += len(plan)
        else:
            assert old == len(plan)
    assert len(evidence) == multi
    if create:
        path.write_text(json.dumps(evidence, indent=1, sort_keys=True)+'\n')
    return dict(checked=count,multiple=multi,shorter=improved,saved=saved,optimal_multi_total=total,
                feasible=feasible,impossible=count-feasible)


if __name__ == '__main__':
    print(json.dumps(verify(sys.argv[1], '--generate' in sys.argv), sort_keys=True))
