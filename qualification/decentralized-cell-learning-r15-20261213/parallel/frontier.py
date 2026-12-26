"""Shortest certificate for each observation set under the positive STRIPS fitter."""
from collections import Counter
from functools import lru_cache
from itertools import product
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'focus'))
from proof import (D,World,DOMAINS,problem,ground,applicable,env_step,lift,
                   fit,collect,encode,receive,fingerprint,PIN)
from compose import source


class Pool:
    def __init__(self,base,d):
        self.w = World(base,d)
        self.d = d
        _,_,self.target,_ = source(base,d)
        arch = json.loads((D/'results.json').read_text())['panel'][d]['models']
        assert fingerprint(self.target) in arch
        self.tasks = [problem(p) for _,p in self.w.files[:8]]
        self.start = self.w.states = [s for _,s,_ in self.tasks]
        self.ids = {k:j for j,k in enumerate(self.w.symbols)}
        self.full = (1<<len(self.ids))-1
        self.common = {}
        self.visits = 0
        self.ground = [list(ground(self.w.env,obj,s)) for obj,s,_ in self.tasks]

    def menu(self,j,s):
        return [(a,s,t) for a,r in self.ground[j] if applicable(r,s) and (t:=env_step(r,s))!=s]

    def legal(self,j,s):
        # The public simulator filters no-op choices. The controller sees keys only.
        return {a:r for a,r in self.ground[j] if applicable(r,s)
                and (not r.add<=s or bool((r.delete-r.add)&s))}

    def wire(self,j,s):
        return encode(list(self.legal(j,s)),self.ids,s)

    def evidence(self,e):
        (a,args),s,t = e
        f = self.target[a]
        pre = lift(s,args)
        assert f.pre<=pre and lift(t-s,args)==f.add and lift(s-t,args)==f.delete
        self.visits += 1
        if pre==f.pre:
            return 1<<self.ids[a]
        extra = pre-f.pre
        self.common[a] = self.common.get(a,extra)&extra
        assert self.common[a]
        return 0

    def bfs(self,j):
        initial = (self.start[j],0)
        seen,layer,cost = {initial},{initial},{0:0}
        depth = 0
        while self.full not in cost:
            depth += 1
            assert layer
            nxt = set()
            for s,mask in layer:
                for event in self.menu(j,s):
                    new = mask | self.evidence(event)
                    state = event[2],new
                    cost.setdefault(new,depth)
                    if state not in seen:
                        nxt.add(state)
                        seen.add(state)
            layer = nxt
        return cost


def minimum(tables,indices,caps,full):
    dp = {0:0}
    for j,cap in zip(indices,caps,strict=True):
        nxt = {}
        for a,c in dp.items():
            for b,k in tables[j].items():
                if k<=cap:
                    nxt[a|b] = min(nxt.get(a|b,1000),c+k)
        dp = nxt
    return dp.get(full)


def limits(w):
    tables = []
    for j in range(8):
        tables.append(w.bfs(j))
    single = [x[w.full] for x in tables]

    @lru_cache(None)
    def pareto(group):
        path = []
        for t in range(1,max(single)+1):
            n = minimum(tables,group,[t]*4,w.full)
            if n is not None and (not path or n<path[-1][1]):
                path.append((t,n))
        assert path and path[-1][1]==min(single[j] for j in group)
        return tuple(path)

    hist = {}
    for ids in product(range(8),repeat=4):
        path = pareto(tuple(sorted(ids)))
        key = ' '.join(f'{depth}/{cost}' for depth,cost in path)
        hist.setdefault(len(set(ids)),Counter())[key] += 1
    return tables,single,hist
