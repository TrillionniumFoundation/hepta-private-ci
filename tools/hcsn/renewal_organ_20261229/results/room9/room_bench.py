"""Paired single-thread HIA arithmetic benchmark. No parallel workers or GPU."""
from pathlib import Path
import ctypes as C
import json,sys,time,hashlib,random,statistics
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from room_native import Kernel,N,WIDTHS,PINS
from room_validate import archive,plain,alternative
import room_memory as ref
def measure(K,mode,n,seed=202612290912):
    rng=random.Random(seed)
    modes=list(WIDTHS)
    initial=0
    if mode=='read':
        initial=N-1
        events=[10]*n
    else:
        modes=[p for p in modes if p not in ('roomfreeze','roomread')]
        letters=list(range(7 if mode=='small' else 10))+[10]
        events=[rng.choice(letters) for _ in range(n)]
    commands=[e+(rng.randrange(1,10)<<4) for e in events]
    st=ref.unrank(9,initial)
    p=plain(st)
    def init(k):
        return dict(room31=initial,fast31=initial,room32=2*initial-int(initial>0),
               fast32=2*initial-int(initial>0),radix32=alternative(st),plain40=p,
               plain41=2*p-int(initial>0),roomread=archive(initial),roomfreeze=initial)[k]
    rows={k:(C.c_uint64*(n+1))(init(k),*commands) for k in modes}
    resp=(C.c_uint64*n)()
    ib=C.sizeof(rows['room31']);ob=C.sizeof(resp)
    checks={}
    times={k:[] for k in modes}
    for repeat in range(10):
        rng.shuffle(modes)
        for k in modes:
            fn=K.fn[k];x=rows[k]
            t=time.perf_counter_ns();c=time.thread_time_ns()
            status=fn(x,ib,resp,ob)
            spent=time.thread_time_ns()-c;wall=time.perf_counter_ns()-t
            assert status==0
            if repeat==0:
                checks[k]=hashlib.sha256(bytes(v>>48 for v in resp)).hexdigest()
            else:times[k].append([wall,spent])
    assert len(set(checks.values()))==1
    cost={}
    for k,vals in times.items():
        w,c=map(list,zip(*vals))
        wall=statistics.median(w);cpu=statistics.median(c)
        cost[k]=dict(wall_ns=round(wall/n,2),cpu_ns=round(cpu/n,2),
            rows_per_second=round(n*1e9/wall),wall_min_ns=round(min(w)/n,2),
            wall_max_ns=round(max(w)/n,2),samples_ns=vals)
    print(mode,[(k,v['cpu_ns'],v['rows_per_second']) for k,v in cost.items()],flush=True)
    return dict(rows=n,commands_hash=hashlib.sha256(bytes(commands)).hexdigest(),
       answers_hash=next(iter(checks.values())),timing=cost)
def main():
    k=Kernel(sys.argv[1])
    out={mode:measure(k,mode,65536,i) for i,mode in enumerate(('small','full','read'),202612290912)}
    data=dict(trials=out,elf=PINS,source=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              threads=1,rounds=9,warmup=1,unit='ns per operation except rows_per_second and samples_ns')
    (HERE/'room_timing.json').write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
