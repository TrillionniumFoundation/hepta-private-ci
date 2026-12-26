"""A lawful purchase can be charged a signed additional shadow price."""
from fractions import Fraction as F
from math import comb,lcm
from ..direct_flight.simulator import check
from ..direct_flight_obscured.matrix import dot
from ..direct_flight_uniform.tree import position,setup


def weights(profiles,dual):
    result = []
    i = 0
    for q in profiles:
        n,m,k,total,_ = q
        project = position(n,k)
        w = dual[i:i+len(project)]
        i += len(project)
        unit = setup(q[:4],False)[1]*comb(n,k)
        result.append([dot(v,w)/unit for v in zip(*project,strict=True)])
    check(i==len(dual),"price columns")
    return result


def response(profiles,trees,law,shadow):
    prices,count = weights(profiles,law),weights(profiles,shadow)
    scale = lcm(*(x.denominator for q in prices+count for x in q))
    table = {}
    for q,tree,loss,charge in zip(profiles,trees,prices,count,strict=True):
        loss = tuple(int(x*scale) for x in loss)
        charge = tuple(int(x*scale) for x in charge)
        k,total = q[2:4]
        for i,(skip,take) in tree.items():
            # Waiting loss is nonzero only under persistence. Buying
            # loss is nonzero only under independence. Recover reach
            # mass with the same original scale in both cases.
            freq = tuple(k*(a//(total-11*k)+2*b//(22*k-total))
                         for a,b in zip(skip,take,strict=True))
            stay,buy = table.get(i,(0,0))
            table[i] = stay+dot(loss,skip),buy+dot(loss,take)+dot(charge,freq)
    def child(i):
        if i not in table:
            return 0,0
        drop,pay = table[i]
        d,b = child(3*i+1)
        a,fail = child(3*i+2)
        z,ok = child(3*i+3)
        if i<=3 or pay+a+z<drop+d:
            return pay+a+z,(1<<i)|fail|ok
        return drop+d,b
    return child(1)[1],1|child(2)[1]|child(3)[1]
