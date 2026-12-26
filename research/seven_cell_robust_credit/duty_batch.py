"""Batch only those questions that the unbatched width policy must ask for any admissible responses."""
from collections import Counter,deque
import json
from math import prod
from pathlib import Path
import subprocess
import sys

from duty_live import Decisions,Native,Reader,load
from sense_prepare import HERE,check,digest,dump,pin,put
from sharp import Kernel


def packet(d):
    stage,totals,outcome = d.events[-1]
    check(outcome==2,"no need")
    if stage==3:
        q = d.primary[1][0]
        coefficients = [d.native.call("factor",q,i) for i in range(4)]
        weights = {i:a*prod(len(d.book[k]) for k in range(4) if k!=i) for i,a in enumerate(coefficients)}
    else:
        weights = {stage:1}
    first,last,base_first,base_last = totals
    l,h = first-base_last,last-base_first
    choices = []
    for slot,scale in weights.items():
        peer = 1-d.primary[slot][0]
        for i,pair in enumerate(d.book[slot]):
            low,high = pair[peer]
            if low<high:
                choices.append(((low-high)*scale,slot,i,peer))
    check(l<=0<h and sum(-row[0] for row in choices)==h-l,"complete independent widths")
    result = []
    shift = 0
    for w,k,i,b in sorted(choices):
        result.append([d.id,k,b,i])
        shift -= w
        if l+shift>0 or h-shift<=0:
            return result
    raise ValueError("no completion")


class Grouped(Reader):
    def __init__(self,folder):
        self.proc = subprocess.Popen([sys.executable,"-B","-I","-S",str(HERE/"duty_batch_score.py"),str(folder)],
                                     stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        check(self.proc.stdout.readline()=="ready\n","grouped scorer")
        self.pending = deque()
        self.sizes = []
        self.active = None

    def ask(self,path,slot,which,pos,n):
        request = [path,slot,which,pos]
        if not self.pending:
            batch = [request] if pos==-1 else packet(self.active)
            check(batch[0]==request,"same leading request")
            self.proc.stdin.write(json.dumps(batch,separators=(",",":"))+"\n")
            self.proc.stdin.flush()
            response = json.loads(self.proc.stdout.readline())
            check(type(response) is list and len(response)==len(batch),"framing")
            if pos!=-1:
                self.sizes.append(len(batch))
            self.pending.extend(zip(batch,response,strict=True))
        expected,values = self.pending.popleft()
        check(expected==request and type(values) is list and len(values)==n and
              all(type(x) is int and 0<=x<=10000 for x in values),"matched packet")
        return values


def run(credit,kernel,folder,out):
    note,visible = load(folder)
    api,bound = Native(kernel),Kernel(credit)
    reader = Grouped(folder)
    trials = []
    packets = []
    try:
        for i in range(48):
            w,j = divmod(i,6)
            reader.active = Decisions(i,"width",reader,visible[w],note["pairs"][j],api,bound)
            start = len(reader.sizes)
            row = reader.active.run()
            check(not reader.pending,"every answer used")
            packet_sizes = reader.sizes[start:]
            check(sum(packet_sizes)==len(row["asks"]),"trace length")
            trials.append(row)
            packets.append(packet_sizes)
    finally:
        api.close()
        bound.close()
        reader.close()
    parent = json.loads((HERE/"duty_live.json").read_bytes())["results"]["width"]
    check(pin(dump(trials))==parent,"exact unbatched run")
    put(out,dump(trials))
    return dict(source=digest(Path(__file__)),scorer=digest(HERE/"duty_batch_score.py"),
                original=parent,primary=336,supplement=sum(reader.sizes),hist=Counter(reader.sizes),
                rounds=336+len(reader.sizes),batches=packets,api=api.counts)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
