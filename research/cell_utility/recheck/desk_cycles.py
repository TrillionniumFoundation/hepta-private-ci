"""Accept only edges on cycles of length at most a fixed radius."""
from itertools import combinations
import json
import sys
from .desk_graph import Node,need
from .desk_discover import play,build,ORDERS,NETWORKS


class Cyclic(Node):
    def __init__(self,scores,method):
        super().__init__(scores,"component")
        self.limit = {"triangle":3,"short":5}[method]
        self.raw = [set() for _ in range(60)]
        self.certified = set()
        self.applied = set()

    def learn(self,pair,forward):
        if pair in self.edges:
            return False
        x,y = pair
        need(0<=x<y<60,"id")
        self.edges.add(pair)
        if forward:
            self.pending.add(pair)
        def search(path):
            z = path[-1]
            if y in self.raw[z]:
                circuit = path+[y,x]
                for a,b in zip(circuit,circuit[1:]):
                    self.graph[a].add(b)
                    self.graph[b].add(a)
                    self.certified.add((min(a,b),max(a,b)))
                self.saved.clear()
            if len(path)<self.limit-1:
                for w in self.raw[z]:
                    if w!=y and w not in path:
                        search(path+[w])
        search([x])
        self.raw[x].add(y)
        self.raw[y].add(x)
        return True

    def decide(self,*card):
        a,key = super().decide(*card)
        if key:
            self.applied.update(p for p in combinations(key,2) if p in self.certified)
        return a,key


def trial(scores,g,stream,order,method,network,noise):
    stats = {}
    def record(nodes):
        stats["certified"] = sum(len(n.certified) for n in nodes)
        stats["applied"] = sum(len(n.applied) for n in nodes)
        stats["raw"] = sum(len(n.edges) for n in nodes)
        need(stats["applied"]<=stats["certified"]<=stats["raw"],"account")
    d = play(scores,g,stream,order,method,network,noise,Cyclic,record)
    if noise<2:
        need(not d["invalid"],"girth")
    d.update(stats)
    return d


def run(args):
    tables,g,stream = build(args)
    for name,s in tables.items():
        for o in ORDERS:
            for noise in range(3):
                for net in NETWORKS:
                    for m in ("triangle","short"):
                        k = f"{name}.{o}.{noise}.{net}.{m}"
                        yield k,trial(s,g,stream,o,m,net,noise)


if __name__=="__main__":
    print(json.dumps(dict(run(sys.argv[1:])),sort_keys=True,separators=(",",":")))
