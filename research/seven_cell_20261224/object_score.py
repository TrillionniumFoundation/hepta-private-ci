"""Compare method templates with actual read objects in an offline simulation only."""
from collections import Counter
from pathlib import Path
import sys

from batch_view import DETAILS
from history_fit import (State,Pair,TEACHERS,events,DOMAINS,library,support,
                         check,digest,encode,HERE,read)
from history_score import existing
from history_oracle import raw,before

ARGS=("reservation_id","order_id")


def read_group(d,m):
    calls=m.get("tool_calls") or []
    if m["role"]!="assistant" or not calls or any(t["name"]!=DETAILS[d] for t in calls):
        return ()
    out=[]
    for c in calls:
        args=c.get("arguments")
        if isinstance(args,dict) and set(args)=={ARGS[d]}:
            key=args[ARGS[d]]
            if type(key) is str and key:
                out.append(key)
                continue
        out.append(None)
    return tuple(out)


def groups(d,seq,j):
    parts=[]
    for m in seq[j:]:
        if m["role"]=="tool":
            continue
        obj=read_group(d,m)
        if not obj:
            break
        parts.append(obj)
    return parts


def cover(target,parts):
    index={obj:i for i,obj in enumerate(target)}
    check(2<=len(index)==len(target)<=12,"typed comparison")
    seen=0
    repeated=extra=unknown=False
    n=0
    for group in parts:
        for item in group:
            n+=1
            if item is None:
                unknown=True
            elif item not in index:
                extra=True
            else:
                bit=1<<index[item]
                repeated|=bool(seen&bit)
                seen|=bit
    full=(1<<len(index))-1
    ok=(seen==full and n==len(index))
    return seen,n,extra,repeated,unknown,ok


def summary(target,parts):
    items=tuple(z for part in parts for z in part)
    seen,n,extra,repeated,unknown,ok=state=cover(target,parts)
    check(state==cover(target,[items])==cover(target,[(x,) for x in items]),"regrouping")
    check(ok==(Counter(target)==Counter(items)) and n==len(items),"object multiset")
    check(extra==any(z not in target for z in items if z is not None) and
          repeated==any(items.count(z)>1 for z in target) and
          seen.bit_count()==len(set(items)&set(target)),"set arithmetic")
    prefix=items[:len(target)]
    return dict(methods=int(n==len(target)),ordered=int(target==items),bag=int(ok),
                extra=int(extra),duplicate_listed=int(repeated),unknown=int(unknown),
                missing=int(seen.bit_count()!=len(target)),not_read=len(target)-seen.bit_count(),
                prefix_only=int(len(items)>len(target) and Counter(prefix)==Counter(target)),
                split=int(ok and len(parts)>1),reads=n,turns=len(parts))


def outcome(d,seq,j,proposed):
    target=tuple(before(d,seq,j) or ())
    valid=(2<=len(target)<=12 and all(type(x) is str and x for x in target) and
           len(set(target))==len(target) and proposed==(d+5,)*len(target))
    now=tuple(t["name"] for t in seq[j].get("tool_calls") or [])
    method_hit=now==(DETAILS[d],)*len(proposed) and proposed==(d+5,)*len(proposed)
    fields=dict(proposed=1,method_match=int(method_hit),available=int(valid),unavailable=int(not valid))
    if valid:
        parts=groups(d,seq,j)
        for key,sub in (("single",parts[:1]),("span",parts)):
            fields.update({key+"_"+k:v for k,v in summary(target,sub).items()})
        check(fields["single_methods"]==method_hit,"teacher method")
        fields.update(mistake_split=int(not method_hit and fields["span_split"]),
                      exact_then_extended=int(fields["single_bag"] and not fields["span_bag"]))
    return fields


def run(folder,other,lib):
    ref=read(HERE/"history_scores.json")
    lock=read(HERE/"history_lock.json")
    state=State(lib)
    margins=Pair(lib)
    baseline=Pair(lib)
    result={}
    for d,name in enumerate(DOMAINS):
        train=events(folder,d,TEACHERS,True,state)[0]
        table=library(d,train)
        cut=lock["domains"][name]["threshold"]
        stats={}
        for label,path,teachers in (("reference",folder,TEACHERS),("transfer",other,("o4",))):
            held=events(path,d,teachers,False,state)[0]
            old=existing(d,train,held,baseline)
            # Fix every decision before any object scoring.
            forecast=[]
            for e,p in zip(held,old,strict=True):
                score=support(table,e,margins)[0]
                live=(d+5,)*e.live
                forecast.append(dict(combined=p or (live if score>cut else ()),live=live))
            for teacher in teachers:
                stats[teacher]={"live":Counter(),"combined":Counter()}
            for e,methods,(task,source,trial,seq,j) in zip(held,forecast,raw(path,d,teachers,False),strict=True):
                check((task,source,trial)==(e.r.task,e.r.source,e.r.trial),"public step")
                for key,act in methods.items():
                    if act:
                        stats[source][key].update(outcome(d,seq,j,act))
            for t in teachers:
                saved=ref["domains"][name][label]["sources"][t]["arms"]
                for k,counts in stats[t].items():
                    check(counts["proposed"]==saved[k]["proposed"] and counts["method_match"]==saved[k]["hits"],
                          "unchanged guesses including methods outside detail")
        result[name]=stats
    check(state.stats()==ref["life"] and baseline.report()==ref["previous"] and margins.report()==ref["pair"],
          "unchanged state and support transitions")
    return dict(plan="0efabebd62f8a1420840c83f83ec45890a847871",
                source=digest((HERE/"history_scores.json").read_bytes()),domains=result)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(run(*map(Path,sys.argv[1:]))))
