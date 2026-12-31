"""Measure single-step reader cost, excluding compilation, file loading and oracle work."""
from pathlib import Path
import ctypes as ct
import json
import os
import sys
import time
from statistics import median
sys.path.insert(0,str(Path(__file__).resolve().parent))
from entry_common import M,STATE,Bridge,inputs,matrix,check
from entry_native import build
from dynamic import get_data,load_one,SPLITS


def load():
    fields,_,_ = inputs()
    _,entries,_ = get_data()
    dataset = []
    for i in range(5):
        field,_,_ = matrix(fields,"quadratic",i)
        for group in SPLITS.values():
            for d in group:
                dataset.append((field,load_one(entries,i,d)))
    check(len(dataset)==160)
    return dataset


def timing(fn,first,data):
    dst = ct.create_string_buffer(STATE.size)
    more = ct.create_string_buffer((4*M+5)*8)
    next_inputs = []
    def invoke(entry,where,inputs):
        for field,row in inputs:
            check(entry(field,len(field),row,len(row),where,len(where))==0)
    for field,row in data:
        invoke(first,dst,[(field,row)])
        next_inputs.append((field,dst.raw))
    invoke(fn,more,next_inputs)
    values = dict(enter=[],advance=[])
    order = [("enter",first,dst,data),("advance",fn,more,next_inputs)]
    for _ in range(8):
        for key,entry,where,inputs in order:
            a,b = time.perf_counter_ns(),time.thread_time_ns()
            invoke(entry,where,inputs)
            c,d = time.perf_counter_ns(),time.thread_time_ns()
            values[key].append([c-a,d-b])
        order.reverse()
    return dict(samples=160,elapsed_ns=values,
                us_per_call={k:[median(a)/160000 for a in zip(*v)] for k,v in values.items()})


if __name__=="__main__":
    use = sorted(os.sched_getaffinity(0))
    cpu = use[len(use)//2]
    os.sched_setaffinity(0,{cpu})
    data = load()
    with build() as (fn,first,receipt):
        report = timing(fn,first,data)
    report.update(build=receipt,cpu=cpu,threads=len(os.listdir("/proc/self/task")),
                  load=os.getloadavg(),utc=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()))
    check(report["threads"]==1)
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open("x") as fp:
            json.dump(report,fp,indent=1,sort_keys=True)
            fp.write("\n")
    print(json.dumps(report,sort_keys=True))
