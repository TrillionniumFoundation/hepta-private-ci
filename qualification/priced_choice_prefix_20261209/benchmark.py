"""As-run standalone comparison, with the old producer supplied as a source file."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from platform import python_version, machine
from statistics import median
from time import perf_counter_ns
from types import SimpleNamespace
import json
import os
import sys

from hepta_cells import priced_choice as new
from hepta_cells.component_types import digest
from hepta_cells.numeric_choice import MeasurementDomain,MeasurementInterval,REQUEST_SCHEMA

old_path,destination=map(Path,sys.argv[1:])
spec=spec_from_file_location("hepta_cells.priced_choice_baseline",old_path)
old=module_from_spec(spec);sys.modules[spec.name]=old;spec.loader.exec_module(old)
domain=MeasurementDomain(digest("bench-source"),"bounded_integer","tick",1)
bundle=digest("bench-configuration");prior_source=digest("bench-prior")
if hasattr(os,"sched_getaffinity"):
    allowed=sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0,{allowed[0]})
else:allowed=[]

class CountedPoints:
    def __init__(self, points):
        self.points=points
        self.probes=0
    def __len__(self):
        return len(self.points)
    def __getitem__(self, index):
        self.probes+=1
        return self.points[index]
    def __iter__(self):
        for point in self.points:
            self.probes+=1
            yield point

def record(x,lo,hi):
    return {"schema":REQUEST_SCHEMA,"direction":"higher","observations":[
        MeasurementInterval("a",x,x).record(domain),MeasurementInterval("b",lo,hi).record(domain)]}

def sizes(prior):
    index=prior._prefix_counts
    assert type(index) is bytes
    return {"packed_payload":len(index),"bytes_object_with_header":sys.getsizeof(index),
            "additional_reachable_vs_supplied_points_and_domain":sys.getsizeof(index)}

def prober(module,cell,req,support_mode):
    if support_mode=="order_proven":return 0
    counted=CountedPoints(cell.prior.points)
    p=SimpleNamespace(points=counted)
    if hasattr(cell.prior,"_prefix_counts"):p._prefix_counts=cell.prior._prefix_counts
    known,unknown=req["observations"]
    assert module._winner_mass(known,unknown,req["direction"],p)==module._winner_mass(known,unknown,req["direction"],cell.prior)
    return counted.probes

panels=[]
for n in (0,1,8,64,512,2048):
    pts=tuple((4*i-4096,1+(7*i)%19) for i in range(n))
    initial=[[],[]]
    for rep in range(9):
        for idx in ((0,1) if rep%2==0 else (1,0)):
            m=(old,new)[idx];t=perf_counter_ns()
            p=m.ValuePrior(domain,prior_source,pts)
            initial[idx].append(perf_counter_ns()-t)
    cells=[m.PricedIntervalChoiceCell(domain,bundle,m.ValuePrior(domain,prior_source,pts),m.ReadPrice(1,5)) for m in (old,new)]
    assert cells[0].identity==cells[1].identity and cells[0].prior.identity_digest==cells[1].prior.identity_digest
    lower=-4098;upper=max(-4092,4*(n-1)-4094);center=4*(n//2)-4096
    windows={"wide":record(center,lower,upper),"narrow":record(center,center-1,center+1),
             "gap":record(center+2,center+1,center+3),"proven":record(upper+2,lower,upper),"exact":record(center,center+1,center+1)}
    cases={}
    for name,req in windows.items():
        before,after=(c.step(req,{"calls":0},{}) for c in cells)
        assert before==after and before.work_units==n+2
        times=[[],[]]
        for rep in range(9):
            for idx in ((0,1) if rep%2==0 else (1,0)):
                c=cells[idx];t=perf_counter_ns()
                for _ in range(160):c.step(req,{"calls":0},{})
                times[idx].append(perf_counter_ns()-t)
        probes=[prober(m,c,req,before.output["support_mode"]) for m,c in zip((old,new),cells)]
        cases[name]={"ns_per_batch_160":times,"median_ns_per_step":[median(a)/160 for a in times],
                     "support_probes":probes,"reported_work_units":before.work_units,"decision":before.output}
    panels.append({"support":n,"prior_source_digest":cells[0].prior.identity_digest,"construction_ns":initial,
                   "construction_median_ns":list(map(median,initial)),"prefix_bytes":sizes(cells[1].prior),
                   "instance_dict_shallow_bytes":[sys.getsizeof(vars(c.prior)) for c in cells],"cases":cases})
out={"python":python_version(),"machine":machine(),"affinity_pinned":allowed[0] if allowed else None,"samples":9,"batch":160,
     "elapsed_scope":"step including input validation, hashes, actions and work accounting; excludes owner and instrumentation",
     "support_probes_scope":"instrumented real mass helper reports visited original (tick,count) pairs; excludes prefix integer fetches and machine instructions",
     "panels":panels}
destination.write_text(json.dumps(out,sort_keys=True,indent=2)+"\n")
