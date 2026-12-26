"""Exact splitting and deterministic nearest projection of whole-panel likelihood ratios."""
from fractions import Fraction as Q
from hashlib import sha256
from math import log
import struct

S=1<<112
N,M=64,16
BASES=(16,32,64,128)


def check(test):
    if not test:
        raise ArithmeticError("invalid likelihood projection")


def ceil(value):
    return -((-value.numerator)//value.denominator)


def lattice(base):
    check(base in BASES)
    g=Q(base+1,base)
    points=[Q(1)]
    while points[-1]<N:
        points.append(points[-1]*g)
    k=len(points)-1
    for _ in range(2*k):
        points.append(points[-1]*g)
    result={j:n for j,n in enumerate(points)}
    result.update({-j:1/n for j,n in enumerate(points)})
    check(result[k-1]<N<=result[k] and 2*k<1<<15)
    return k,result


def locate(h,i,k,points):
    check(h>0 and i>0)
    def le(j):
        v=points[j]
        return i*v.numerator<=h*v.denominator
    # Floating point supplies a proposal only. Two exact tests close the bracket.
    guess=int((log(h)-log(i))/log(float(points[1])))
    guess=max(-2*k,min(2*k,guess))
    while guess>-2*k and not le(guess):
        guess-=1
    while guess<2*k and le(guess+1):
        guess+=1
    if guess==2*k:
        check(le(guess))
        return guess,guess
    if guess==-2*k and not le(guess):
        return guess-1,guess
    check(le(guess) and not le(guess+1))
    low,high=points[guess],points[guess+1]
    # Rational midpoint, ties go to the smaller likelihood.
    above=2*h*low.denominator*high.denominator>i*(
        low.numerator*high.denominator+high.numerator*low.denominator)
    return guess,guess+int(above)


def projection(rows,base):
    k,points=lattice(base)
    left,right=-2*k,2*k
    h,o,i,z=rows
    total=sum(i)
    check(len(h)==len(i)>0 and all(sum(row)==total for row in rows))
    ordered=[]
    original={j:[0,0] for j in range(left-1,right+1)}
    separate=[[0]*(4*k+1) for _ in rows]
    for values in zip(*rows,strict=True):
        u,_,v,_=values
        bracket,near=locate(u,v,k,points)
        ordered.append(near)
        original[bracket][0]+=u
        original[bracket][1]+=v
        for distribution,value in zip(separate,values,strict=True):
            distribution[near-left]+=value
    check(all(sum(row)==total for row in separate))
    atoms={j:Q(0) for j in range(left,right+1)}
    for j in range(left,right):
        a,b=original[j]
        high=(a-b*points[j])/(points[j+1]-points[j])
        check(0<=high<=b)
        atoms[j]+=b-high
        atoms[j+1]+=high
    bottom,top=original[left-1],original[right]
    check(sum(atoms.values())+bottom[1]+top[1]==total)
    check(sum(w*points[j] for j,w in atoms.items())+bottom[0]+top[0]==total)
    check(bottom[0]<=points[left]*bottom[1] and top[0]>=points[right]*top[1])
    encoded=struct.pack("<"+"h"*len(ordered),*ordered)
    return dict(k=k,points=points,total=total,masses=separate,atoms=atoms,low=bottom,
                high=top,payload=encoded,digest=sha256(encoded).hexdigest())
