"""Re-run the exact line solver with the three existing and two new paths."""
from time import perf_counter_ns

from ..direct_line.dyadic import prepare
from ..direct_line.solver import PRIMARY
from ..direct_native.bench import REPEATS,counters,run_once,verify
from ..direct_native.operations import Native
from ..model import check
from .adapter import Packed,kept
from .checks import audit


METHODS = ("integer","hia","c","packed_hia","packed_c")


def make(rows,method,calls):
    if method=="integer":
        return [prepare(a,y) for a,y in rows]
    cls = Packed if method.startswith("packed_") else Native
    return [cls(a,y,calls[method.removeprefix("packed_")]) for a,y in rows]


class Audited:
    def __init__(self,item,src):
        self.item = item
        self.source = src
        if isinstance(item,Packed):
            audit(item,src)
        self.forward = self.backward = 0

    def residual(self,x,subtract=True):
        result = self.item.residual(x,subtract)
        self.forward += 1
        check(self.source.residual(x,subtract)==result,"residual")
        return result

    def gradient(self,r):
        result = self.item.gradient(r)
        self.backward += 1
        check(self.source.gradient(r)==result,"gradient")
        return result


def calibrate(rows,cap,center,method,calls,expected,model):
    start = perf_counter_ns()
    data = make(rows,method,calls)
    wrappers = [Audited(item,prepare(a,y)) for item,(a,y) in zip(data,rows,strict=True)]
    out,_ = run_once(rows,wrappers,cap,center)
    verify(out,expected,model)
    record = dict(matrix_bytes=kept(data),residuals=sum(w.forward for w in wrappers),
                  gradients=sum(w.backward for w in wrappers),cost=counters(data)[1])
    return record,dict(warm=perf_counter_ns()-start,pairs=[])


def pair(rows,cap,center,method,calls,expected,model,cost):
    start = perf_counter_ns()
    data = make(rows,method,calls)
    prepared = perf_counter_ns()
    out,cold = run_once(rows,data,cap,center)
    cold["verification"] = verify(out,expected,model)
    cold["preparation"] = prepared-start
    cold["standalone"] = cold["preparation"]+cold["training"]
    cold["stages"],first = counters(data)
    check(first==cost,"cold counters")
    out,warm = run_once(rows,data,cap,center)
    warm["verification"] = verify(out,expected,model)
    warm["stages"],second = counters(data)
    check({k:v for k,v in cost.items() if k!="retained_bytes"}==second,"warm counters")
    return dict(cold=cold,reused=warm)


def benchmark(rows,index,center,old,model,calls):
    expected = old["variants"][PRIMARY]
    cap = old["cap"]
    records,timing = {},{}
    for i in range(len(METHODS)):
        name = METHODS[(index+i)%len(METHODS)]
        records[name],timing[name] = calibrate(rows,cap,center,name,calls,expected,model)
    check(records["hia"]==records["c"] and records["packed_hia"]==records["packed_c"]
          and records["hia"]["cost"]==records["packed_hia"]["cost"],"native paths")
    for j in range(REPEATS):
        for i in range(len(METHODS)):
            name = METHODS[(index+i+j)%len(METHODS)]
            times = pair(rows,cap,center,name,calls,expected,model,records[name]["cost"])
            timing[name]["pairs"].append(times)
    return dict(methods=records,spent=expected["spent"],cap=cap,steps=len(expected["steps"]),
                accepted=sum(s[1] for s in expected["steps"]),gap=expected["gap"],
                source_bytes=sum(a.nbytes+y.nbytes for a,y in rows),
                min_owner=min(len(y) for a,y in rows),max_owner=max(len(y) for a,y in rows)),timing
