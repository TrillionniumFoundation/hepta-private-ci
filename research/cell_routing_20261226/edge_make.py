"""Construct disjoint training packets. No raw contexts or trial outcomes are exported."""
from pathlib import Path
import sys
import numpy as np

from compact import development
from prefix import DOMAINS
from edge_packet import INPUT, ROW, U16, K, need


def make(train,slot):
    keep = train.group%4==slot
    data = train.subset(keep)
    blocks = list(data.blocks())
    wire = bytearray(INPUT.pack(b"MER1",data.actions,slot,len(blocks)))
    words = np.packbits(data.x[:,:64],axis=1,bitorder="little").view("<u8").ravel()
    for b in blocks:
        wire.extend(U16.pack(b.stop-b.start))
        for i in range(b.start,b.stop):
            wire.extend(ROW.pack(int(words[i]),int(data.y[i])))
    return bytes(wire)


def save(domain,train,dest):
    need(train.actions==K[domain],"schema")
    for slot in range(4):
        b = make(train,slot)
        with (dest/f"{domain}{slot}.input").open("xb") as stream:
            stream.write(b)


if __name__=="__main__":
    destination = Path(sys.argv[2])
    destination.mkdir(mode=0o700)
    for d in DOMAINS:
        save(d,development(Path(sys.argv[1]),d)[1],destination)
