"""Two hand-constructed synthetic worlds. No holdout data."""
from fractions import Fraction as F
from itertools import product
from math import comb
import json
from ..direct_poll_bound.dynamic import Flow,sweep
from ..direct_poll_bound.replay import replay
from ..direct_queue.test_queue import mock
from ..direct_queue.replay import calendar,ZERO
from ..direct_repeated.study import check,serialize
from ..direct_reserve_choice.execute import schedule


def instance(x,y):
    # Only the first five starts are dispatched. The two bits become ready at time four.
    tasks = mock([(0,3),(2,8),(3,4),(9,9)],(0,0,y,0))
    tasks["b"] = mock([(1,4),(4,8),(10,10),(11,11)],(x,0,1,1))["a"]
    dates = calendar(tasks,ZERO)[:5]
    rate = (F(4,5),F(13,20),F(1,10))
    actions = schedule(tasks,dates,rate,True,0,0,60,False)[2]
    return Flow(tasks,dates,actions,rate,0,True,0)


def test_world(x,y):
    flow = instance(x,y)
    best,state = sweep(flow)
    check(state["open_after"] is None,"exact optimization")
    enumerated = []
    for masks in product(range(4),repeat=4):
        path = bytes((0,*masks))
        try:
            value = replay(flow,path)
        except ValueError as exc:
            if str(exc)!="nonempty":
                raise
            continue
        if value is not None:
            enumerated.append((*value[:2],path))
    check(min(enumerated)==best["few"] and
          min(enumerated,key=lambda v:(v[1],v[0],v[2]))==best["cheap"],"enumeration")
    allowed = {p[-1]:(q,b) for q,b,p in enumerated}
    return dict(action=[i for k,t,i,*_ in flow.actions],
                allowed=allowed,legal=len(enumerated),
                minimum=best["cheap"][:2],witness=list(best["cheap"][2]))


def study():
    worlds = {str(x)+str(y):test_world(x,y) for x,y in product((0,1),repeat=2)}
    first,second = worlds["00"],worlds["11"]
    check(first["action"]==second["action"]==[0,0,0,1,1],"shared actions")
    check(worlds["10"]["action"][-1]==0,"ambiguity")
    check(set(first["allowed"])=={1,3} and set(second["allowed"])=={2,3},"opposite first requests")
    outcomes = {}
    for name,mask in (("A",1),("B",2),("both",3)):
        outcomes[name] = [row["allowed"].get(mask,row["allowed"][3]) for row in (first,second)]
    check(outcomes["A"]==outcomes["B"][::-1]==[(4,54),(5,57)],"payoffs")
    check(outcomes["both"]==[(5,57)]*2,"batch")
    cases = {}
    for n in (1,2,8,32,128):
        hist = [comb(n,j) for j in range(n+1)]
        check(sum(hist)==2**n and 2*sum(j*h for j,h in enumerate(hist))==n*2**n,"fair resets")
        cases[n] = dict(offline_byte=54*n,deterministic_worst=57*n,
                        minimax_expected_byte=F(111*n,2),extra_polls=F(n,2),
                        at_least_one_miss=1-F(1,2**n))
    return serialize(dict(worlds=worlds,outcomes=outcomes,resets=cases))


if __name__=="__main__":
    print(json.dumps(study(),sort_keys=True,separators=(",",":")))
