"""Omit all validation rewards. Counts and sums of the fourth context are residuals."""
import base64
import json
from pathlib import Path
import struct
import sys
import zlib

from sense_source import LOCK
from sense_prepare import check,digest,pin,put,HERE
from sense_masks import tensors


def pack(data):
    raw=bytearray()
    for row in struct.iter_unpack("<"+"IB"*11+"H"*21,data):
        sums,counts=row[:22:2],row[1:22:2]
        check(all(n==6 for n in counts[:7]),"phase balance")
        check(sum(sums[:7])==sum(sums[7:]) and sum(counts[7:])==42,"residual")
        bits=sum((v//2049)<<(2*j) for j,v in enumerate(row[22:]))
        for j in reversed(range(7,10)):
            bits=(bits<<23)+(sums[j]<<6)+counts[j]
        for v in reversed(sums[:7]):
            bits=(bits<<14)+v
        raw+=bits.to_bytes(27,"little")
    return bytes(raw)


if __name__=="__main__":
    file,dest=map(Path,sys.argv[1:])
    ref=json.loads((HERE/"sense_lock.json").read_bytes())
    check(digest(HERE/"sense_lock.json")==LOCK and digest(file)==ref["reduced"],"input")
    raw=pack(file.read_bytes())
    code=base64.b85encode(zlib.compress(raw,9))
    source=b"import zlib,base64\nDATA=zlib.decompress(base64.b85decode("+repr(code).encode()+b"))\n"
    put(dest,source+(HERE/"sense_masks.py").read_bytes())
    result=tensors(raw,False)
    check(result["registered"]==ref["actions"],"all decisions")
    print(json.dumps(dict(result=result,program=digest(HERE/"sense_masks.py"),source=digest(dest),input=pin(raw)),
                     sort_keys=True,indent=2))
