"""Read only the frozen observation vectors. Do not load target arrays or saved votes."""
from pathlib import Path
import sys
import os
import json
import resource
import time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from premise import D, check, sha, panels, packet, np, LIMBS
from kernel import program
from native_pst import build
from oracle import source_functions, audit


def reject(fn):
    try:
        fn()
    except ValueError:
        return 1
    raise RuntimeError("unexpected acceptance")


def main():
    check(all(os.environ.get(k)=="1" for k in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS")))
    payload = packet()
    functions = source_functions()
    rows = []
    rejected = 0
    with build(payload) as (call, receipt):
        for i,name,x in panels():
            start = time.monotonic()
            raw = call(x)
            middle = time.monotonic()
            report,vote = audit(payload,x,raw,functions)
            row = dict(panel=i, scene=name, rows=len(x), steps=x.shape[1], symbols=sha(x.tobytes()),
                       raw=sha(raw.tobytes()), states=sha(raw[:,:8*LIMBS].tobytes()),
                       trace=sha(raw[:,10*LIMBS:].tobytes()), vote=sha(vote.tobytes()),
                       exact_word_errors=0, exact_trace_errors=0, **report)
            print(i,name,len(x),round(middle-start,3),round(time.monotonic()-middle,3),
                  row["minimum_gap"],row["static_disagree"],row["vote_disagree"],flush=True)
            rows.append(row)
            del raw
        # Existing prefixes probe the length contract. Exclude these from all counts.
        for n in (1,4,5,6,7,8,15,16,23,24,25,124,125,126,127,128):
            u = x[:8,:n]
            audit(payload,u,call(u),functions)
        for y in (x[0],x[:0],x[:1,:0],x[:1]*0,x[:1].astype(float)):
            rejected += reject(lambda:call(y))
    rejected += reject(lambda:call(x[:1]))
    def wrong(data):
        with build(data):
            raise RuntimeError("wrong packet")
    for data in (payload[:-1],payload[:-1]+b"\0",bytes([payload[0]^1])+payload[1:],bytearray(payload)):
        rejected += reject(lambda:wrong(data))
    check(rejected==10 and sum(row["rows"] for row in rows)==483712)
    result = dict(receipt=receipt, packet=sha(payload), rows=rows, rejected=rejected, prefix_checks=128)
    out = (json.dumps(result,sort_keys=True,indent=1,allow_nan=False)+"\n").encode()
    for name,blob in (("PST4.hia",program().encode()),("EXACT.json",out)):
        p = D/name
        if sys.argv[1:]==["--write"]:
            with p.open("xb") as fp:
                fp.write(blob)
        else:
            check(not sys.argv[1:] and p.read_bytes()==blob,name)
        print(name,len(blob),sha(blob),flush=True)
    print("peak KiB",resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,flush=True)


if __name__=="__main__":
    main()
