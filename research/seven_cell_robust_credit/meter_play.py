"""Evaluate all twelve deterministic arms once and share their verified outcomes."""
from hashlib import sha256
import json
import os
import struct
import subprocess
import sys
from tempfile import TemporaryFile

from meter_rules import ARM_COUNT
from meter_source import HERE,check,packed

WORD = struct.Struct(">Q")


def play(rows,models,period):
    weeks = {"B":3,"C":5}[period]
    receipt = sha256()
    details = {}
    reads = 0
    with TemporaryFile() as storage,subprocess.Popen(
            [sys.executable,"-B","-S",str(HERE/"meter_actor.py")],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,cwd=HERE) as actor:
        try:
            for col in sorted(rows):
                for _,_,y in rows[col]:
                    storage.write(WORD.pack(y))
            storage.flush()
            address = 0
            print(json.dumps(models,sort_keys=True),file=actor.stdin,flush=True)
            for col in sorted(rows):
                group = rows[col]
                p = models[str(col)]["p"]
                check(len(group)==28*weeks,"evaluation horizon")
                sums = [[0]*ARM_COUNT for _ in range(weeks)]
                denom = [28*p]*weeks
                hits,paid = [0]*ARM_COUNT,[0]*ARM_COUNT
                sequences = [bytearray() for _ in range(ARM_COUNT)]
                for i,(slot,x,y) in enumerate(group):
                    print(col,slot,x,file=actor.stdin,flush=True)
                    choices = actor.stdout.readline().strip()
                    check(len(choices)==ARM_COUNT and set(choices)<={"0","1"},"actions")
                    d = abs(y-x)
                    w = i//28
                    denom[w] += d
                    results = []
                    for k,action in enumerate(choices):
                        take = int(action)
                        if take:
                            payload = os.pread(storage.fileno(),8,address)
                            check(WORD.unpack(payload)[0]==y,"returned load")
                            reads += 1
                            paid[k] += 1
                        sums[w][k] += p if take else d
                        hits[k] += int(take==(d>p))
                        sequences[k].append(take)
                        results.append(y if take else None)
                    receipt.update(packed([col,i,slot,x,results]))
                    address += 8
                series = [[sums[w][k]*10**6//denom[w] for w in range(weeks)]
                          for k in range(ARM_COUNT)]
                details[col] = (series,hits,paid,sequences)
            check(address==storage.tell(),"load count")
        finally:
            actor.stdin.close()
        check(not actor.stdout.read() and actor.wait()==0,"actor exit")
    summary = dict(receipt=receipt.hexdigest(),reads=reads,bytes=8*reads,
                   queries=address//8,decisions=address//8*ARM_COUNT)
    return details,summary
