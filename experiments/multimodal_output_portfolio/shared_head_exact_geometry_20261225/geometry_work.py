"""Bounded exact geometry plus the unchanged outward-log engine interface."""
from fractions import Fraction as Q
import time
from exact_arithmetic import Invalid,ResourceLimit

LIMITS={"arithmetic_attempts":4000000,"rational_checks":16000000,
    "geometry_calls":2048,"facet_candidates":65536,"rank_calls":4096,
    "witness_checks":4096,"target_columns":104,"qual_cases":20,
    "exp_requests":0,"exp_points":0,"series_advances":0,
    "log_requests":384,"log_points":768,"log_series_advances":49216,
    "outward_rounds":300000}
BIT_CAP=16384


class Work:
    def __init__(self,deadline,emit,limits=None,bit_cap=BIT_CAP):
        self.deadline=deadline;self.emit=emit
        self.limits=dict(LIMITS if limits is None else limits)
        if (set(self.limits)!=set(LIMITS) or any(type(v) is not int or not 0<=v<=LIMITS[k]
                for k,v in self.limits.items()) or type(bit_cap) is not int or not 1<=bit_cap<=BIT_CAP):
            raise Invalid("Only tightened complete geometry limits")
        self.bit_cap=bit_cap;self.counts={k:0 for k in LIMITS}
        self.max_integer_bits=0

    def tick(self,key,n=1):
        if key not in self.counts or type(n) is not int or n<0:raise Invalid("Geometry counter")
        self.counts[key]+=n
        if self.counts[key]>self.limits[key] or time.monotonic()>self.deadline:
            self.emit("geometry_work_refused",counter=key,counts=dict(self.counts))
            raise ResourceLimit("Geometry work/deadline bound")

    def checked(self,x):
        self.tick("rational_checks")
        if type(x) is not Q:raise Invalid("Exact Fraction, not implicit float/int/bool")
        bits=max(abs(x.numerator).bit_length(),x.denominator.bit_length())
        self.max_integer_bits=max(self.max_integer_bits,bits)
        if bits>self.bit_cap:
            self.emit("geometry_integer_refused",value=x,bits=bits,cap=self.bit_cap)
            raise ResourceLimit("Geometry integer bit bound")
        return x

    def op(self,kind,a,b):
        self.checked(a);self.checked(b);self.tick("arithmetic_attempts")
        if kind=="add":value=a+b
        elif kind=="sub":value=a-b
        elif kind=="mul":value=a*b
        elif kind=="div":
            if b==0:raise Invalid("Zero exact divisor")
            value=a/b
        else:raise Invalid("Exact operation name")
        return self.checked(value)

    def add(self,a,b):return self.op("add",a,b)
    def sub(self,a,b):return self.op("sub",a,b)
    def mul(self,a,b):return self.op("mul",a,b)
    def div(self,a,b):return self.op("div",a,b)
    def total(self,values):
        result=Q()
        for x in values:result=self.add(result,x)
        return result
    def dot(self,a,b):
        if len(a)!=len(b):raise Invalid("Exact dot dimensions")
        return self.total(self.mul(x,y) for x,y in zip(a,b))
