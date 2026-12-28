"""Backward replay of list visibility and Fraction comparison for every eligible query."""
from collections import defaultdict
from fractions import Fraction
import json
from pathlib import Path
import sys

from batch_view import visible
from history_fit import (State,Pair,TEACHERS,events,DOMAINS,LISTS,MISSING,library,support,
                         check,digest,encode,HERE,read)

CLEAR={"airline":{"book_reservation","cancel_reservation","update_reservation_baggages",
                  "update_reservation_flights","update_reservation_passengers","get_reservation_details"},
       "retail":{"cancel_pending_order","exchange_delivered_order_items","modify_pending_order_address",
                 "modify_pending_order_items","modify_pending_order_payment","modify_user_address",
                 "return_delivered_order_items","get_order_details"}}


def raw(folder,d,teachers,training):
    domain=DOMAINS[d]
    files=read(HERE/"batch_inputs.json")
    for teacher in teachers:
        name,=[k for k in files if k.startswith(teacher+"-") and "_"+domain+"_" in k]
        blob=(folder/name).read_bytes()
        check(digest(blob)==files[name],"public")
        sims=json.loads(blob)["simulations"]
        def key(s):
            return digest(f"cell-v1/{domain}/{s['task_id']}".encode())
        ids=sorted(set(key(s) for s in sims))
        n=len(ids)*2//3
        subset=set(ids[:n] if training else ids[n:])
        for s in sims:
            if key(s) in subset and (not training or s["reward_info"]["reward"]==1):
                seq=[m for m in s["messages"] if visible(m)]
                for j in range(1,len(seq)):
                    if seq[j]["role"]=="assistant" and seq[j-1]["role"] in ("user","tool"):
                        yield key(s),teacher,s["trial"],seq,j


def before(d,seq,j):
    domain=DOMAINS[d]
    for m in reversed(seq[:j]):
        if m["role"]=="assistant" and any(t["name"] in CLEAR[domain] for t in m.get("tool_calls") or []):
            return None
        if m["role"]!="tool":
            continue
        obj=m.get("content")
        if isinstance(obj,str):
            try:
                obj=json.loads(obj)
            except (ValueError,RecursionError):
                continue
        if isinstance(obj,dict) and isinstance(obj.get(LISTS[d]),list):
            return obj[LISTS[d]]
    return None


def alternative(d,archive,e):
    positives=defaultdict(list)
    negatives=[]
    for r in archive:
        if not r.live or e.r.task==r.r.task:
            continue
        j=Fraction(len(e.wide.intersection(r.wide)),len(e.wide.union(r.wide)))
        val=int(j*(2**20)+Fraction(1,2))
        if r.r.y==tuple([d+5]*r.live):
            positives[r.r.task].append(val)
        else:
            negatives.append(val)
    if not negatives or len(positives)<2:
        return MISSING
    ranks=sorted(max(s) for s in positives.values())
    return sum(ranks[-2:])-2*max(negatives)


def run(folder,other,lib):
    state=State(lib)
    pair=Pair(lib)
    steps=live=0
    for d,domain in enumerate(DOMAINS):
        for train,path,sources in ((True,folder,TEACHERS),(False,folder,TEACHERS),(False,other,("o4",))):
            rows=events(path,d,sources,train,state)[0]
            if train:
                archive=rows
                db=library(d,archive)
            for event,(task,teacher,trial,seq,j) in zip(rows,raw(path,d,sources,train),strict=True):
                check((event.r.task,event.r.source,event.r.trial)==(task,teacher,trial),"step")
                n=len(before(d,seq,j) or ())
                check(event.live==(n if 2<=n<=12 else 0),"reverse scan")
                steps+=1
                if event.live:
                    live+=1
                    check(support(db,event,pair)[0]==alternative(d,archive,event),"score")
    return dict(steps=steps,eligible=live,life=state.stats(),pair=pair.report())


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(*map(Path,sys.argv[1:]))))
