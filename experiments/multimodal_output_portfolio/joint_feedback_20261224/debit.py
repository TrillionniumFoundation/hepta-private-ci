"""Exact Q24 per-head reservation. A transaction only commits a complete action."""
from itertools import product
import json

UNIT=1<<24
LIMIT=32*UNIT
REFUSE=LIMIT+1
PRICES=4,8,8,16


def debit(head,prior,delta,left):
    if not (0<=head<4 and 0<=prior<=UNIT and 0<=delta<=UNIT-prior and 0<=left<=LIMIT):
        return REFUSE
    due=PRICES[head]*delta
    return left-due if left>=due else REFUSE


def reserve(fn,prior,delta,left):
    if len(prior)!=4 or len(delta)!=4 or any(type(n)!=int or n<0 or n>=2**32
                                             for n in (*prior,*delta,left)):
        return None
    for m,(a,b) in enumerate(zip(prior,delta,strict=True)):
        left=fn(m,a,b,left)
        if left>LIMIT:
            return None
    return tuple(a+b for a,b in zip(prior,delta,strict=True)),left


def workload():
    trials=[]
    for m,a,q in product(range(4),(0,1,UNIT//2,UNIT),(0,1,UNIT//2,UNIT)):
        fee=q*PRICES[m]
        for left in (max(0,fee-1),fee,LIMIT):
            trials.append((m,a,q,left))
    for hi in (4,UNIT+1,LIMIT+1,2**32-1):
        for k in range(4):
            x=[0,0,1,8]
            x[k]=hi
            trials.append(tuple(x))
    return dict(schema="hepta.hia.agent.workload.v1",warmup_iterations=1,repetitions=3,
        cases=[dict(function='debit',arguments=list(x),
                    expected=dict(status='returned',values=[debit(*x)])) for x in trials])


if __name__=='__main__':
    print(json.dumps(workload(),separators=(',',':')))
