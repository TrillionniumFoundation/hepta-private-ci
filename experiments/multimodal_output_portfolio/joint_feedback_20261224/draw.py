"""Inverse CDF using absolute Q30 thresholds and exactly one random rank."""
from bisect import bisect_right
import json

TOTAL=1<<30


def select(rank,a,b,c,d):
    return bisect_right((a,b,c,d),rank) if 0<=rank<TOTAL and 0<=a<=b<=c<=d<=TOTAL else 5


def workload():
    cases=[]
    u=TOTAL
    for z in [(0,0,0,u),(1,2,3,4),(u,)*4,(0,)*4,(2,1,1,1),(0,5,4,5),
              (1,4,8,6),(0,0,0,u+1),(1,1,5,10),(u-4,u-3,u-2,u-1)]:
        for t in (0,1,2,3,4,5,6,7,8,10,u-4,u-3,u-2,u-1,u,(1<<32)-1):
            cases.append(dict(function='draw',arguments=[t,*z],
                  expected=dict(status='returned',values=[select(t,*z)])))
    return dict(schema='hepta.hia.agent.workload.v1',warmup_iterations=1,repetitions=3,cases=cases)


if __name__=='__main__':
    print(json.dumps(workload(),separators=(',',':')))
