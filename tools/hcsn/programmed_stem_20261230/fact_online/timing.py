"""Same traces and kernels. Timings exclude generation, setup, truth and report I/O."""
import sys,gc,time,statistics,tracemalloc,json
from pathlib import Path
from online import Cell,POLICIES
from workload import timed,stamp
from qualify import verify,check


def start(policy,initial):
    c=Cell(64,policy)
    for e in initial:c.submit(c.epoch,e)
    c.metrics.clear()
    return c


def trial(case,policy):
    initial,commands,pairs=case
    c=start(policy,initial)
    writes=reads=0
    answers=[]
    clock=time.perf_counter_ns
    for e,(a,b) in zip(commands,pairs,strict=True):
        t0=clock()
        c.submit(c.epoch,e)
        t1=clock()
        z=c.read(a,b)
        t2=clock()
        answers.append(z)
        writes+=t1-t0
        reads+=t2-t1
    return writes,reads,stamp(answers),c.metrics


def sizes(case,policy):
    gc.collect()
    tracemalloc.start()
    initial,commands,pairs=case
    c=start(policy,initial)
    tracemalloc.reset_peak()
    for e in commands:c.submit(c.epoch,e)
    kept,peak=tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return dict(retained=kept,peak=peak)


def stats(samples):
    return dict(ns=samples,median_ns=statistics.median(samples),low_ns=min(samples),high_ns=max(samples))


def bench():
    result=dict(lock=verify(),units='nanoseconds per full trace',
                repeat=7,thread='single',python=list(sys.version_info[:3]))
    for kind in ('rows','spine','duplicates'):
        case=timed(kind)
        data={p:dict(write=[],read=[]) for p in POLICIES}
        key=None
        for p in POLICIES:
            _,_,signature,m=trial(case,p)
            if key is None:key=signature
            check(key==signature)
            data[p]['metrics']=m
        for i in range(7):
            order=POLICIES[i%4:]+POLICIES[:i%4]
            for p in order:
                gc.collect()
                gc.disable()
                try:w,r,h,m=trial(case,p)
                finally:gc.enable()
                check(h==key and m==data[p]['metrics'])
                data[p]['write'].append(w)
                data[p]['read'].append(r)
        for p,item in data.items():
            item['write']=stats(item['write'])
            item['read']=stats(item['read'])
            item['python_traced_bytes']=sizes(case,p)
        print(kind,[(p,round(out['write']['median_ns']/1e6,3),out['python_traced_bytes']['peak'])
              for p,out in data.items()],flush=True)
        result[kind]=dict(events=len(case[1]),input=stamp(case),output=key,results=data)
    return result


if __name__=='__main__':
    report=bench()
    with Path(sys.argv[1]).open('x') as out:
        out.write(json.dumps(report,sort_keys=True,indent=1)+'\n')
