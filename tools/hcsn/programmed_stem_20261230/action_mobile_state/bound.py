"""Proof checks separate from Android trials. The rates are hypothetical."""
import itertools,json
from collections import Counter
from fractions import Fraction as Q
from votes import W,signature,check


def eligible(a,b,i,j):
    mask=signature(i,j,a,b)
    return sum(w for k,w in enumerate(W["weights"]) if mask&(1<<k))>=W["threshold"]


def decide(a,b,c,strict=False):
    ab=eligible(a,b,0,1)
    if not strict and ab:return a[0],False
    ac=eligible(a,c,0,2)
    bc=eligible(b,c,1,2)
    if strict:return (a[0] if ab and ac and bc else None),True
    return (c[0] if ac or bc else None),True


def certify():
    # Quotient by equality: three distinct wrong values + correct + missing + mismatched name.
    correct=(19,True)
    classes=[correct,(4,True),(35,True),(99,True),(None,False),(4,False)]
    groups={i:Counter() for i in range(4)}
    for votes in itertools.product(classes,repeat=3):
        errors=sum(x!=correct for x in votes)
        value,j=decide(*votes)
        strict,_=decide(*votes,strict=True)
        if errors<2:check(value==19,"one error")
        if errors<3:check(strict in (19,None),"strict bound")
        groups[errors].update(n=1,read=int(j),majority_error=int(value not in (19,None)),
                              strict_error=int(strict not in (19,None)))
    rates={}
    for p in map(Q,["0","1/20","1/10","1/5","1/4","1/2","1"]):
        maj=strong=additional=Q()
        for flags in itertools.product(range(2),repeat=3):
            q=p**sum(flags)*(1-p)**(3-sum(flags))
            votes=[classes[k] for k in flags]
            a,used=decide(*votes)
            b,_=decide(*votes,strict=True)
            f=lambda x:0 if x is None else 1 if x==19 else -4
            maj+=q*f(a)
            strong+=q*f(b)
            additional+=q*used
        check(additional==2*p*(1-p),"journal opens")
        check(maj==1-5*(3*p*p-2*p**3),"majority utility")
        check(strong==(1-p)**3-4*p**3,"strict utility")
        check(maj-strong==3*p*(1-p)*(1-5*p),"utility difference")
        rates[str(p)]=dict(majority=str(maj),strict=str(strong),extra_page=str(additional))
    return dict(partitions=groups,hypothetical_independent_binary_errors=rates)

if __name__=="__main__":print(json.dumps(certify(),sort_keys=True,indent=2))
