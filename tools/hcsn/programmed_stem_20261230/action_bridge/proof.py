"""Calculate effect of binding and impossibility of unique inference without a visible response."""
from itertools import product
import json
from actor import Weights,F


def check(x):
    if not x:raise ValueError("invalid structural claim")


def exhaustive():
    observations=[]
    for pair in product((0,1),repeat=2):
        outcomes={}
        # A unit denotes one nonzero entry accepted by the application.
        for arm in ("blind","reset","learn"):
            w=Weights(None)
            ok=True
            wrong=0
            for wanted in pair:
                if arm=="reset":w.rewind()
                k=w.proposal()
                if arm=="blind":
                    ok &= k==wanted
                    continue
                if k!=wanted:
                    wrong+=1
                    w.edit(1-k)
                    check(w.proposal()==wanted)
                w.edit(wanted)
            outcomes[arm]={"correct":bool(ok),"tries":2+wrong,"undos":wrong}
        check(outcomes["learn"]["undos"]==pair[0]+int(pair[0]!=pair[1]))
        check(outcomes["reset"]["undos"]==sum(pair))
        observations.append({"physical":pair,"result":outcomes})
    # For fixed roles and two identical-looking slots, each fixed choice can succeed
    # in at most one world unless its effect is inspected and acted upon.
    for choices in product((0,1),repeat=2):
        check(sum(choices==(x,x) for x in (0,1))<=1)
    # Equal prices or equal sizes may repeat. Each candidate still needs positive quantity.
    qtychecks=0
    for available in range(100):
        for size in range(1,20):
            for target in range(1,101):
                buy=max(0,(target-available+size-1)//size)
                check(available+size*buy>=target)
                check(buy==0 or available+size*(buy-1)<target)
                if buy:check((available+size*buy,0)!=(available,buy))
                qtychecks+=1
    check(F["guard_threshold"]==sum(F["guard"][:-1]))
    return {"observations":observations,"arithmetic_tuples":qtychecks}


if __name__=="__main__":print(json.dumps(exhaustive(),sort_keys=True,indent=2))
