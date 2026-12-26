"""Sensitivity of the two-date oracle to day padding and next-day clock comparison."""
from collections import Counter
from hashlib import sha256
from itertools import chain
from pathlib import Path
import sys

from flight_env import Environment,Judge,minimum
from grow_trial import dump
from link_study import groups
from paid_policy import better,check
from paid_study import HERE,query


def alternative(index,request,strip):
    a,b,day,c,n=request
    result=None
    for leg,_,arrival,rooms,price in index.get((a,day),()):
        if rooms[c]<n:
            continue
        late=arrival.endswith("+1")
        d=day if not late else "2024-05-%02d"%(int(day[-2:])+1)
        limit=arrival[:-2] if late and strip else arrival
        for dest,leave,_,rooms2,price2 in index.get((leg,d),()):
            if dest==b and rooms2[c]>=n and leave>=limit:
                result=minimum(result,price[c]+price2[c])
    return result


def change(a,b):
    early,late=a
    first,second=b
    check(all(x is None or (y is not None and y<=x) for x,y in zip(a,b,strict=True)),
          "adding eligibility only")
    return dict(n=1,quote_changes=sum(x!=y for x,y in zip(a,b,strict=True)),
                new_quotes=sum(x is None and y is not None for x,y in zip(a,b,strict=True)),
                first_changes=int(early!=first),second_changes=int(late!=second),
                terminal_changes=int(minimum(*a)!=minimum(*b)),
                mandatory_changes=int((early is None)!=(first is None)),
                improve_changes=int((early is not None and better(early,late))!=
                                    (first is not None and better(first,second))),
                now_solvable=int(minimum(*a) is None and minimum(*b) is not None))


def panel(judge,cases):
    rows={k:Counter() for k in ("padding","clock_after_padding","both")}
    days=Counter()
    queries=0
    for q in cases:
        pair=[query(q,d) for d in (0,1)]
        before=[judge.solve(v)[1] for v in pair]
        mid=[alternative(judge.by_origin,v,False) for v in pair]
        after=[alternative(judge.by_origin,v,True) for v in pair]
        rows["padding"].update(change(before,mid))
        rows["clock_after_padding"].update(change(mid,after))
        rows["both"].update(change(before,after))
        for v,x,y in zip(pair,before,after,strict=True):
            queries+=1
            if x!=y:
                days[v[2]]+=1
    check(sum(days.values())==rows["both"]["quote_changes"],"day reconciliation")
    return dict(queries=queries,effects={k:dict(v) for k,v in rows.items()},dates=dict(days))


def main(folder):
    env=Environment(folder)
    train,shards=groups(env,folder)
    judge=Judge(folder)
    return dict(train=panel(judge,train),test=panel(judge,chain.from_iterable(shards)),
                code=sha256((HERE/"link_calendar.py").read_bytes()).hexdigest())


if __name__=="__main__":
    sys.stdout.buffer.write(dump(main(Path(sys.argv[1]))))
