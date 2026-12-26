"""Compare v8 and v9 with exactly the same local input adapter."""
from time import perf_counter_ns,process_time_ns

from ..direct_line.solver import PRIMARY
from ..direct_native.bench import REPEATS,counters,run_once,verify
from ..direct_packed.bench import calibrate,make
from ..model import check


METHODS = ("integer","packed_hia","packed_word","packed_inline","packed_c")


def pair(rows,cap,center,method,calls,expected,model,cost):
    cpu = process_time_ns()
    start = perf_counter_ns()
    data = make(rows,method,calls)
    prepared = perf_counter_ns()
    out,cold = run_once(rows,data,cap,center)
    cold["cpu_with_audit"] = process_time_ns()-cpu
    cold["verification"] = verify(out,expected,model)
    cold["preparation"] = prepared-start
    cold["standalone"] = cold["preparation"]+cold["training"]
    cold["stages"],first = counters(data)
    check(first==cost,"cold counters")
    cpu = process_time_ns()
    out,warm = run_once(rows,data,cap,center)
    warm["cpu_with_audit"] = process_time_ns()-cpu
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
    check(all(records[k]==records["packed_c"] for k in METHODS[1:]),"native paths")
    for j in range(REPEATS):
        for i in range(len(METHODS)):
            name = METHODS[(index+i+j)%len(METHODS)]
            times = pair(rows,cap,center,name,calls,expected,model,records[name]["cost"])
            timing[name]["pairs"].append(times)
    return dict(methods=records,spent=expected["spent"],cap=cap,steps=len(expected["steps"]),
                accepted=sum(s[1] for s in expected["steps"]),gap=expected["gap"],
                source_bytes=sum(a.nbytes+y.nbytes for a,y in rows),
                min_owner=min(len(y) for a,y in rows),max_owner=max(len(y) for a,y in rows)),timing
