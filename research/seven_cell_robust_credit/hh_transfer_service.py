"""Each arm has its own signed-off model, worker, requests, reads, and cold replay."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import numpy as np

import subprocess
from hh_transfer_train import ARMS,sources
from retention_service import prepare,charge,WORD,RECEIPT
from london_index import from_time
from memory_context import features
from meter_source import HERE,check,packed
from quarter_bare import mapped
from weekly_frozen import infer,load
from weekly_swap import LOCK,select

FREEZE = "497732a723d81419fccaa034e8e2b1b1b19f804f21e127f6380209f38e209bbd"


def book(root,key):
    check(len(key)==2 and key[0] in "012" and key[1] in ARMS,"group")
    data = (HERE/"hh_transfer_fits.json").read_bytes()
    check(sha256(data).hexdigest()==FREEZE,"pinned comparison")
    commitment = json.loads(data)[key[0]]["reports"][key[1]]
    raw = (root/(key+".train.json")).read_bytes()
    check(sha256(raw).hexdigest()==commitment,"training file")
    record = json.loads(raw)
    check(record["wave"]==int(key[0]) and record["arm"]==key[1] and record["frozen"]==sources(),"training inputs")
    return record["groups"],commitment


def serve(root,weekly,key):
    entries,_ = book(root,key)
    forests = []
    for g,entry in enumerate(entries):
        source = root/key/f"group{g}"
        check(not source.is_symlink() and source.stat().st_size==entry["size"],"file")
        forests.append(load(source,entry["artifact"],35))
    first = from_time(int(key[0])).weekday()
    fds = []
    history = {}
    try:
        kernel = mapped(weekly,LOCK,"weekly",fds)["weekly_key"]
        for i in range(50):
            packet = json.loads(sys.stdin.buffer.readline(65536))
            check(set(packet)=={"cache","sequence"} and packet["sequence"]==i,"sequence")
            g = i%10
            entry = entries[g]
            design = []
            reference = []
            for (col,p,h),name,row in zip(entry["prices"],entry["views"],packet["cache"],strict=True):
                check(len(row)==29 and row[0]==col and all(type(v)==int and 0<=v<2**53 for v in row),"input")
                x = row[1:]
                past = history.setdefault(col,[])
                check(len(past)==i//10,"memory")
                design.append(features(x,past,p,first)[name])
                reference.append([int(v>h) for v in x])
                past.append(x)
            predicted = infer("extra_direct",forests[g],np.vstack(design)).tolist()
            choices = [select(kernel,score,[0]*28,base)[0]
                       for score,base in zip(predicted,reference,strict=True)]
            sys.stdout.buffer.write(packed(dict(sequence=i,rank=predicted,bits=choices)))
            sys.stdout.buffer.flush()
        check(not sys.stdin.buffer.read(1) and len(history)==370,"completion")
    finally:
        while fds:
            os.close(fds.pop())


def play(root,parts,weekly,key,stage):
    check(len(key)==2 and key[0] in "012" and key[1] in ARMS and stage in ("serve","cold"),"arm")
    wave = int(key[0])
    groups,pin = book(root,key)
    output = root/(key+"."+stage)
    prepare(parts,output,wave)
    count = 0
    with (output/"private").open("rb") as truth,(output/"inputs").open("rb") as visible,\
         (output/"actions").open("xb") as records,(output/"paid").open("xb") as receipts,\
         subprocess.Popen([sys.executable,"-B",HERE/"hh_transfer_service.py","infer",root,weekly,key],
                          cwd=HERE,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as worker:
        try:
            for i in range(50):
                prompt = visible.readline()
                packet = json.loads(prompt)
                check(i==packet["sequence"],"host order")
                worker.stdin.write(prompt)
                worker.stdin.flush()
                line = worker.stdout.readline(65536)
                reply = json.loads(line)
                check(set(reply)=={"sequence","rank","bits"} and packed(reply)==line and
                      reply["sequence"]==i,"response")
                records.write(line)
                table = groups[i%10]["prices"]
                for j,((col,_,h),given,bits) in enumerate(zip(table,packet["cache"],reply["bits"],strict=True)):
                    check(given[0]==col and sum(bits)==sum(t>h for t in given[1:]),"quota")
                    charge(truth.fileno(),28*(i*37+j),bits,receipts)
                    count += sum(bits)
        finally:
            worker.stdin.close()
        check(not visible.read(1) and not worker.stdout.read(1) and worker.wait(timeout=30)==0,"exit")
    check((output/"private").stat().st_size==51800*WORD.size,"source")
    check((output/"paid").stat().st_size==count*RECEIPT.size,"paid length")
    logs = {f:sha256((output/f).read_bytes()).hexdigest() for f in ["inputs","actions","paid"]}
    return dict(training=pin,arm=key[1],wave=wave,digests=logs,reads=count,requests=51800,bytes=count*WORD.size)


if __name__=="__main__":
    os.umask(0o077)
    if sys.argv[1]=="infer":
        serve(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])
    else:
        result = play(*map(Path,sys.argv[1:4]),*sys.argv[4:])
        sys.stdout.buffer.write(packed(result))
