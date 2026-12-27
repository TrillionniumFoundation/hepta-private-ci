"""Separate ordered co-occurrences from symmetric support and local assignment."""
from itertools import combinations
import json
import sys
from .desk_graph import Node, HEADER, need, encode, decode
from .desk_cycles import Cyclic
from .desk_discover import ORDERS,NETWORKS,build,play


def wire(t,i,j,pairs):
    return HEADER.pack(b"DRT1",t,i,j,len(pairs))+bytes(x for edge in sorted(pairs) for x in edge)


def parse(data,t,i,j):
    n = (len(data)-16)//2
    need(0<n<=3540 and len(data)==16+2*n and
         HEADER.unpack(data[:16])==(b"DRT1",t,i,j,n),"header")
    pairs = list(zip(data[16::2],data[17::2]))
    need(sorted(set(pairs))==pairs and all(x!=y and max(x,y)<60 for x,y in pairs),"pairs")
    return pairs


class Directed:
    def __init__(self,scores,method):
        self.method = method
        need(method in ("both","out","rescue"),"method")
        self.sym = Cyclic(scores,"triangle")
        self.any = Cyclic(scores,"triangle") if method=="rescue" else None
        self.weak = Node(scores,"component") if method=="out" else None
        self.undirected = [set() for _ in range(60)]
        self.edges = set()
        self.pending = set()

    def learn(self,pair,forward):
        if pair in self.edges:
            return False
        x,y = pair
        need(0<=min(x,y) and max(x,y)<60 and x!=y,"arc")
        self.edges.add(pair)
        if forward:
            self.pending.add(pair)
        key = tuple(sorted(pair))
        if (y,x) in self.edges:
            self.sym.learn(key,False)
        if self.any:
            self.any.learn(key,False)
        if self.weak:
            adj = self.undirected
            adj[x].add(y)
            adj[y].add(x)
            for z in adj[x]&adj[y]:
                ids = sorted((x,y,z))
                if all(any((a,b) in self.edges for b in ids) for a in ids):
                    for e in combinations(ids,2):
                        self.weak.learn(e,False)
        return True

    def pop(self):
        pending,self.pending = self.pending,set()
        return pending

    def graph(self,x):
        if self.weak:
            return self.weak
        if self.any and not self.sym.group(x):
            return self.any
        return self.sym

    def group(self,x):
        return self.graph(x).group(x)

    def decide(self,c,l,r):
        need(c in (0,1),"color")
        x,y = ((l,r),(r,l))[c]
        self.learn((x,y),True)
        return self.graph(x).answer(x)


def run(args):
    heads,g,stream = build(args)
    for name in ("7.distinct","7.bp","4.ridge"):
        for o in ORDERS:
            for n in range(4):
                for net in NETWORKS:
                    for method in ("both","out","rescue","triangle"):
                        key = f"{name}.{o}.{n}.{net}.{method}"
                        opts = (Cyclic,None,encode,decode) if method=="triangle" else (Directed,None,wire,parse)
                        r = play(heads[name],g,stream,o,method,net,n,*opts)
                        if method=="both" and n<3:
                            need(r["invalid"]==0,"one reciprocal bridge")
                        yield key,r


if __name__=="__main__":
    print(json.dumps(dict(run(sys.argv[1:])),sort_keys=True,separators=(",",":")))
