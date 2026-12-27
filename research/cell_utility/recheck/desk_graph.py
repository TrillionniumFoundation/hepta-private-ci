"""Local graph. No access to labels, episode order, catalog or feedback."""
from itertools import combinations, permutations
import struct


def need(ok,why):
    if not ok:
        raise ValueError(why)


HEADER = struct.Struct("<4sIHHI")
ORDERS = tuple(permutations(range(5)))


def encode(t,i,j,links):
    if not links:
        return b""
    return HEADER.pack(b"LNK1",t,i,j,len(links))+bytes(k for pair in sorted(links) for k in pair)


def decode(b,t,i,j):
    need(len(b)>16 and len(b)%2==0 and (len(b)-16)//2<=1770,"size")
    need(HEADER.unpack(b[:16])==(b"LNK1",t,i,j,(len(b)-16)//2),"route")
    pairs = list(zip(b[16::2],b[17::2]))
    need(pairs==sorted(set(pairs)) and all(x<y<60 for x,y in pairs),"pair")
    return pairs


class Node:
    def __init__(self,scores,method):
        need(len(scores)==60 and all(len(v)==5 for v in scores),"scores")
        self.scores = scores
        self.plain = [max(range(5),key=lambda a:r[a]-a*1e-10) for r in scores]
        self.method = method
        need(method in ("component","clique"),"rule")
        self.graph = [set() for _ in range(60)]
        self.edges = set()
        self.pending = set()
        self.saved = {}
        self.cache = {}
        self.circuits = [set() for _ in range(60)]

    def learn(self,pair,forward):
        if pair in self.edges:
            return False
        x,y = pair
        need(0<=x<y<60,"indices")
        self.graph[x].add(y)
        self.graph[y].add(x)
        self.edges.add(pair)
        if forward:
            self.pending.add(pair)
        if self.method=="component":
            self.saved.clear()
        else:
            # Only complete subgraphs containing the new edge can be born here.
            for tri in combinations(self.graph[x]&self.graph[y],3):
                if all(a in self.graph[b] for a,b in combinations(tri,2)):
                    key = tuple(sorted((x,y)+tri))
                    for i in key:
                        self.circuits[i].add(key)
        return True

    def group(self,x):
        if self.method=="clique":
            roots = self.circuits[x]
            return next(iter(roots)) if len(roots)==1 else ()
        if x in self.saved:
            return self.saved[x]
        seen,queue = {x},[x]
        while queue:
            for y in self.graph[queue.pop()]:
                if y not in seen:
                    seen.add(y)
                    queue.append(y)
        ids = tuple(sorted(seen)) if len(seen)==5 else ()
        for y in seen:
            self.saved[y] = ids
        return ids

    def decide(self,c,left,right):
        need(c in (0,1),"color")
        self.learn(tuple(sorted((left,right))),True)
        x = (left,right)[c]
        return self.answer(x)

    def answer(self,x):
        ids = self.group(x)
        if not ids:
            return self.plain[x],()
        if ids not in self.cache:
            def total(acts):
                return sum(self.scores[k][a] for k,a in zip(ids,acts))
            self.cache[ids] = max(ORDERS,key=total)
        return self.cache[ids][ids.index(x)],ids

    def pop(self):
        pending,self.pending = self.pending,set()
        return pending
