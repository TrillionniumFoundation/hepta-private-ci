"""Ex post necessity of expanding the accepted menu. No inspection of new B labels."""
from collections import defaultdict
from itertools import product
import json

from retention_compare import FIXED,check,join,review


def frontier(rows):
    # (number of groups outside GEPA acceptance, strict wins, match delta)
    # -> least loss delta and a witness string. Drop only dominated points.
    state = {(0,0,0):(0,"")}
    for search,table in rows:
        candidates = defaultdict(dict)
        for j,name in enumerate(FIXED):
            extra = int(name not in search["accepted"])
            cost = table[name]["loss"]-table["G"]["loss"]
            hit = table[name]["hits"]-table["G"]["hits"]
            for (outside,wins,correct),(loss,trial) in state.items():
                key = (outside+extra,wins+int(cost<0))
                item = loss+cost,trial+str(j)
                subset = candidates[key]
                if correct+hit not in subset or subset[correct+hit]>item:
                    subset[correct+hit] = item
        state = {}
        for (outside,wins),scores in candidates.items():
            best = None
            for hit in sorted(scores,reverse=True):
                item = scores[hit]
                if best is None or item[0]<best:
                    state[outside,wins,hit] = item
                    best = item[0]
    return state


def direct(rows,path):
    cost = correct = wins = outside = 0
    phases = [0]*3
    for i,((s,t),letter) in enumerate(zip(rows,path,strict=True)):
        k = FIXED[int(letter)]
        outside += int(k not in s["accepted"])
        amount = t[k]["loss"]-t["G"]["loss"]
        phases[i//10] += amount
        cost += amount
        correct += t[k]["hits"]-t["G"]["hits"]
        wins += int(amount<0)
    return dict(path=path,outside=outside,loss=cost,hits=correct,wins=wins,phases=phases)


def verify_small(rows):
    count = 0
    for start in (0,10,20):
        part = rows[start:start+5]
        states = frontier(part)
        for path in product("012345",repeat=5):
            observed = direct(part,"".join(path))
            check(any(h>=observed["hits"] and l<=observed["loss"]
                      and n==observed["outside"] and w==observed["wins"]
                      for (n,w,h),(l,_) in states.items()))
            count += 1
        for (n,w,h),(l,trace) in states.items():
            point = direct(part,trace)
            check((n,w,h,l)==tuple(point[z] for z in ("outside","wins","hits","loss")))
    return count


def audit():
    rows,metrics,_,_ = join()
    cases = verify_small(rows)
    reference = review()["totals"]
    states = frontier(rows)
    check(max(w for (n,w,_) in states if n==0)==19 and max(w for n,w,h in states)==27)
    controls = [reference[n] for n in (*FIXED,"P","G")]
    limit,hits = min((v["loss"],-v["hits"]) for v in controls)
    extra = []
    for name,max_loss,min_hit in (("G",0,0),("strong",limit-reference["G"]["loss"],
                                             -hits-reference["G"]["hits"])):
        winners = [(d,loss,-h,trace) for (d,w,h),(loss,trace) in states.items()
                   if w>=24 and h>=min_hit and loss<max_loss]
        if not winners:
            extra.append([name,None])
            continue
        d,loss,minus_h,trace = min(winners)
        value = direct(rows,trace)
        # Two winning waves are required. This concrete witness suffices
        # when it attains the minimum of the weaker problem.
        check(sum(x<0 for x in value["phases"])>=2 and value["wins"]>=24)
        check((d,loss,-minus_h)==(value["outside"],value["loss"],value["hits"]))
        extra.append([name,value])
    unique = len(FIXED)*74*30 + metrics["admitted"]*37
    complete = len(FIXED)*111*30
    return dict(order=FIXED,small_checks=cases,states=len(states),witnesses=dict(extra),
                queries=dict(actual=metrics["evaluations"],distinct=unique,complete=complete,
                             repeats=metrics["evaluations"]-unique,unseen=complete-unique,
                             difference=metrics["evaluations"]-complete))


if __name__=="__main__":
    print(json.dumps(audit(),sort_keys=True,indent=2))
