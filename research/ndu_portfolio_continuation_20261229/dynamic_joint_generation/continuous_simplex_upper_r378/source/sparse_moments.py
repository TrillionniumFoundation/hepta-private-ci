"""Candidate symbolic moments, using conditional fee normalization (B3)."""
import hashlib
import json
from fractions import Fraction as Q
from itertools import product
from fixed_spec import BASE, RATE, WEIGHTS, label_index

ZERO_A = (0,0,0,0)

class Algebra:
    def __init__(self, work):
        self.work = work

    def constant(self, value):
        value = self.work.seen(value)
        return {(ZERO_A,()):value} if value else {}

    def allocation(self, i, coefficient=1):
        a = [0]*4
        a[i] = 1
        value = self.work.seen(coefficient)
        return {(tuple(a),()):value} if value else {}

    def theta(self, index):
        return {} if index == 15 else {(ZERO_A,(index,)):Q(1)}

    def merge(self, terms):
        out = {}
        for key,value in terms:
            if sum(key[0]) > 8 or len(key[1]) > 2:
                raise ValueError("symbolic degree exceeds frozen contract")
            value = self.work.seen(value)
            updated = self.work.add(out.get(key,Q(0)),value)
            if updated:
                out[key] = updated
            else:
                out.pop(key,None)
        return self.work.size(out)

    def add(self, *polys):
        return self.merge((key,value) for poly in polys for key,value in poly.items())

    def scale(self, poly, value):
        return self.merge((key,self.work.mul(c,value)) for key,c in poly.items())

    def mul(self, left, right):
        def products():
            for (a,t),c in left.items():
                for (b,u),d in right.items():
                    yield (tuple(x+y for x,y in zip(a,b)),tuple(sorted(t+u))),self.work.mul(c,d)
        return self.merge(products())

    def sub(self, left, right):
        return self.add(left,self.scale(right,Q(-1)))

def canonical_rows(poly):
    return [[list(a),list(t),str(c)] for (a,t),c in sorted(poly.items())]

def polynomial_pin(poly):
    payload = json.dumps(canonical_rows(poly),separators=(",",":"),ensure_ascii=True).encode()
    return {"terms":len(poly),"bytes":len(payload),"sha256":hashlib.sha256(payload).hexdigest()}

def moments(progress, work):
    alg = Algebra(work)
    mean = {}
    second = {}
    total_mass = {}
    for h,weight in enumerate(WEIGHTS):
        conditional_mean = {}
        conditional_second = {}
        mass = {}
        for bits in product((0,1),repeat=4):
            if any(progress[i] and bits[i] for i in range(4)):
                continue
            probability = alg.constant(weight)
            for i,bit in enumerate(bits):
                if progress[i]:
                    continue
                success = alg.add(alg.constant(BASE[h][i]),alg.allocation(i,RATE[h][i]))
                factor = success if bit else alg.sub(alg.constant(1),success)
                probability = alg.mul(probability,factor)
            next_label = tuple(int(progress[i] or bits[i]) for i in range(4))
            event_fee = Q(1+h+sum((i+1)*bits[i] for i in range(4)),128)
            payoff_without_slope = alg.sub(alg.theta(label_index(next_label)),alg.constant(event_fee))
            conditional_mean = alg.add(conditional_mean,alg.mul(probability,payoff_without_slope))
            conditional_second = alg.add(conditional_second,
                alg.mul(probability,alg.mul(payoff_without_slope,payoff_without_slope)))
            mass = alg.add(mass,probability)
        if mass != alg.constant(weight):
            raise ArithmeticError("symbolic latent normalization")
        slope = alg.add(*(alg.allocation(i,Q(1+(i+h)%3,256)) for i in range(4)))
        mean = alg.add(mean,conditional_mean,alg.scale(slope,-weight))
        second = alg.add(second,conditional_second,
            alg.scale(alg.mul(slope,conditional_mean),Q(-2)),
            alg.scale(alg.mul(slope,slope),weight))
        total_mass = alg.add(total_mass,mass)
    if total_mass != alg.constant(1):
        raise ArithmeticError("symbolic joint normalization")
    variance = alg.sub(second,alg.mul(mean,mean))
    if any(sum(a)>4 for a,t in mean) or any(sum(a)>5 for a,t in second):
        raise ArithmeticError("normalized allocation degree identity")
    return {"mean":mean,"second":second,"variance":variance,
            "pins":{"mean":polynomial_pin(mean),"second":polynomial_pin(second),
                    "variance":polynomial_pin(variance)}}
