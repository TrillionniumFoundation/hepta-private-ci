"""A stand-alone start, setup, inference, paid responses and teardown for a single method."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

from coverage_service import prepare,charge,WORD,RECEIPT
from household_worker import book
from meter_source import HERE,check,packed


def play(root,parts,weekly,key,stage):
    check(len(key)==2 and key[0] in "012" and key[1] in "GH" and stage in ("serve","cold"),"arm")
    wave = int(key[0])
    groups,pin = book(root,key)
    output = root/(key+"."+stage)
    prepare(parts,output,wave)
    count = 0
    with (output/"private").open("rb") as truth,(output/"inputs").open("rb") as visible,\
         (output/"actions").open("xb") as records,(output/"paid").open("xb") as receipts,\
         subprocess.Popen([sys.executable,"-B",HERE/"household_worker.py",root,weekly,key],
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
    value = play(*map(Path,sys.argv[1:4]),*sys.argv[4:])
    sys.stdout.buffer.write(packed(value))
