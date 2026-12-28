"""Minimize paid inspections, preserving the fixed all-role acceptance event."""
from fractions import Fraction as F
from functools import cache
from math import comb
import json


def survival(m, K, j):
    return F(comb(m-K,j),comb(m,j))


def prefix_cost(m, ks, sizes, order):
    count=[0]*len(ks)
    cost,p=F(0),F(1)
    for r in order:
        cost+=p
        p*=F(max(0,m-count[r]-ks[r]), m-count[r])
        count[r]+=1
    assert count==list(sizes)
    return cost,p


def exact(m,ks,sizes):
    # Oracle: K is for analytical comparisons only, never read by a live gate.
    @cache
    def opt(count):
        if count==sizes:
            return F(0)
        def step(i):
            nxt=tuple(c+int(j==i) for j,c in enumerate(count))
            return 1+F(max(0,m-count[i]-ks[i]),m-count[i])*opt(nxt)
        return min(step(i) for i,c in enumerate(count) if c<sizes[i])
    return opt((0,)*len(sizes))


def control():
    cases=0
    for m in range(2,10):
        for k in range(m+1):
            for s in range(1,m):
                sizes=(s,)*3
                order=[i for i in range(3) for _ in range(s)]
                v,_=prefix_cost(m,[k]*3,sizes,order)
                assert v==exact(m,[k]*3,sizes)
                cases+=1
    return cases


def hom(m,k,s):
    p=survival(m,k,s)
    h=sum(survival(m,k,i) for i in range(s))
    expense=h*sum(p**j for j in range(6))
    rr,pr=prefix_cost(m,[k]*6,(s,)*6,list(range(6))*s)
    assert pr==p**6 and expense<=rr
    gross=pr*6*(7*(m-s)-16*k)
    return [k,float(pr),float(expense),float(rr),float(gross-12*s),
            float(gross-2*expense),float(gross-2*rr),str(gross-2*expense)]

def main():
    report={'schema':'hepta.audit-scheduling.v1','homogeneous_dp_checks':control(),
            'columns':['K','p_admit','expected_block_probes','expected_round_robin_probes',
                       'net_full','net_block','net_round_robin','net_block_fraction'],'grid':[],
            'heterogeneity':[], 'new_external_queries':0}
    for m,s in [(32,7),(128,6)]:
        values=[hom(m,k,s) for k in range(m+1)]
        report['grid'].append({'size':m,'s':s,'rows':values,
                              'new_positive':[r[0] for r in values if r[4]<=0 and F(r[-1])>0]})
    m,s=32,7
    # K=2 in one or more unknown roles. Costs vary by role order.
    for ks in [(0,0,0,0,0,2),(0,0,0,2,2,2),(0,0,0,0,0,11)]:
        values=[]
        for rule in ['as_given','descending','round_robin']:
            if rule=='round_robin':
                order=list(range(6))*s
            else:
                roles=list(range(6)) if rule=='as_given' else sorted(range(6),key=lambda i:-ks[i])
                order=[i for i in roles for _ in range(s)]
            paid,p=prefix_cost(m,ks,(s,)*6,order)
            gain=p*sum(7*(m-s)-16*k for k in ks)-2*paid
            values.append([rule,float(paid),float(p),float(gain)])
        report['heterogeneity'].append({'errors':ks,'controls':values})
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
