"""Single-thread native and scalar update timing on the fixed grid subset."""
from pathlib import Path
from statistics import median
import datetime
import hashlib
import json
import os
import resource
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from compare import PARENT,build,load_frozen,np,check,batch
from series_bridge import array16,VEC,OUT
from series_oracle import S,oracle


def clock():
    return time.perf_counter_ns(),time.thread_time_ns()


def measure(fn,n,reps):
    t,c = clock()
    for _ in range(reps):
        fn()
    u,v = clock()
    return [(u-t)/(n*reps*1000),(v-c)/(n*reps*1000)]


def bench(fn,data,apportion,j,n):
    lm,ref,_,_ = data
    w = ref[:n,j]
    scale = np.exp(lm[:n,j]-lm[:n,j].max(1,keepdims=True))
    q = np.rint(scale*S).astype("<u4")
    x,y = array16(w),array16(q)
    out = np.empty((n,82),"<u8")
    a,b,c = x.ctypes.data,y.ctypes.data,out.ctypes.data
    def native():
        for i in range(n):
            k,d = i*VEC.size,i*OUT.size
            check(fn(a+k,VEC.size,b+k,VEC.size,c+d,OUT.size)==0)
        return out
    def scalar():
        result = np.empty((n,82),"<u8")
        for i in range(n):
            r = oracle(VEC.unpack_from(x,VEC.size*i),VEC.unpack_from(y,VEC.size*i))
            OUT.pack_into(result,i*OUT.size,*r)
        return result
    def prepare():
        return np.rint(scale*S).astype("<u4")
    jobs = dict(native_ffi=native,hia_batch=lambda:batch(fn,w,q,False),scalar=scalar,
                float_primary=lambda:apportion(w*scale),quantize=prepare,
                hia_with_quantize=lambda:batch(fn,w,prepare(),False))
    expected = batch(fn,w,q)
    for key,job in jobs.items():
        want = ref[:n,j+1] if key=="float_primary" else q if key=="quantize" else expected
        check(np.array_equal(job(),want),key)
    keys = list(jobs)
    values = {key:[] for key in keys}
    reps = max(1,1024//n)
    for repeat in range(6):
        order = keys[repeat:]+keys[:repeat]
        for key in order:
            values[key].append(measure(jobs[key],n,reps))
    return dict(rows=n,step=j,repeats=reps,raw=values,
                us_row={k:[median(x) for x in zip(*v)] for k,v in values.items()})


def status():
    return dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
                load=os.getloadavg(),threads=len(os.listdir("/proc/self/task")),
                max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=="__main__":
    checksum,data = load_frozen("grid")
    sys.path.insert(0,str(PARENT))
    from integer_mix import apportion
    affinity = sorted(os.sched_getaffinity(0))
    cpu = affinity[(len(affinity)*2)//3]
    os.sched_setaffinity(0,{cpu})
    start = status()
    t,c = clock()
    with build() as (fn,receipt):
        u,v = clock()
        entries = [bench(fn,data,apportion,j,n) for j in (0,127) for n in (1,32,2048)]
    finish = status()
    check(start["threads"]==finish["threads"]==1)
    result = dict(start=start,finish=finish,pinned_cpu=cpu,setup_us=[(u-t)/1000,(v-c)/1000],
                  grid_sha256=checksum,build=receipt,entries=entries)
    raw = (json.dumps(result,sort_keys=True,indent=1,allow_nan=False)+"\n").encode()
    if len(sys.argv)==2:
        with Path(sys.argv[1]).open("xb") as fp:
            fp.write(raw)
    else:
        print(raw.decode())
