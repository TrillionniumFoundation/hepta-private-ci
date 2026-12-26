"""Fraction-free row insertion. Multiplying a row by a nonzero scalar preserves its span."""
from fractions import Fraction as Q
from math import gcd,lcm

from ..student_teacher_jointhead import minimum as m

WIDTH=m.WIDTH
check=m.check


def lead(row):
    return next((i for i,value in enumerate(row) if value!=0),len(row))


def primitive(row):
    scale=gcd(*row)
    if not scale:
        return row
    if row[lead(row)]<0:
        scale=-scale
    return tuple(x//scale for x in row)


def reduce_one(row,basis,i):
    """Cancel coefficient i by a nonzero multiple of the pivot row."""
    b=basis[i]
    d=gcd(row[i],b[i])
    a,c=b[i]//d,row[i]//d
    return primitive(tuple(x*a-y*c for x,y in zip(row,b,strict=True)))


class Basis:
    def __init__(self,rows=()):
        self.rows={}
        for row in rows:
            self.add(row)

    def reduce(self,row):
        # Stop on the first new pivot. Enough for membership or insertion.
        row=tuple(row)
        i=lead(row)
        while i in self.rows:
            row=reduce_one(row,self.rows,i)
            i=lead(row)
        return primitive(row)

    def add(self,row):
        value=self.reduce(row)
        i=lead(value)
        if i==len(value):
            return False
        self.rows[i]=value
        return True

    def null(self,width):
        directions=[]
        for free in range(width):
            if free in self.rows:
                continue
            basis=[Q(int(j==free)) for j in range(width)]
            for i in sorted(self.rows,reverse=True):
                row=self.rows[i]
                basis[i]=-sum((x*q for x,q in zip(row,basis,strict=True)),Q(0))/row[i]
            scale=lcm(*(v.denominator for v in basis))
            raw=primitive(tuple(int(v*scale) for v in basis))
            check(all(m.r.dot(raw,row)==0 for row in self.rows.values()))
            directions.append(raw)
        check(len(directions)+len(self.rows)==width)
        return directions

    def key(self):
        # Canonical primitive reduced rows, independent of insertion order.
        out=self.rows.copy()
        for i in sorted(out,reverse=True):
            for j in sorted(out):
                if j>=i:
                    break
                if out[j][i]:
                    out[j]=reduce_one(out[j],out,i)
        return tuple(out[i] for i in sorted(out))


def subtract(x,y):
    return tuple(a-b for a,b in zip(x,y,strict=True))


def contrasts(rows):
    return tuple(subtract(x,rows[0]) for x in rows[1:])


def project(row,kernel):
    return tuple(m.r.dot(row,z) for z in kernel)


def visible(case):
    return case.state,contrasts(case.features)
