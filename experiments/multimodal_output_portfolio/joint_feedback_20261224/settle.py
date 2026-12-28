"""Q24 acknowledgement. Validate ordered quantity and return unused units."""
from itertools import product
import json
from debit import UNIT

INVALID=UNIT+1


def settle(request,done,full):
    if not (0<=request<=UNIT and 0<=done<=UNIT and full in (0,1)):
        return INVALID
    return request-done if done==(request if full else request//2) else INVALID


def workload():
    cases=[]
    for r,k in product((0,1,2,3,UNIT//2,UNIT-1,UNIT,UNIT+1,2**32-1),(0,1,2,2**32-1)):
        for d in sorted({0,1,r,r//2,(r//2+1),UNIT+1,2**32-1}):
            cases.append(dict(function='settle',arguments=[r,d,k],
                               expected=dict(status='returned',values=[settle(r,d,k)])))
    return dict(schema="hepta.hia.agent.workload.v1",warmup_iterations=1,repetitions=3,cases=cases)


if __name__=='__main__':
    print(json.dumps(workload(),separators=(',',':')))
