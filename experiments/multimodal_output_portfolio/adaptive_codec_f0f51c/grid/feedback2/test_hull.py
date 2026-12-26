"""Exact examples forcing a nontrivial lottery and contingent decisions."""

from fractions import Fraction as Q

import numpy as np

import hull as h


def examples():
    z=np.arange(4)
    d=np.zeros_like(z)
    band=np.zeros_like(z)
    u=np.zeros((4,len(h.menu.EVENTS)))
    for j in range(4):
        u[j,h.menu.EVENTS.index((0,1<<j,0))]=.125
    law,den,parts=h.fold(z,d,band,u)
    for mode in h.MODES:
        ws,_,steps,pivots=h.solve(law,den,parts,mode)
        if (
            len(ws)!=4 or steps!=3 or pivots!=3 or set(ws.values())!={Q(1,4)}
            or {k[0] for k in ws}!={(0,1),(0,2),(0,4),(0,8)}
            or set(h.rounded(ws).values())!={h.TOTAL//4}
        ):
            raise ArithmeticError("nontrivial face")
    # Two independent visible bits after buying audio. Change the optimal
    # output on the XOR of the two bits. Each singleton signal is useless.
    z=np.array([0,0,1,1])
    d=np.array([0,1,0,1])
    u[:]=0
    for i in range(4):
        u[i,h.menu.EVENTS.index((1,1 if z[i]==d[i] else 4,1))]=.125
    out={m:h.optimize(*h.fold(z,d,band,u),m) for m in h.MODES}
    if not out["J2"]["realized"]>out["D"]["realized"]==out["S"]["realized"]==out["E"]["realized"]:
        raise ArithmeticError("joint information")
    if out["J2"]["support"][0]["actions"][0]!=[1,1,4,4,1]:
        raise ArithmeticError("feedback code")
    # Exact thirds require largest-remainder rounding.
    tickets=h.rounded({j:Q(1,3) for j in range(3)})
    if sum(tickets.values())!=2**48 or max(tickets.values())-min(tickets.values())!=1:
        raise ArithmeticError("apportionment")
    print("verified",steps,pivots,{k:v["realized"] for k,v in out.items()})


if __name__=="__main__":
    examples()
