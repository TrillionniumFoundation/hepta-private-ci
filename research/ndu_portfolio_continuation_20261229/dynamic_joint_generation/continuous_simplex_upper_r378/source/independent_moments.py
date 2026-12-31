"""Independent raw atom construction in twenty-variable monomial coordinates."""
import hashlib
import json
from fractions import Fraction as Q
from itertools import product
from math import factorial

ORIGIN = (0,)*20

def compositions(n,k=4):
    if k == 1:
        yield (n,)
        return
    for first in range(n+1):
        for rest in compositions(n-first,k-1):
            yield (first,)+rest

def multinomial(n, powers):
    value = factorial(n)
    for power in powers:
        value //= factorial(power)
    return value

class Raw:
    def __init__(self, work):
        self.work = work

    def normalize(self, entries):
        result = {}
        for powers,coefficient in entries:
            if len(powers) != 20 or sum(powers[:4]) > 8 or sum(powers[4:]) > 2:
                raise ArithmeticError("independent monomial degree")
            coefficient = self.work.add(result.get(powers,Q(0)),coefficient)
            if coefficient:
                result[powers] = coefficient
            else:
                result.pop(powers,None)
        return self.work.size(result)

    def literal(self,value):
        value = self.work.seen(value)
        return {ORIGIN:value} if value else {}

    def variable(self,index,value=1):
        powers = [0]*20
        powers[index] = 1
        value = self.work.seen(value)
        return {tuple(powers):value} if value else {}

    def sum(self,*polys):
        return self.normalize((e,c) for p in polys for e,c in p.items())

    def scale(self,poly,value):
        return self.normalize((e,self.work.mul(c,value)) for e,c in poly.items())

    def product(self,a,b):
        return self.normalize((tuple(x+y for x,y in zip(e,f)),self.work.mul(c,d))
                              for e,c in a.items() for f,d in b.items())

    def derivative(self,poly,i,j):
        def entries():
            for e,c in poly.items():
                for coordinate,sign in ((i,1),(j,-1)):
                    if e[coordinate]:
                        dest = list(e)
                        dest[coordinate] -= 1
                        yield tuple(dest),self.work.mul(c,sign*e[coordinate])
        return self.normalize(entries())

def pin(poly):
    canonical = []
    for powers,coefficient in poly.items():
        theta = tuple(i for i,n in enumerate(powers[4:]) for _ in range(n))
        canonical.append((powers[:4],theta,coefficient))
    rows = [[list(a),list(t),str(c)] for a,t,c in sorted(canonical)]
    raw = json.dumps(rows,separators=(",",":"),ensure_ascii=True).encode()
    return {"terms":len(poly),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def raw_moments(progress,work):
    algebra = Raw(work)
    probabilities = ((Q(1,8),Q(1,6),Q(1,10),Q(1,12)),
                     (Q(1,6),Q(1,8),Q(1,12),Q(1,10)))
    rate = ((Q(1,3),Q(1,4),Q(1,5),Q(1,6)),
            (Q(1,4),Q(1,3),Q(1,6),Q(1,5)))
    latent = (Q(1,3),Q(2,3))
    fee_slopes = ((1,2,3,1),(2,3,1,2))
    mean,second,total = {},{},{}
    for h in (0,1):
        for bits in product((0,1),repeat=4):
            if any(done and success for done,success in zip(progress,bits)):
                continue
            probability = algebra.literal(latent[h])
            for i in range(4):
                if progress[i]:
                    continue
                u = algebra.sum(algebra.literal(probabilities[h][i]),
                                algebra.variable(i,rate[h][i]))
                if bits[i] == 0:
                    u = algebra.sum(algebra.literal(1),algebra.scale(u,-1))
                probability = algebra.product(probability,u)
            nxt = tuple(max(progress[i],bits[i]) for i in range(4))
            index = 8*nxt[0]+4*nxt[1]+2*nxt[2]+nxt[3]
            y = {} if index == 15 else algebra.variable(4+index)
            y = algebra.sum(y,algebra.literal(-Q(1+h+bits[0]+2*bits[1]+3*bits[2]+4*bits[3],128)),
                            *(algebra.variable(i,-Q(fee_slopes[h][i],256)) for i in range(4)))
            mean = algebra.sum(mean,algebra.product(probability,y))
            second = algebra.sum(second,algebra.product(probability,algebra.product(y,y)))
            total = algebra.sum(total,probability)
    if total != algebra.literal(1):
        raise ArithmeticError("independent raw mass identity")
    variance = algebra.sum(second,algebra.scale(algebra.product(mean,mean),-1))
    return algebra,mean,second,variance

def homogenize(poly, degree, algebra):
    def expanded():
        for powers,coefficient in poly.items():
            remaining = degree-sum(powers[:4])
            if remaining < 0:
                raise ArithmeticError("degree elevation too small")
            for extra in compositions(remaining):
                target = tuple(powers[i]+extra[i] for i in range(4))+powers[4:]
                yield target,algebra.work.mul(coefficient,multinomial(remaining,extra))
    return algebra.normalize(expanded())

def to_bernstein(homogeneous,degree,algebra,active=None):
    indices = tuple(a for a in compositions(degree)
                    if active is None or all(not a[i] or i in active for i in range(4)))
    out = {a:{} for a in indices}
    for powers,coefficient in homogeneous.items():
        alpha = powers[:4]
        if sum(alpha) != degree:
            raise ArithmeticError("homogeneous derivative degree")
        if alpha not in out:
            continue
        theta = tuple(i for i,n in enumerate(powers[4:]) for _ in range(n))
        coefficient = algebra.work.div(coefficient,Q(multinomial(degree,alpha)))
        target = out[alpha]
        value = algebra.work.add(target.get(theta,Q(0)),coefficient)
        if value:
            target[theta] = value
        else:
            target.pop(theta,None)
    return out
