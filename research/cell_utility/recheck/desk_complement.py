"""Explicit closed-set completion versus decisions on incomplete safe components."""
from itertools import permutations
import json
import sys
from .desk_direction import Directed,wire,parse
from .desk_graph import need
from .desk_discover import ORDERS,NETWORKS,build,play

PARTIAL = {k:tuple(permutations(range(5),k)) for k in (3,4)}


def complement(known,domain,closed):
    if not closed:
        return ()
    rest = set(domain)
    for g in known:
        need(len(g)==len(set(g))==5 and set(g)<=rest,"bad partition")
        rest.difference_update(g)
    return tuple(sorted(rest)) if len(rest)==5 else ()


class Incomplete(Directed):
    def __init__(self,scores,method):
        super().__init__(scores,"both")
        self.closed = method in ("fill","joint")
        self.partial = method in ("part","joint")
        self.words = set()
        self.small = {}
        self.partial_use = self.fill_use = self.local = 0
        self.first = {}
        self.version = None

    def parts(self):
        n = len(self.sym.certified)
        if self.version==n:
            return
        self.version = n
        todo = set(range(60))
        result = {}
        while todo:
            v = todo.pop()
            seen = {v}
            stack = [v]
            while stack:
                for w in self.sym.graph[stack.pop()]&todo:
                    todo.remove(w)
                    stack.append(w)
                    seen.add(w)
            key = tuple(sorted(seen))
            for x in seen:
                result[x] = key
        self.components = result
        known = set(v for v in result.values() if len(v)==5)
        self.rest = complement(known,range(60),self.closed and
                               max(map(len,result.values()))<=5)

    def group(self,x):
        self.parts()
        raw = self.components[x]
        return raw if len(raw)==5 else self.rest if x in self.rest else ()

    def decide(self,c,l,r):
        x,y = ((l,r),(r,l))[c]
        self.local += 1
        self.words.add(x)
        self.learn((x,y),True)
        ids = self.group(x)
        actual = self.components[x]
        if ids:
            if actual!=ids:
                self.fill_use += 1
                self.first.setdefault("fill",self.local)
                if ids not in self.sym.cache:
                    def total(acts):
                        return sum(self.sym.scores[i][a] for i,a in zip(ids,acts))
                    self.sym.cache[ids] = max(permutations(range(5)),key=total)
                return self.sym.cache[ids][ids.index(x)],ids
            return self.sym.answer(x)
        if self.partial and len(actual) in (3,4):
            self.partial_use += 1
            self.first.setdefault("part",self.local)
            if actual not in self.small:
                def score(acts):
                    return sum(self.sym.scores[i][a] for i,a in zip(actual,acts))
                self.small[actual] = max(PARTIAL[len(actual)],key=score)
            return self.small[actual][actual.index(x)],()
        return self.sym.plain[x],()


def trial(s,g,stream,o,method,net,n):
    extra = {}
    def audit(nodes):
        known = set(map(tuple,g))
        missing = sorted(set(range(60))-set().union(*(node.words for node in nodes)))
        partial_wrong = sum(not any(set(k)<=set(full) for full in known)
                            for node in nodes for k in node.small)
        extra.update(partial_wrong=partial_wrong,missing=missing,
                     used_part=sum(x.partial_use for x in nodes),used_fill=sum(x.fill_use for x in nodes),
                     first=[x.first for x in nodes],
                     empirical=sum(len(x.sym.group(i))==5 for x in nodes for i in range(60)))
    r = play(s,g,stream,o,method,net,n,Incomplete,audit,wire,parse)
    if n<3:
        need(not extra["partial_wrong"] and not r["invalid"],"group")
    keys = ("wins","calls","net","bytes","trace","invalid","resolved")
    return dict({k:r[k] for k in keys},**extra)


def run(args):
    heads,g,stream = build(args)
    for h in ("7.distinct","7.bp","4.ridge"):
        for o in ORDERS:
            for n in range(4):
                for net in NETWORKS:
                    for m in ("base","fill","part","joint"):
                        k = f"{h}.{o}.{n}.{net}.{m}"
                        yield k,trial(heads[h],g,stream,o,m,net,n)


if __name__=="__main__":
    print(json.dumps(dict(run(sys.argv[1:])),sort_keys=True,separators=(",",":")))
