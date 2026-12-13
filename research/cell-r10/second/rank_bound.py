"""Finite-sample rank calculation under joint exchangeability of all old-item scores."""
from fractions import Fraction
from math import comb

def tail(N,k,n,r):
    # Exactly r or more old items appear before the kth calibration item.
    m=k+r-1
    return Fraction(sum(comb(n,j)*comb(N,m-j)for j in range(r,min(n,m)+1)),comb(N+n,m))
def upper(N,k,sizes):
    return sum(tail(N,k,n,n//10+1)*groups for n,groups in sizes.items())
def choose(N,sizes,level=Fraction(1,20)):
    low=0;high=N+1
    while high>low+1:
        m=(low+high)//2
        if upper(N,m,sizes)<=level:
            low=m
        else:
            high=m
    return low
def check():
    # Verify against order-position counting in a different representation.
    for N in range(1,18):
        for k in range(1,N+1):
            for n in range(1,14):
                for r in range(1,n+1):
                    a=sum(comb(k+j-1,j)*comb(N+n-k-j,n-j)for j in range(r,n+1))
                    assert tail(N,k,n,r)==Fraction(a,comb(N+n,n))
    sizes={10:15,20:135};k=choose(1500,sizes)
    print(k,float(upper(1500,k,sizes)),float(upper(1500,k+1,sizes)))
if __name__=='__main__':
    check()
