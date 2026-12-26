"""Compress the frozen direction-only audit to train and evaluation counts per cell."""
import struct
from pathlib import Path
import sys

from lag_data import TRAIN,SIZE,stations
from lag_score import check_outputs,indices,train
from lag_native import NA
from room_data import check,digest,encode


def collect(source,root):
    meta=check_outputs(source,root)
    records={}
    for name,signature,values in stations(source):
        tbl=train(values[:TRAIN])
        check(meta["records"][name]["signature"]==signature and
              b"".join(struct.pack("<HH",*pair) for sub in tbl for pair in sub)==(root/(name+".state")).read_bytes(),
              "table")
        counts=[[0,0,0] for _ in range(112)]
        for i in range(TRAIN,SIZE-1):
            k=indices(values[i-1],values[i],i%24)[2]
            y=values[i+1]
            counts[k][0 if y==NA else 1+int(y>=75000)]+=1
        records[name]=[a+b for a,b in zip(tbl[2],counts,strict=True)]
    return dict(source=meta["source"],records=records)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(collect(*map(Path,sys.argv[1:]))))
