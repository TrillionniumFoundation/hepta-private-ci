"""A physically attainable fixed-price sequence that exhausts the reserve of the binary controller."""
import json
import os
from pathlib import Path
import sys
from numpy.random import PCG64
from quarter_bare import mapped
from sense_prepare import HERE,check,digest
from station_controller import Account,BUDGET,Machine,Q
from station_online import SEED
from year_data import LOCK,price


def witness(m,fn,h,seed):
    # A prefix of 168 values alternating between 1 and 0 ends at zero, median absolute
    # movement 1. Use two integers separated by four scales for the rest.
    n = 7+2*m
    prefix = [1,0]*84
    future = [4,4,0,4,0,4,0]+[4 if (j//2)%2==0 else 0 for j in range(2*m+1)]
    x = prefix[-1:]+future
    check(len(x)==n+2,"length")
    gains = [price(*x[j:j+3],1,fn)[2] for j in range(n)]
    check(gains==[960,-64]+[-1088]*5+[960,-64]*m,"constructed payoff")
    account = Account(h)
    votes = (0,1,1,1,1,1,1,1)
    draws = PCG64(seed)
    buys = []
    for j in range(n+2):
        if j>=2:
            account.settle(j,gains[j-2])
        if j<n:
            item = account.issue(j,votes,0,int(draws.random_raw(7)[6])&(Q-1))
            if item.actual:
                buys.append(j)
    report = account.report()
    check(buys==[2,4,6] and report["cash"]==832,"closure")
    check(report["actual"]==-3264 and sum(gains)==896*m-4544,"net")
    check(report["expert"][1]-report["actual"]==896*m-1280,"regret")
    return dict(m=m,n=n,buys=buys,remaining=report["cash"],actual=report["actual"],
                all_paid=sum(gains),regret=sum(gains)-report["actual"],vetoes=report["interceptions"])


def run(policy,kernel):
    h = Machine(policy)
    fds = []
    try:
        fn = mapped(kernel,LOCK,"year",fds)["year_credit"]
        rows = [witness(m,fn,h,SEED) for m in (1,2,8,64,512,4096)]
        return dict(code=digest(Path(__file__)),controller=digest(HERE/"station_controller.py"),
                    credit=LOCK,seed=SEED,column=6,budget=BUDGET,rows=rows)
    finally:
        for fd in fds:
            os.close(fd)
        h.close()


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
