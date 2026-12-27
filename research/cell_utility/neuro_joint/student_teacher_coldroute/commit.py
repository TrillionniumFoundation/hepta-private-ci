"""Freeze decisions from the client and the batch runner without scoring new labels."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns,process_time_ns
from resource import getrusage,RUSAGE_SELF,RUSAGE_CHILDREN
from base64 import b64encode
import sys
import json
import zlib
import numpy as np

from .bridge import operate,prepare,receiver,BUS
from .routes import CASES,PERMITS,HERE,encode,valid,fit
from .native import executable,inventory,native
from .orders import seed_for,draws

ARTIFACTS=("PLAN.md","routes.py","leaf.py","bridge.py","test_bridge.py","choices.json",
           "predict.cc","native.py","previous.json","orders.py","commit.py","judge.py","report.py",
           "test_judge.py")


def pins():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in ARTIFACTS}


def compress(raw):
    return [sha256(raw).hexdigest(),b64encode(zlib.compress(raw,9)).decode()]


def build(repo,out,mode):
    start,cpu=perf_counter_ns(),process_time_ns()
    frozen=pins()
    seed=seed_for(mode)
    raw=(HERE/"choices.json").read_bytes()
    valid(encode(fit())==raw)
    table=json.loads(raw)["routes"]
    binary=out/"coldbatch"
    executable(binary)
    archive=inventory(repo)
    statistics={}
    with receiver() as child:
        for topic,items in sorted(archive.items()):
            batch=[]
            for draw,(order,retries) in enumerate(draws(len(items),topic,mode,seed)):
                groups=[items[i] for i in order]
                token,scenarios=native(binary,groups)
                stream=prepare(groups)
                trials={}
                for case,(domain,*_) in CASES.items():
                    if topic!=domain:
                        continue
                    digest=sha256()
                    prices=[]
                    for arm in PERMITS:
                        if arm=="silent":
                            continue
                        code,labels,traffic,wire=operate(child,stream,case,arm)
                        q,k=divmod(code,12)
                        valid(code in table[case][arm])
                        matched=((scenarios["mask"][q]>>k)&1).astype(np.uint8).tobytes()
                        valid(labels==matched)
                        fee=scenarios["fees"][q]
                        valid(traffic[:2]==fee[1:3].tolist() and traffic[5]==fee[10+k//2])
                        digest.update(bytes.fromhex(wire))
                        digest.update(labels)
                        prices.append([code,*traffic])
                    compact=np.asarray(prices,dtype="<u4").tobytes()
                    trials[case]=[digest.hexdigest(),*compress(compact)]
                batch.append([sha256(bytes(order)).hexdigest(),retries,token,trials])
                if mode=="old" or draw%8==7:
                    print(topic,draw+1,flush=True)
            statistics[topic]=[len(items),batch]
    body=dict(mode=mode,seed=sha256(seed).hexdigest() if seed else None,cases=statistics,
              programs=frozen,arms=PERMITS[:-1],columns=["code",*BUS])
    with (out/(mode+"_actions.json")).open("xb") as f:
        f.write(encode(body))
    with (out/(mode+"_runtime.json")).open("xb") as f:
        f.write(encode(elapsed(start,cpu)))


def elapsed(start,cpu):
    children=getrusage(RUSAGE_CHILDREN)
    return dict(parent_cpu_ns=process_time_ns()-cpu,wall_ns=perf_counter_ns()-start,
                child_cpu_s=children.ru_utime+children.ru_stime,
                parent_peak_kib=getrusage(RUSAGE_SELF).ru_maxrss,child_peak_kib=children.ru_maxrss)


if __name__=="__main__":
    build(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3])
