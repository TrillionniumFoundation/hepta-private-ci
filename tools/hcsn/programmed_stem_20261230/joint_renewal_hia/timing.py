"""Short, warm, single-thread chain timing. Excludes loading and proof checks."""
from pathlib import Path
import datetime
import json
import os
import sys
import time
from statistics import median
sys.path.insert(0,str(Path(__file__).resolve().parent))
from age_runtime import np,check
from age_fields import sources,start,Q
from age_oracle import Bridge,exact_step
from age_native import build


def now():
    return time.perf_counter_ns(),time.thread_time_ns()


def run(fn,inputs,tag):
    meta,L,split,b,p,r,*_ = inputs
    k = 6*L
    native = Bridge(fn,b,len(p),split)
    first = tuple(y*(Q//4) for y in start(L,tag))
    def hia():
        state,hi,lo = first,0,0
        for _ in range(k):
            tr = native.activate(state,hi,lo)
            state = tr[:len(p)]
            hi,lo = tr[-2:]
        return state,hi,lo
    def integer():
        state,cum = list(first),0
        for _ in range(k):
            tr = exact_step(state,p,r,cum)[0]
            state = tr[:len(p)]
            cum = tr[-2]*Q+tr[-1]
        return state,*divmod(cum,Q)
    w = np.array(first,"<f8")/Q
    a = np.array(p,"<f8")/Q
    y = np.array(r,"<f8")/Q
    def fp64():
        x,score = w,0.
        for _ in range(k):
            score += x@y
            x = x@a
        return x,score
    expected = integer()
    check(hia()==expected)
    _,score = fp64()
    check(abs(score-(expected[1]*Q+expected[2])/Q**2)<1e-9)
    names = ["hia","integer","numpy"]
    tasks = dict(hia=hia,integer=integer,numpy=fp64)
    values = {name:[] for name in names}
    for _ in range(6):
        for name in names:
            t,c = now()
            tasks[name]()
            u,v = now()
            values[name].append([u-t,v-c])
        names = names[1:]+names[:1]
    return dict(key=meta["key"],L=L,initial=tag,steps=k,elapsed_ns=values,
                per_step_us={name:[median(z)/(k*1000) for z in zip(*vals)] for name,vals in values.items()})


def status():
    return dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                load=os.getloadavg(),threads=len(os.listdir("/proc/self/task")))


if __name__=="__main__":
    cpus = sorted(os.sched_getaffinity(0))
    core = cpus[len(cpus)//2]
    os.sched_setaffinity(0,{core})
    begin = status()
    a,c = now()
    with build() as (fn,receipt):
        b,d = now()
        records = [run(fn,case,tag) for case in sources() if "m0_" in case[0]["key"] for tag in (0,1)]
    end = status()
    check(len(records)==12 and begin["threads"]==end["threads"]==1)
    data = dict(start=begin,end=end,build=receipt,core=core,setup_ns=[b-a,d-c],records=records)
    output = json.dumps(data,sort_keys=True,allow_nan=False,indent=1)+"\n"
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open("x") as fp:
            fp.write(output)
    else:
        print(output,end="")
