"""Cache each fixed parent's edit order. Check equality against every archived search."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from heapq import heapify,heappop
import json
from pathlib import Path
import sys

from gepa_native import Machine,verify_gepa
from gepa_search import METHODS,SEEDS,Search,decode
from sense_prepare import HERE,check,digest


class Indexed(Search):
    def __init__(self,*args):
        super().__init__(*args)
        self.pool = {}
        self.sizes = Counter()
        self.breakpoint = None
        self.occupancy = 0

    def edit(self,parent):
        if parent not in self.pool:
            cells = []
            for j,old in enumerate(parent):
                prior = self.catalog[j][old]
                for t,mask in enumerate(self.catalog[j]):
                    if t==old:
                        continue
                    self.costs["scans"] += 1
                    edited = parent[:j]+bytes((t,))+parent[j+1:]
                    if edited in self.seen:
                        continue
                    gain = prior.bit_count()-mask.bit_count()
                    repaired = (prior&~mask).bit_count()
                    cells.append((-gain,-repaired,sha256(bytes((self.seed,))+edited).digest(),edited))
            heapify(cells)
            self.pool[parent] = cells
            self.sizes["built"] += 1
            self.occupancy += len(cells)
            self.sizes["peak"] = max(self.sizes["peak"],self.occupancy)
        cells = self.pool[parent]
        while cells and cells[0][3] in self.seen:
            heappop(cells)
            self.occupancy -= 1
            self.sizes["removed"] += 1
        check(bool(cells),"edit count")
        self.pending[parent] = cells[0][3],-cells[0][0]
        return self.pending[parent]

    def select_candidate_idx(self,state):
        result = super().select_candidate_idx(state)
        candidates = list(map(decode,state.program_candidates))
        scores = [sum(self.seen[k][1]) for k in candidates]
        best = scores.index(max(scores))
        self.sizes["steps"] += 1
        self.sizes["changed"] += result!=best
        take = self.pending[candidates[best]][1]
        for i,k in enumerate(candidates):
            if i==best:
                continue
            self.sizes["challengers"] += 1
            more = self.pending[k][1]-take
            if more<=0:
                continue
            self.sizes["greater_gain"] += 1
            threshold = Fraction((scores[best]-scores[i])*self.v,more*10000)
            self.breakpoint = threshold if self.breakpoint is None else min(self.breakpoint,threshold)
        return result


def comparable(trial):
    return {**trial,"cost":{k:v for k,v in trial["cost"].items() if k!="scans"}}


def run(root,kernel,packet):
    framework,_ = verify_gepa(root)
    ref = json.loads((HERE/"gepa_A.json").read_bytes())
    setup = json.loads((HERE/"gepa_input_A.json").read_bytes())
    check(setup["packet"]==digest(packet),"A only")
    data = json.loads(packet.read_bytes())
    out = {}
    machine = Machine(kernel)
    try:
        for name,rows in data["groups"].items():
            store = {}
            for method in METHODS:
                counts = Counter()
                cutoff = None
                for seed in SEEDS:
                    engine = Indexed(rows,seed,machine,framework)
                    trial = engine.fit(method)
                    old = ref["results"][name][method][seed]
                    counts["old"] += old["cost"]["scans"]
                    counts["new"] += trial["cost"]["scans"]
                    counts["predictions"] += trial["cost"]["predictions"]
                    check(comparable(trial)==comparable(old),"proposals, scores, counts and retained rule")
                    peak = max(counts["peak"],engine.sizes["peak"])
                    counts.update(engine.sizes)
                    counts["peak"] = peak
                    if engine.breakpoint is not None:
                        cutoff = engine.breakpoint if cutoff is None else min(cutoff,engine.breakpoint)
                    counts["runs"] += 1
                store[method] = dict(counts,infimum=[cutoff.numerator,cutoff.denominator]
                                     if cutoff is not None else None)
            out[name] = store
    finally:
        machine.close()
    return dict(results=out,code={k:digest(HERE/k) for k in
        ("gepa_index.py","gepa_search.py","gepa_native.py","gepa_A.json","gepa_input_A.json")})


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
