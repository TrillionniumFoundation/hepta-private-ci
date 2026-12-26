"""Explicit consent is simulated only for the public training projection."""
import json
from pathlib import Path
from secrets import token_bytes
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import numpy as np
from generation.teachers.fit import collect,fit,pack,HERE,SOURCES,DOMAINS
from generation.peers.study import half
from generation.data import require
from . import Answers,LEARN_ANSWER,SCORE_ANSWER,Rejected

OPT = dict(accepted=True,success=True)


def matching(answers,table):
    merged = {}
    for source in answers._tables.values():
        for k,v in source[5].items():
            if k&511!=511:
                merged[k] = merged.get(k,0)+v
    u = np.array(sorted(merged),dtype=np.int64)
    v = np.array([merged[k] for k in u],dtype=np.int64)
    require(np.array_equal(u,table[0]) and np.array_equal(v,table[1]),"counts")
    return dict(unique=len(u),mass=int(v.sum()))


def score(answers,source,grant,texts,table):
    # Never make scores available to the teacher or a subsequent sample.
    queries,panel = pack(texts)
    distinct,idx = np.unique(queries,return_inverse=True)
    true = -np.log2(half(table,distinct)[idx.ravel()])
    expected = np.add.reduceat(true,np.cumsum(panel.size)-panel.size)/panel.size
    now = time.process_time_ns()
    rates = [answers.observe(source,token_bytes(32),lambda:s.decode("utf8"),
                             score=grant,**OPT).bits_per_symbol for s in panel.strings]
    elapsed = time.process_time_ns()-now
    err = float(np.max(np.abs(expected-rates)))
    require(err<1e-10,"likelihood")
    return dict(replies=len(rates),symbols=len(queries),max_error=err),elapsed


def replay(repo,domain):
    model,summary = fit(repo,domain)
    require(summary==json.loads((HERE/"profile.json").read_bytes())[domain],"source drift")
    total,teachers,_,_ = model
    data = [collect(repo,domain,k,True).content for k in SOURCES[:2]]
    answers = Answers()
    src = [token_bytes(32) for _ in range(2)]
    learn = [answers.grant(s,LEARN_ANSWER,ttl_seconds=600,approved=True) for s in src]
    read = answers.grant(src[1],SCORE_ANSWER,ttl_seconds=600,approved=True)
    timing,stats = {},{}
    t = []
    for j,episodes in enumerate(data):
        for group in episodes:
            for payload in group:
                before = time.perf_counter_ns()
                r = answers.observe(src[j],token_bytes(32),lambda:payload.decode("utf8"),
                                    learn=learn[j],**OPT)
                t.append(time.perf_counter_ns()-before)
                require(r.outcome=="learned" and r.bits_per_symbol is None,"unexpected release")
        stats["source"+str(j)] = matching(answers,total if j else teachers[0])
    timing["latency_ns"] = [int(z) for z in np.quantile(t,[.5,.95,.99,1.])]
    timing["writes_wall_ns"] = sum(t)
    stats["answers"] = len(t)
    stats["combined"],timing["score_cpu_ns"] = score(answers,src[1],read,data[0]+data[1],total)
    start = time.perf_counter_ns()
    require(answers.withdraw(src[0])==1,"withdraw")
    timing["withdraw_wall_ns"] = time.perf_counter_ns()-start
    stats["remaining"] = matching(answers,teachers[1])
    stats["counterfactual"],timing["subscore_cpu_ns"] = score(answers,src[1],read,data[1],teachers[1])
    require(answers.withdraw(src[1])==2 and not answers._tables and
            len(answers._seen)==len(t),"final state")
    stats["after"] = dict(sources=len(answers._tables),markers=len(answers._seen))
    return stats,timing


def conflict():
    def exercise(same):
        h = Answers()
        source = token_bytes(32)
        w = h.grant(source,LEARN_ANSWER,ttl_seconds=60,approved=True)
        sync = Barrier(8,timeout=10)
        def load():
            sync.wait()
            return "local"
        event = token_bytes(32)
        keys = [event if same else token_bytes(32) for _ in range(8)]
        def submit(key):
            try:
                h.observe(source,key,load,learn=w,**OPT)
                return True
            except Rejected:
                return False
        with ThreadPoolExecutor(max_workers=8) as ex:
            won = list(ex.map(submit,keys))
        first = h._tables[source][0][511]
        require(sum(won)==1 and first==6,"optimistic update")
        for key,ok in zip(keys,won):
            if not ok:
                try:
                    h.observe(source,key,lambda:"local",learn=w,**OPT)
                    require(not same,"duplicate")
                except Rejected:
                    require(same,"stale retry")
        current = h._tables[source][0][511]
        require(current==(6 if same else 48),"total mass")
        return dict(committed=sum(won),conflicts=8-sum(won),mass=first,after_retry=current)
    return dict(same=exercise(True),different=exercise(False))


def run(repo):
    stats,timing = {},{}
    for domain in DOMAINS:
        stats[domain],timing[domain] = replay(repo,domain)
    return dict(domains=stats,concurrent=conflict(),measurements=timing)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
