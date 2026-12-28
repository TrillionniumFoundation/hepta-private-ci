"""Pair actual sparse and full reads in opposite orders on the same CPU."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter_ns

from massive_panel import body,digest,require
from utf8_equal import prepare
from utf8_equal_samples import samples
from utf8_parallel import panel,train_one
from utf8_route_live import evaluate
from utf8_suffix import Cell,JOINED,table,fingerprint

TEST="cbe6f2c68666bafb8e33ccf05f7a4bf3403fc0bda01006aefca9eb1b54a0ef84"


def plans(lib,archive,clinc,prior,folder):
    b=(folder/"utf8_equal_trial.json").read_bytes()
    require(sha256(b).hexdigest()==TEST,"trial")
    report=json.loads(b)
    seq,data=prepare(lib,archive,prior)
    raw,_,_=panel(archive)
    tests=samples(archive,clinc,sum(seq+raw[1:],[]))
    nets=[]
    for j in JOINED:
        model,native=train_one((lib,seq[j]))
        result=table(seq[j])
        require(dict(raw=native,suffix=fingerprint(result))==report["models"][j],"parameters")
        nets.append(Cell(model,result))
    for part,(ids,words,keep,k) in tests.items():
        p=report["panels"][part]
        require(digest(words)==p["phrases"] and digest(ids)==p["ids"] and p["classes"]==k,"alignment")
        frame=(folder/(part+".scores")).read_bytes()
        require(sha256(frame).hexdigest()==p["rows"],"row archive")
        flags,rows=json.loads(frame)
        require(keep==flags and len(rows)==len(words),"flags")
        yield nets,part,words,rows


def compare(lib,a,b,prior,folder):
    results={}
    for nets,part,words,rows in plans(lib,a,b,prior,folder):
        times={"sparse":[],"hnew":[]}
        edges=Counter()
        for text in words[:25]:
            evaluate(nets,text)
            evaluate(nets,text,False)
        for i in range(4):
            usage={}
            for tag in (("sparse","hnew") if i%2==0 else ("hnew","sparse")):
                pruned=tag=="sparse"
                start=perf_counter_ns()
                obs=[evaluate(nets,text,pruned) for text in words]
                times[tag].append(perf_counter_ns()-start)
                visits=0
                for (loss,ids,n),(size,costs,choice) in zip(obs,rows,strict=True):
                    require(loss==costs[tag] and list(ids)==choice,"row")
                    visits+=n
                    if pruned and i==0:
                        edges["-".join(map(str,sorted(ids)))]+=1
                usage[tag]=visits
            print(part,i,usage,file=sys.stderr,flush=True)
        results[part]=dict(n=len(words),elapsed_ns=times,edges=dict(edges),visits=usage,
            speed=median(times["hnew"])/median(times["sparse"]))
    return dict(pin=TEST,panels=results)


if __name__=="__main__":
    sys.stdout.buffer.write(body(compare(*map(Path,sys.argv[1:])))+b"\n")
