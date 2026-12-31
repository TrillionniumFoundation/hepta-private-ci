"""Warm CPU samples. Excludes compilation, archive I/O, test assertions and fixture generation."""
from pathlib import Path
from statistics import median
from time import perf_counter_ns
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check import QuantityCell,graphs,reference
from audit_unit import rule,axes

def measure(cases,left,right):
    def sample(call):
        start=perf_counter_ns()
        results=[call(*args) for args in cases]
        return results,(perf_counter_ns()-start)/len(cases)
    def each(fn):
        return sample(fn)[0]
    assert each(left)==each(right)
    raw=[[],[]]
    for i in range(7):
        for j in (i%2,1-i%2):
            result,t=sample((left,right)[j])
            raw[j].append(round(t))
    return dict(n=len(cases),median_ns=[median(x) for x in raw],trials_ns=raw)

if __name__=="__main__":
    with QuantityCell(sys.argv[1]) as h:
        def exact(v,e):return reference(v,e)[0]
        result={"order":["direct","cell"],"unit":measure(list(axes(5)),rule,h._units.gate),
                "graph":measure(list(graphs()),exact,h.run)}
    print(json.dumps(result,indent=1,sort_keys=True))
