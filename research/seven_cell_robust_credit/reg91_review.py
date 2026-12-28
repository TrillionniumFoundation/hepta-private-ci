"""Check one executable, both preflight protocols, every cgroup and the sum of preflight costs."""
from pathlib import Path
from fractions import Fraction as F
from lineage_source import check,digest,wire
from reg86_review import interpret
from reg76_launch import ORDER
import json,sys


def read(k):
    return json.loads(Path("reg91_"+k+".json").read_bytes())


def pair(name,order):
    src=read(name)
    pin=read("build")
    check(pin["program"]==src["binary"])
    rows=[]
    pre=[]
    for mode,r in zip(order,src["rows"],strict=True):
        check(r["external"]==mode and r["file_bytes"]==r["size"]+32*mode)
        rows.append(dict(mode=mode,reading=r,binary=src["binary"]))
        pre.append(sum(s[2] for s in r["stats"]))
    result=interpret(rows,dict(pool=pin,one=pin),order)
    result["input"]=digest(src)
    result["preflight_ns"]=[str(F(sum(x for x,z in zip(pre,order,strict=True) if z==m),len(order)//2))
                            for m in (0,1)]
    result["slowest_ns"]=[max(r["reading"]["ns"] for r in rows if r["mode"]==m) for m in (0,1)]
    return result


if __name__=="__main__":
    sys.stdout.buffer.write(wire(dict(pilot=pair("pilot",ORDER[:2]),full=pair("full",ORDER))))
