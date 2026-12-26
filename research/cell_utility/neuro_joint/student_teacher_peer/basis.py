"""Exact affine reconstruction for sums of public, fixed-width reward atoms."""
from dataclasses import dataclass
from fractions import Fraction as F
from math import gcd,lcm,prod

from ..student_teacher_grouping import train as previous

n,check = previous.n,previous.check


def size(product):
    check(product>=1)
    return ((product-1).bit_length()+7)//8


def length(spans,count):
    check(count>0)
    return size(prod(1+count*d for d in spans))


def add(basis,column):
    # Maintain an integer echelon basis over the rationals.
    remaining = tuple(column)
    for pivot,vector in sorted(basis.items()):
        if (factor:=remaining[pivot]):
            remaining = tuple(x*vector[pivot]-y*factor for x,y in zip(remaining,vector,strict=True))
            common = gcd(*remaining)
            if common>1:
                remaining = tuple(v//common for v in remaining)
    for i,x in enumerate(remaining):
        if x:
            basis[i] = remaining
            return True
    return False


def diff(row,key):
    i,j = key
    return row[i]-(row[j] if j<len(row) else 0)


def choose(atoms):
    width = len(atoms[0])
    check(width>0 and all(len(row)==width and all(type(v)==int and 0<=v<=110 for v in row) for row in atoms))
    raw,rank = [],{}
    for column in zip(*atoms,strict=True):
        raw.append(max(column)-min(column))
        add(rank,[v-column[0] for v in column])
    options = []
    for i in range(width):
        for j in range(i+1,width+1):
            values = tuple(diff(row,(i,j)) for row in atoms)
            low,high = min(values),max(values)
            if high>low:
                options.append((high-low,(i,j),low,values))
    pivots,kept = {},[]
    for span,key,minimum,values in sorted(options):
        if add(pivots,[v-values[0] for v in values]):
            kept.append((key,minimum,span))
        if len(pivots)==len(rank):
            break
    check(len(pivots)==len(rank))
    return tuple(kept),tuple(raw)


def equations(atoms,fields):
    # Columns are the count, independent adjusted coordinates, then all rewards.
    rows = [list(map(F,[1,*(diff(row,key)-low for key,low,_ in fields),*row])) for row in atoms]
    leading = len(fields)+1
    for p in range(leading):
        idx = next(j for j in range(p,len(rows)) if rows[j][p])
        rows[p],rows[idx] = rows[idx],rows[p]
        rows[p] = [v/rows[p][p] for v in rows[p]]
        for j in range(len(rows)):
            if j!=p and (factor:=rows[j][p]):
                rows[j] = [v-factor*u for v,u in zip(rows[j],rows[p],strict=True)]
    check(not any(any(row) for row in rows[leading:]))
    for j in range(leading):
        check(rows[j][:leading]==[int(j==k) for k in range(leading)])
    rule = []
    for target in zip(*(row[leading:] for row in rows[:leading]),strict=True):
        den = lcm(*(q.denominator for q in target))
        rule.append((den,tuple((j,int(q*den)) for j,q in enumerate(target) if q)))
    return tuple(rule)


@dataclass(frozen=True)
class Codec:
    fields:tuple
    raw_spans:tuple
    reconstruction:tuple
    atoms:int

    @classmethod
    def make(cls,support):
        atoms = tuple(sorted(set(support)))
        fields,raw = choose(atoms)
        codec = cls(fields,raw,equations(atoms,fields),len(atoms))
        for atom in atoms:
            check(codec.restore(codec.pack(atom,1),1)==atom)
        return codec

    def spans(self):
        return tuple(item[2] for item in self.fields)

    def bytes(self,count):
        return dict(raw=4*len(self.raw_spans),bounded=length((110,)*len(self.raw_spans),count),
                    marginal=length(self.raw_spans,count),histogram=length((1,)*(self.atoms-1),count),
                    basis=length(self.spans(),count))

    def pack(self,row,count):
        check(len(row)==len(self.raw_spans) and count>0)
        value = 0
        for key,low,span in self.fields:
            digit = diff(row,key)-count*low
            check(0<=digit<=count*span)
            value = value*(count*span+1)+digit
        return value.to_bytes(length(self.spans(),count),"little")

    def restore(self,buf,count):
        check(len(buf)==length(self.spans(),count))
        q = int.from_bytes(buf,"little")
        digits = []
        for _,_,span in reversed(self.fields):
            q,x = divmod(q,1+count*span)
            digits.append(x)
        check(q==0)
        predictor = [count,*reversed(digits)]
        scores = []
        for den,terms in self.reconstruction:
            total = sum(predictor[i]*factor for i,factor in terms)
            check(total%den==0 and 0<=total<=110*count*den)
            scores.append(total//den)
        check(self.pack(scores,count)==buf)
        return tuple(scores)

    def encode(self,row,count):
        data = self.pack(row,count)
        check(self.restore(data,count)==tuple(row))
        return data


def certified(model):
    table,_ = model
    return Codec.make(tuple(value+10 for value in atom[:n.ARMS]) for atom in table.dictionary)
