"""Synchronized process pairs. Both contend for two different kinds of pending work."""

import argparse
import json
import multiprocessing
import os
from pathlib import Path

import decision
import log_fixture as fixture
import test_delivery


def compete(args, lane, barrier, pipe):
    _,svc,log,port = fixture.reopen(*args)
    done = reused = initial = votes = 0
    both = []
    # Each lane has its own 64 first requests. Both then handle exactly the
    # same 128, meeting at a barrier before each. Some are already paid.
    barrier.wait()
    for i in range(lane,128,2):
        label, _ = log.final(i,svc,port)
        if label!="delivered":
            raise AssertionError("fresh lane")
        initial+=1
    for i in range(128,256):
        barrier.wait()
        if i%2 == 0:
            # Advance once per worker on the same request before finishing.
            label, first = log.advance(i,svc,port)
            barrier.wait()
            votes+=1
            if first is not None:
                done+=1
                both.append(decision.digest(*first))
                continue
        label, files = log.final(i,svc,port)
        both.append(decision.digest(*files))
        done += int(label=="delivered")
        reused += int(label=="reused")
    log.close()
    port.close()
    pipe.send({
        "fresh":initial,"wins":done,"already":reused,"interleaved":votes,
        "read":port.attempts,"bytes":port.bytes,"render":svc.renders,
        "outcomes":decision.digest(decision.canonical(both)),
    })
    pipe.close()


def run(folder,assets,native,family,metadata,media):
    fixture.create(folder,metadata,media)
    args=(folder,assets,native,family)
    _,_,log,provider = fixture.reopen(*args,True)
    log.close()
    provider.close()
    ctx = multiprocessing.get_context("spawn")
    barrier = ctx.Barrier(2,timeout=90)
    ends = [ctx.Pipe(duplex=False) for _ in range(2)]
    jobs = [
        ctx.Process(target=compete,args=(args,i,barrier,ends[i][1]))
        for i in range(2)
    ]
    for job in jobs:
        job.start()
    for job in jobs:
        job.join(360)
        if job.exitcode!=0:
            raise ArithmeticError(("overlap worker",job.exitcode))
    traces = [p.recv() for p,_ in ends]
    got = test_delivery.verdict(*args,metadata,media)
    if (
        traces[0]["outcomes"] != traces[1]["outcomes"]
        or sum(t["wins"] for t in traces)!=128
        or sum(t["already"] for t in traces)!=128
        or sum(t["render"] for t in traces)!=256
        or sum(t["read"] for t in traces)!=got["accounting"]["readings"]
        or sum(t["bytes"] for t in traces)!=got["read_bytes"]
        or any(t["fresh"] != 64 or t["interleaved"] != 64 for t in traces)
    ):
        raise ArithmeticError("inconsistent concurrent execution")
    return {"workers":traces,**got}


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    for k in ("folder","assets","native","metadata","media"):
        p.add_argument(k,type=Path)
    p.add_argument("family",choices=("heads","market"))
    args=p.parse_args()
    os.umask(0o077)
    print(json.dumps(run(**vars(args)),indent=2))
