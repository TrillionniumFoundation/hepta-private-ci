"""Rebuild the public byte model on both sides. Exercise actual framed subprocess pipes."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

import numpy as np
from .cluster import train,vectors,require,K,HERE,merge
from .study import panel
from .wire import pack,decode,send,receive,VERSION,REQUEST,PREFIX
from .cache import simulation


def produce(repo):
    model,_,_ = train(repo)
    tables = model[2][0]
    for c in range(3):
        for j in range(K):
            msg = receive(sys.stdin.buffer)
            require(REQUEST.unpack(msg)==(VERSION,j,c),"request")
            send(sys.stdout.buffer,pack(j,tables[j],c))
            sys.stdout.buffer.flush()


def cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime+usage.ru_stime


def receive_bank(repo,reference):
    lookup = {}
    for c in range(3):
        for j,t in enumerate(reference):
            raw = pack(j,t,c)
            lookup[c,j] = sha256(raw).digest()
    data,metrics = [],[]
    start = time.perf_counter_ns()
    main_start = time.process_time_ns()
    child = cpu()
    with subprocess.Popen([sys.executable,"-B","-m","generation.peers.transport","producer",str(repo)],
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0) as proc:
        try:
            for c in range(3):
                start_codec = time.perf_counter_ns()
                bank,wire = [],[]
                request = response = 0
                for j,t in enumerate(reference):
                    size = send(proc.stdin,REQUEST.pack(VERSION,j,c))
                    request += size
                    payload = receive(proc.stdout)
                    response += len(payload)+PREFIX.size
                    wire.append(len(payload)+PREFIX.size+size)
                    decoded = decode(payload,j,c,lookup[c,j])
                    require(all(np.array_equal(a,b) for a,b in zip(t,decoded,strict=True)),"decoded")
                    bank.append(decoded)
                require(sum(wire)==request+response,"bytes")
                data.append(dict(request=request,response=response,wire=wire,total=sum(wire)))
                metrics.append(time.perf_counter_ns()-start_codec)
            proc.stdin.close()
            require(proc.stdout.read(1)==b"" and proc.wait()==0,"producer failed")
        finally:
            if proc.poll() is None:
                proc.kill()
    costs = dict(codec_wall_ns=metrics,wall_ns=time.perf_counter_ns()-start,
                 receiver_cpu_ns=time.process_time_ns()-main_start,producer_cpu_s=cpu()-child)
    return bank,data,costs


def run(repo):
    model,profile,t = train(repo)
    vocab,centers,tables,total,known = model
    require(profile==json.loads((HERE/"peers/clusters.json").read_bytes())["profile"],"profile")
    bank,sizes,costs = receive_bank(repo,tables[0])
    pooled = merge(bank)
    require(all(np.array_equal(a,b) for a,b in zip(pooled,total,strict=True)),"aggregate drift")
    locked = json.loads((HERE/"peers/results.json").read_bytes())["panels"]
    deployment = {}
    for split in ("dev","test"):
        fresh = vocab,centers,[bank,tables[1]],pooled,known
        result,times = panel(repo,split,fresh)
        require(result==locked[split],"changed score")
        costs[split] = times
        rank,_ = vectors(repo,split,vocab,centers)
        pairs = rank[:,:2].tolist()
        wire = sizes[2]["wire"]
        cache = {str(n):dict(lru=simulation(pairs,wire,n,False),
                             min_misses=simulation(pairs,wire,n,True)) for n in (2,4,8)}
        initial = sum(wire[k] for k in pairs[0])
        deployment[split] = dict(pairs=len(pairs),first_dialogue=initial,cache=cache,
                     naive=result["remote"]["2"]["bytes"],exact=True)
    return dict(codecs=sizes,panels=deployment,verified_tables=3*K,measurements=costs)


if __name__=="__main__":
    if sys.argv[1]=="producer":
        produce(Path(sys.argv[2]))
    else:
        print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
