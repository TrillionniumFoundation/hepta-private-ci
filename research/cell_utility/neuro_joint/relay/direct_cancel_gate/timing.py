"""Conformance timing, a local diagnostic in a separate replay."""
from time import perf_counter_ns,process_time_ns
from fractions import Fraction as F
import ctypes as C
import subprocess
from ..direct_repeated.study import check
from .gate import native,test,rounding,packed


def measure(cases):
    def bench(fn,rounds,expect):
        t,c = perf_counter_ns(),process_time_ns()
        total = fn(rounds)
        wall,cpu = perf_counter_ns()-t,process_time_ns()-c
        check(total==rounds*expect,"timing totals")
        return dict(repeats=rounds,wall_ns=wall,cpu_ns=cpu)
    count = len(cases)
    exact = sum(test(v,b,r,p)[0] for a,ok,v,b,r,p in cases)
    wanted = sum(ok for a,ok,v,b,r,p in cases)
    t = perf_counter_ns()
    with native() as lib:
        build = perf_counter_ns()-t
        t,c = perf_counter_ns(),process_time_ns()
        rows = [packed(rounding(v),b,r,p) for a,ok,v,b,r,p in cases]
        buf = (C.c_uint32*(5*count))(*(z for row in rows for z in row))
        marshal = dict(wall_ns=perf_counter_ns()-t,cpu_ns=process_time_ns()-c)
        check(rows==[a for a,*_ in cases],"packing")
        return dict(cases=count,accepted=wanted,exact=exact,build_ns=build,marshal=marshal,
                    cc=subprocess.check_output(["cc","-dumpfullversion"]).decode().strip(),
                    single=bench(lambda n:sum(lib.check_gate(*a) for _ in range(n) for a in rows),10,wanted),
                    batch=bench(lambda n:lib.batch(buf,count,n),1000,wanted),
                    python=bench(lambda n:sum(test(v,b,r,p)[0] for _ in range(n)
                                               for a,ok,v,b,r,p in cases),1,exact))
