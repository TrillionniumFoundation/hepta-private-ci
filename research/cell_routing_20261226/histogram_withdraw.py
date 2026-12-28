"""Source-level leave-one-slice-out replay from clean initial state on public data."""
from itertools import chain
from pathlib import Path
from random import Random
from time import perf_counter_ns as clock
import sys

from block_trial import language_task,evaluate
from context_checks import Full
from context_histogram import NativeHistogram,Histogram,pack_counts
from histogram_link import V,source,partition,packet,merge
from histogram_run import train
from massive_panel import body,digest,require


def trial(corpus,n,k,hist,decoder,external=None):
    task=language_task(0,n,corpus)
    start=clock()
    p,pieces=partition(corpus,n,k)
    raw=[packet(p,i,z) for i,z in enumerate(pieces)]
    prep=clock()-start
    if external is not None:
        require(raw==external,"independent encoders")
        raw=external
    start=clock()
    all_rows=merge(p,raw)
    merged=clock()-start
    require(all_rows==pack_counts(V,task.lessons),"monolithic")
    require(all_rows==merge(p,raw[::-1]),"order")
    rng=Random(52827471+n+k)
    for _ in range(5):
        copy=raw[:]
        rng.shuffle(copy)
        require(merge(p,copy)==all_rows,"permutation")
    result=dict(owners=1,cells=k,size=n,scope=p.scope,requests=p.rows,events=sum(p.counts),
                shards=p.counts,prep_ns=prep,merge_ns=merged,bytes=[len(x) for x in raw],
                data=digest(all_rows),external=external is not None,runs=[])
    for skip in [None,*range(k)]:
        ban=frozenset() if skip is None else frozenset([skip])
        use=[r for i,r in enumerate(raw) if i not in ban]
        start=clock()
        rows=merge(p,use,ban)
        elapsed=clock()-start
        direct=pack_counts(V,chain.from_iterable(z for i,z in enumerate(pieces) if i not in ban))
        require(rows==direct,"erasure")
        # Require identity of all input bytes of the clean first call. All subsequent
        # calls are pure functions of their predecessor and these same integer rows.
        require(Histogram(V,8,task.w,rows).input()==Histogram(V,8,task.w,direct).input(),"frame")
        steps=train(task,rows,Histogram,hist)
        state=steps[-1][1]
        record=dict(drop=skip,remaining=sum(t[2] for t in rows),data=digest(rows),
                    state=state,states=[s[1] for s in steps],ns=steps[-1][2],
                    merge_ns=elapsed,clean_start=digest(task.w))
        if not rows:
            require(steps[-1][0]==task.w,"no remaining data")
        if external is not None:
            second=train(task,direct,Histogram,hist)
            require([s[1] for s in second]==record["states"],"fresh fit replay")
            record["refit_ns"]=second[-1][2]
            record["test"]=evaluate(task,steps[-1][0],decoder)["test"]
        result["runs"].append(record)
    return result


def run(path,out,hist,decoder,wire):
    out.mkdir()
    corpus=source(path)
    for n,k in [(96,2)]+[(n,k) for n in (32,96,256) for k in (1,2,4,8) if (n,k)!=(96,2)]:
        packets=[Path(f"{wire}/cell{i}.bin").read_bytes() for i in range(2)] if (n,k)==(96,2) else None
        doc=trial(corpus,n,k,hist,decoder,packets)
        with (out/f"{n}_{k}.json").open("xb") as f:
            f.write(body(doc)+b"\n")
        print(n,k,sum(doc["bytes"]),doc["runs"][0]["state"],flush=True)


if __name__=="__main__":
    run(sys.argv[1],Path(sys.argv[2]),NativeHistogram(sys.argv[3]),Full(sys.argv[4]),sys.argv[5])
