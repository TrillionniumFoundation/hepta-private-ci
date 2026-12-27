"""Decide only when every completion gives the same full assignment to a word."""
from itertools import combinations
from math import comb
import json
import sys
import numpy as np
from .desk_columns import PERM,assign
from .desk_complement import Incomplete
from .desk_direction import wire,parse
from .desk_discover import play,build,NETWORKS,ORDERS
from .wide_peer import need


def candidates(blocks,x):
    # Input comes from the partition of the certified graph.
    owner = next(b for b in blocks if x in b)
    singles = sorted(b[0] for b in blocks if len(b)==1)
    partial = sorted(b for b in blocks if len(b) in (3,4))
    count = len(singles)
    surplus = count-sum(5-len(b) for b in partial)
    if surplus<0 or surplus%5 or any(len(b) not in (1,3,4,5) for b in blocks):
        return 0,iter(())
    if len(owner)>1:
        d = 5-len(owner)
        return comb(count,d),(tuple(sorted(owner+t)) for t in combinations(singles,d))
    available = [v for v in singles if v!=x]
    n = sum(comb(len(available),4-len(b)) for b in partial)
    if surplus:
        n += comb(len(available),4)

    def groups():
        for b in partial:
            for t in combinations(available,4-len(b)):
                yield tuple(sorted(b+t+(x,)))
        if surplus:
            for t in combinations(available,4):
                yield tuple(sorted(t+(x,)))
    return n,groups()


def agreed(scores,x,groups):
    # Batches are bounded independently of vocabulary size.
    fixed = None
    assignments = 0
    i = 0
    while i<len(groups):
        chunk = groups[i:i+(8 if i==0 else 128)]
        idx = np.asarray(chunk,dtype=np.intp)
        values = scores[idx[:,None,:],PERM[None,:,:]].sum(axis=2)
        plan = PERM[values.argmax(1)]
        answers = plan[idx==x]
        need(len(answers)==len(chunk),"membership")
        assignments += len(chunk)
        if fixed is None:
            fixed = int(answers[0])
        if any(a!=fixed for a in answers):
            return None,assignments
        i += len(chunk)
    return fixed,assignments


class Forced(Incomplete):
    def __init__(self,scores,method):
        super().__init__(scores,"fill")
        self.search = method=="all"
        self.score = np.asarray(scores)
        self.past = None
        self.history = {}
        self.cert = {}
        self.tally = [0]*7

    def cache(self,x):
        n,options = candidates(self.blocks,x)
        if not n:
            return None,(),"infeasible"
        if n>2048 or (n>1 and not self.search):
            return None,(),"abstain"
        groups = list(options)
        need(n==len(groups),"frontier size")
        answer,work = agreed(self.score,x,groups)
        self.tally[0] += 1
        self.tally[1] += work
        if answer is None:
            return None,(),"different"
        return answer,groups[0] if n==1 else (),"direct" if n==1 else "unanimous"

    def decide(self,c,l,r):
        x,y = ((l,r),(r,l))[c]
        self.learn((x,y),True)
        self.parts()
        if self.version!=self.past:
            self.past = self.version
            self.blocks = sorted(set(self.components.values()))
            self.history.clear()
        if x not in self.history:
            self.history[x] = self.cache(x)
        a,group,reason = self.history[x]
        self.tally[2+("infeasible","abstain","different","direct","unanimous").index(reason)] += 1
        if a is None:
            return self.sym.plain[x],()
        self.cert[x,a,reason] = self.cert.get((x,a,reason),0)+1
        return a,group


def run(args,small=False):
    models,g,stream = build(args)
    target = {}
    for f,row in stream:
        for (c,l,r),a in row:
            x = (l,r)[c]
            need(target.setdefault(x,a)==a,"label")
    for h in (("7.distinct",) if small else ("7.distinct","7.bp","4.ridge")):
        scores = models[h]
        full = assign(np.asarray(scores),g)
        for o in (ORDERS[:1] if small else ORDERS):
            for n in ((2,) if small else range(4)):
                for net in NETWORKS:
                    for method in ("unique","all"):
                        stats = {}
                        def audit(peers):
                            totals = list(map(sum,zip(*(v.tally for v in peers))))
                            authorized = [(x,a,r,count) for p in peers for (x,a,r),count in p.cert.items()]
                            different = sum(count for x,a,r,count in authorized if a!=full[x])
                            wrong = sum(count for x,a,r,count in authorized if a!=target[x])
                            early_wrong = sum(count for x,a,r,count in authorized
                                              if r=="unanimous" and a!=target[x])
                            if n<3:
                                need(different==0,"completion")
                            need(sum(k for _,_,_,k in authorized)==sum(totals[-2:]),"volume")
                            stats.update(tally=totals,deviation=different,error=wrong,early_error=early_wrong)
                        outcome = play(scores,g,stream,o,method,net,n,Forced,audit,wire,parse)
                        keys = ("wins","calls","net","bytes","trace","invalid","resolved")
                        yield f"{h}.{o}.{n}.{net}.{method}",dict({k:outcome[k] for k in keys},**stats)


if __name__=="__main__":
    print(json.dumps(dict(run(sys.argv[1:6],"--smoke" in sys.argv)),sort_keys=True,separators=(",",":")))
