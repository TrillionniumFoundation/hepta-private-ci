"""Replay signed integer samples of the observed first layer via native HIA."""
import base64
import hashlib
import json
from pathlib import Path
import struct
import sys

from delta31_check import H,LIMIT,check,open_step,pack,scalar

ROOT=Path(__file__).resolve().parent


def unpack(model):
    return b"".join(base64.b64decode(
        (ROOT/f"cpu_steps_{model}_{i}.b64").read_bytes().strip(),validate=True)
        for i in range(4))


def run(native):
    info=json.loads((ROOT/"trace_cpu_device.json").read_bytes())
    keep=[]
    step=open_step(native,keep)
    results=[]
    sha=hashlib.sha256()
    for i,key in enumerate(("0.1B","0.5B","1B")):
        part=unpack(i)
        check(len(part)==132096)
        check(hashlib.sha256(part).hexdigest()==info["models"][key]["path_sha256"])
        sha.update(part)
        calls=0
        shifts=[]
        disjoint=[]
        for case in range(4):
            last=None
            events=0
            forced=0
            for t in range(129):
                start=8*(t+129*case)
                rows=[struct.unpack_from("<8i",part,32*(start+k)) for k in range(8)]
                next_state=[]
                multiplier=rows[0][-1]
                check(multiplier in (0,1))
                for k,(x,y,p,g,z,u,v,shift) in enumerate(rows):
                    check(-H<=x<=H and -H<=y<=H and min(p,g,z)>=0)
                    check(p+g<=LIMIT and z<=LIMIT)
                    check(last is None or last[k]==(x,y))
                    check(shift==multiplier)
                    value=step(pack(x+H,y+H),pack(p,g),z)
                    check(value==scalar(x+H,y+H,p,g,z)==pack(u+H,v+H))
                    check(abs(u<<shift)<=H and abs(v<<shift)<=H)
                    next_state.append((u<<shift,v<<shift))
                    calls+=1
                last=next_state
                events+=multiplier
                # A sampled coordinate can forbid doubling. The other
                # coordinates, absent here, may separately forbid doubling.
                if any(max(abs(r[5]),abs(r[6]))>H//2 for r in rows):
                    check(multiplier==0)
                    forced+=1
            shifts.append(events)
            disjoint.append(forced)
        results.append(dict(key=key,calls=calls,doublings=shifts,forbidden_by_sample=disjoint))
    check(sha.hexdigest()==info["path_sha256"] and info["path_bytes"]==396288)
    report=json.loads((ROOT/"trace_cpu_files.json").read_bytes())
    files=report["files"]
    check(report["device"]=="cpu" and info["device"]=="cpu")
    check(files["steps.bin"]["sha256"]==sha.hexdigest())
    check(files["steps.bin"]["bytes"]==info["path_bytes"])
    return results


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True))
