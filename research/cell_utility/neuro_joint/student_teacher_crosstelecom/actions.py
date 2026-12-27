"""Frozen telecom transfer. Source experts never receive a target observation for training."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from types import SimpleNamespace

from prefix import encoded
from . import projection as src
from ..student_teacher_crossreplace import actions as old

h,check,fit,HERE = src.h,src.check,src.fit,src.HERE
RULES = ("pure","base",*fit.old.LEVELS)
FILES = ("PLAN.md","projection.py","actions.py","score.py","test_projection.py")
ONES = (1<<len(fit.t.ORDERS))-1


def compile_tables(tables):
    result = [defaultdict(lambda:[0,0]) for _ in fit.old.LEVELS]
    for i,model in enumerate(tables):
        for by_key,layer in zip(result,model,strict=True):
            for key,state in layer.items():
                by_key[key][0] |= 1<<i
                if state>=fit.FOREIGN:
                    by_key[key][1] |= 1<<i
    return result


def compute(keys,tables,base):
    seen,answer = 0,0
    direct = []
    for table,key in zip(tables,keys,strict=True):
        any_match,pure = table.get(key,(0,0))
        answer = (answer&~any_match)|pure
        direct.append(pure)
        seen |= any_match
    # No domain-local support exists, hence the previous local rule is always zero.
    return [answer,base,*direct,seen,ONES if keys[0]//288==2 else 0]


class Map:
    def __init__(self,heads,support):
        self.count = 0
        self.full = {}
        self.coarse = {}
        self.heads = heads
        self.support = support
        self.digest = sha256()
        self.lookup = [0,0]

    def __call__(self,history,roles):
        start = h.now()
        if roles not in self.full:
            state = SimpleNamespace(c=history//48,history=history,roles=roles)
            if history not in self.coarse:
                p = old.infer(state,self.heads)
                self.coarse[history] = sum(1<<i for i,pair in enumerate(p) if pair[1][1])
            masks = compute(fit.old.identifiers(state),self.support,self.coarse[history])
            self.full[roles] = history,fit.t.compact(masks),masks
        saved,stamp,policy = self.full[roles]
        check(saved==history)
        for i,elapsed in enumerate(h.elapsed(start)):
            self.lookup[i]+=elapsed
        self.digest.update(encoded([self.count,history,roles.hex(),stamp]))
        self.count += 1
        return policy


def rebuild(repo):
    contents = (fit.HERE/"models.json").read_bytes()
    identity,clock,heads,tables,sizes = fit.run(repo)
    check(identity==json.loads(contents))
    start = h.now()
    support = compile_tables(tables["airline"])
    check(support==compile_tables(tables["retail"]))
    clock["wire_to_masks"] = h.elapsed(start)
    return sha256(contents).hexdigest(),clock,heads,support,sizes


def run(repo):
    source,clock,heads,support,sizes = rebuild(repo)
    files = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    docs,samples,meta = {},{},{}
    times = dict(training=clock)
    for teacher in src.TEACHERS:
        start = h.now()
        groups,meta[teacher] = src.read(repo,teacher)
        docs[teacher],samples[teacher] = {},{}
        times[teacher] = dict(read=h.elapsed(start))
        for convention in src.SEMANTICS:
            tick = h.now()
            worker = Map(heads,support)
            counts = Counter()
            data = {}
            for key,episodes in sorted(groups.items()):
                data[key] = []
                for _,messages in sorted(episodes.items()):
                    data[key].extend(src.stream(messages,convention,worker,counts))
            total = sum(map(len,data.values()))
            check(worker.count==counts["predicted"]==total+counts["terminal"]+counts["interrupted"])
            docs[teacher][convention] = dict(steps=total,signature=worker.digest.hexdigest(),
                    distinct=len(worker.full),coarse=len(worker.coarse),
                    empty=sum(not points for points in data.values()),**counts)
            samples[teacher][convention] = data
            times[teacher][convention] = dict(total=h.elapsed(tick),lookup=worker.lookup)
        check(docs[teacher]["profile"]["steps"]==docs[teacher]["lookup"]["steps"])
    check(len(set(row["keys"] for row in meta.values()))==1)
    return dict(source=source,files=files,targets=meta,coverage=docs),times,samples,sizes


if __name__=="__main__":
    check(len(sys.argv)==3)
    fit.t.deliver(*run(Path(sys.argv[2]))[:2])
