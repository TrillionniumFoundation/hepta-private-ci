"""Warm CPU measurements. Timings and traced heap peaks are local observations."""
import argparse
import gc
import json
import platform
from pathlib import Path
import sys
from time import perf_counter_ns as tic
import tracemalloc
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from action_stream.audit import check,digest,source,s,load

MILLISECONDS=1_000_000
COLUMNS=("bank","first","bank_eos","scan","replay","twice","encode","clock","static","transformer",
         "whole_clock","whole_static","whole_transformer")


def observed(text):
    # Complete one-pass prediction, without intermediate decision requests.
    t0=tic()
    z=s.Stream().feed(s.token_source(text))
    t1=tic()
    actual=z.decision()
    t2=tic()
    bank=t2-t0
    eos=t2-t1
    # A separate invocation measures time to one tentative prediction.
    t0=tic()
    first=s.Stream()
    it=iter(s.token_source(text))
    first_token=next(it,None)
    if first_token is not None:
        first.push(first_token)
    first.decision()
    prefix=tic()-t0
    t0=tic()
    state=s.summarize(s.token_source(text))
    t1=tic()
    two,_=s.replay_result(state,s.token_source(text))
    t2=tic()
    scan=t1-t0
    second=t2-t1
    t0=tic()
    x=s.f.encode(text)
    front=tic()-t0
    results=[]
    for arm in ("clock","static","transformer"):
        t0=tic()
        h=s.f.choose(x,s.f.infer(x,arm),s.WEIGHTS)
        results.append(tic()-t0)
        if arm=="clock":
            check(actual==two==h,"timing path drift")
    return [bank,prefix,eos,scan,second,scan+second,front,*results,*[front+v for v in results]]


def stats(rows):
    a=np.asarray(rows,dtype=float)/MILLISECONDS
    return {name:np.round(values,6).tolist() for name,values in
            [("p50_ms",np.median(a,axis=0)),("p95_ms",np.percentile(a,95,axis=0)),
             ("mean_ms",a.mean(axis=0))]}


def peak(fn):
    gc.collect()
    tracemalloc.start()
    try:
        fn()
        return int(tracemalloc.get_traced_memory()[1])
    finally:
        tracemalloc.stop()


def memory(text):
    x=s.f.encode(text)
    bank=s.Stream().feed(s.token_source(text))
    f=s.f
    return dict(n=len(x),bank_lanes=bank.max_lanes,bank_work=bank.work,
        snapshot=len(bank.checkpoint()),full_attention_tensor=3*len(x)*len(x)*8,
        traced_peak_bytes=dict(bank=peak(lambda:s.predict(text)),twice=peak(lambda:s.predict_twice(text)),
          encode=peak(lambda:f.encode(text)),**{arm:peak(lambda:f.choose(x,f.infer(x,arm),s.WEIGHTS))
                                      for arm in ("clock","static","transformer")}))


def measure(path):
    data=load(path)
    check(set(data)=={"en-US","zh-CN"},"view")
    for _ in range(4):
        observed("when alarm z z cancel")
    result=dict(source={**source(),"benchmark.py":digest(Path(__file__).read_bytes())},
        python=platform.python_version(),numpy=np.__version__,columns=COLUMNS,
        repeats=5,known={},lengths={},units="milliseconds and bytes",executed=False,authority="DENY_ALL")
    for loc in ("en-US","zh-CN"):
        rows=data[loc]
        observed_values=[observed(t) for _,t,_ in rows]
        longest=max((t for _,t,_ in rows),key=lambda text:len(s.f.tokens(text)))
        result["known"][loc]=dict(n=len(rows),longest=memory(longest),**stats(observed_values))
        print(loc,result["known"][loc]["p50_ms"],flush=True)
    for n in (1,8,32,128,512):
        text="alarm" if n==1 else " ".join(["when","alarm"]+["z"]*(n-3)+["cancel"])
        observed(text)
        values=[observed(text) for _ in range(result["repeats"])]
        result["lengths"][str(n)]=dict(**stats(values),**memory(text))
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("view",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    record=(json.dumps(measure(args.view),indent=1,sort_keys=True,allow_nan=False)+"\n").encode()
    if args.save:
        with (HERE/"TIMINGS.json").open("xb") as out:
            out.write(record)
    else:
        print(record.decode())
    print("timing digest",digest(record))
