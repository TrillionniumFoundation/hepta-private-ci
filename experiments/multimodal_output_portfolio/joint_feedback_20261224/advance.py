"""One admitted observation, one remaining optional purchase or a terminal answer."""
from itertools import product
import json
from pathlib import Path

REFUSE=20
PRICES=4,8,8,16


def advance(event,first,negative,positive,left):
    if not 16<=first<=19 or event not in (0,1):
        return REFUSE
    choice=(negative,positive)[event]
    if not 0<=choice<20 or choice==first:
        return REFUSE
    price=1 if choice<16 else PRICES[choice-16]
    return choice if left>=price else REFUSE


def workload():
    vectors=[]
    for i in range(16,20):
        for k in (0,15,16,17,18,19,20,2**32-1):
            cost=1 if k<16 or k>=20 else PRICES[k-16]
            for left in (cost-1,cost):
                vectors.extend([(0,i,k,20,left),(1,i,20,k,left)])
    for b,f in product((0,1,2,2**32-1),(15,16,20,2**32-1)):
        vectors.append((b,f,1,17,63))
    cases=[dict(function='advance',arguments=list(z),expected=dict(status='returned',
           values=[advance(*z)])) for z in vectors]
    return dict(schema="hepta.hia.agent.workload.v1",warmup_iterations=1,repetitions=3,cases=cases)


if __name__=='__main__':
    print(json.dumps(workload(),separators=(',',':')))
