from collections import defaultdict
from fractions import Fraction as F
from ..direct_repeated.study import check


T = F(144,151)
R = (3+T)/4
BOUND = T**3*R**7


def lower(alpha):
    # Jensen, raised to power fifteen, with strict inequality from positive utility.
    check(F(0)<alpha<1,"risk")
    n,p = 1,BOUND
    while p>=alpha**15:
        n += 1
        p *= BOUND
    check(BOUND**n<alpha**15<=BOUND**(n-1),"smallest possible")
    return n


def strong(i,state,offset):
    return 15*state<19*i+offset


def forward(n,offset):
    # Under the shared law, multiply counts by 5 each step.
    # At the boundary use integer weights with denominator 755 per step.
    shared = {0:1}
    alternative = {0:1}
    total = peak = work = 0
    for i in range(1,n+1):
        peak = max(peak,len(shared))
        work += len(shared)
        A,B = defaultdict(int),defaultdict(int)
        total *= 5
        for state,w in shared.items():
            use = strong(i,state,offset)
            if use:
                total += 5*w
            A[state+4] += w
            A[state+int(use)] += 4*w
            v = alternative[state]
            B[state+4] += 144*v
            B[state+int(use)] += (597 if use else 604)*v
        shared,alternative = A,B
        check(sum(A.values())==5**i and A.keys()==B.keys(),"prefix weights")
    h = F(total,5**n)
    p = F(sum(alternative.values()),755**n)
    return dict(peak=peak,visits=work,final=len(shared),strong=h,weak=n-h,risk=p,
                maximum_state=max(shared),net=7*n-12*h,spent=136*n+12*h,
                reserve=185*n,local=143*n)


def design(sequence):
    reports = {}
    for alpha in (F(1,20),F(1,100)):
        n = lower(alpha)
        previous = sequence["scenarios"][f"{alpha}/0/0"]
        trials = []
        for offset in (-30,-29,-28,-27,-26,-25,-24,-23,-22,-21,-20,-19,-18):
            row = forward(n,offset)
            qualified = row["risk"]<=alpha and row["net"]>0
            trials.append(dict(offset=offset,risk=float(row["risk"]),net=float(row["net"]),ok=qualified))
            if qualified:
                break
        reports[str(alpha)] = dict(bound=n,prior=previous["n"],tested=trials,
            achieved=n if qualified else previous["n"],witness=row if qualified else None)
    return reports
