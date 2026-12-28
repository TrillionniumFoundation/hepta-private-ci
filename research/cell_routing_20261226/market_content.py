"""Counterfactual content gains in millibits. Never a money or settlement interface."""
from math import fsum,log2
from pathlib import Path
import sys

from massive_panel import body,require
from utf8_parallel_replay import PIN,read

BITS=(1,2,4,8,16,32)


def gain(row,group):
    _,sequence,experts=row
    if not group:
        return 0.
    delta=[sequence[1]-x for i,x in zip(BITS,experts,strict=True) if group&i]
    offset=max(0.,*delta)
    return offset+log2(fsum([4*2**-offset]+[2**(q-offset) for q in delta])/(4+len(delta)))


def profiles(root):
    all_rows=read(root)
    data={}
    for name,(rows,mask) in all_rows.items():
        for prefix in ("","clean/"):
            f=[r for r,clean in zip(rows,mask,strict=True) if not prefix or clean]
            v=[round(fsum(gain(r,j) for r in f)*1000) for j in range(64)]
            require(v[-1]==round(fsum(r[1][1]-r[1][9] for r in f)*1000),"full")
            require(all(abs(gain(r,63)-r[1][1]+r[1][9])<1.e-8 for r in f),"same router")
            data[prefix+name]=dict(strings=len(f),millibits=v)
    return dict(source=PIN,values=data)


if __name__=="__main__":
    sys.stdout.buffer.write(body(profiles(sys.argv[1]))+b"\n")
