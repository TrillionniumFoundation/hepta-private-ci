"""Test both one-call and two-call continuation on every held-out public prefix."""
from hashlib import sha256
from math import fsum,log2
from pathlib import Path
from struct import iter_unpack,unpack
import sys
from time import perf_counter_ns as clock

from byte_cell import merge
from byte_mix import INITIAL,Head,evaluate
from byte_trial import ROOT,cells,read
from massive_data import checked
from massive_panel import body,require
from mixture_native import Machine,encode,scalar

MIX="8a2c779b225a9f773ec4bd1523e434a52d81bb8d374f357160cb2945191f76dd"


def native(machine,weights,rows):
    data=encode(weights,rows)
    size=len(rows)*32
    code,raw=machine.invoke(data,size,size)
    require(code==0,"native call")
    return raw


def run(machine,path):
    report=checked(ROOT/"byte_mix_report.json",MIX)
    _,samples=read(path)
    head=Head(merge(cells(samples["train"],178)))
    log=sha256()
    times=[0]*3
    scores=[[],[]]
    counts=[0,0]
    for src,language,domain,earlier,text in samples["test"]:
        rows=[]
        def observe(weights,experts,p,next_weights):
            rows.append(experts)
        expected=evaluate(text,head,observe=observe)
        require(2<=len(rows)<=1024,"length")
        t=clock()
        code,ref=scalar(INITIAL,rows)
        u=clock()
        raw=native(machine,INITIAL,rows)
        v=clock()
        j=len(rows)//2
        first=native(machine,INITIAL,rows[:j])
        carry=unpack("<3d",first[-24:])
        second=native(machine,carry,rows[j:])
        w=clock()
        times[0]+=u-t
        times[1]+=v-u
        times[2]+=w-v
        require(code==0 and raw==ref==first+second,"wire or continuation")
        log.update(encode(INITIAL,rows))
        log.update(raw)
        b=fsum(-log2(row[0]) for row in iter_unpack("<4d",raw))
        require(expected["bits"]["mix"]==b,"loss")
        group=int(language>=4)
        counts[group]+=len(rows)
        scores[group].append(b)
    for j,g in enumerate(("seen","new")):
        a=report["four"]["all"][g]
        require(counts[j]==a["symbols"] and fsum(scores[j])/counts[j]==a["rate"]["mix"],"aggregates")
    return dict(image=machine.image,anchor=MIX,rows=len(samples["test"]),positions=counts,
                wire=log.hexdigest(),elapsed_ns=times)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(Machine(sys.argv[1]),Path(sys.argv[2])))+b"\n")
