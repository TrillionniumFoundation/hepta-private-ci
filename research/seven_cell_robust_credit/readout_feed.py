"""Pack the witnessed panel using only pinned public source files and frozen derivations."""
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import zlib

from outside_fit import BASE,SPECS,level,table,check,hash_file,HERE
from outside_inputs import locked
from outside_score import TEST,PRUNED


def make(work,test,exact,details):
    summary=json.loads((HERE/"outside_score.json").read_bytes())
    check(hash_file(exact)==PRUNED and hash_file(details)==summary["details"],"scores")
    choices=json.loads(exact.read_bytes())
    records=json.loads(details.read_bytes())
    raw=bytearray()
    for g,order in locked(work).items():
        labels=table(test/(g+".csv"),g,TEST[g],SPECS[g][2])
        for k,future in labels.items():
            fitted=order[k]
            u,use=choices[k]
            check(use==records[k]["adopt"] and fitted["base"]==records[k]["base"],"decision")
            check(records[k]["sums"]["policy"]==records[k]["sums"]["exact"],"exact loss")
            y=[level(x,F(fitted["center"]),F(fitted["scale"])) for x in future]
            raw+=struct.pack("<80q",*fitted["history"])
            raw+=struct.pack("<HBB",u,BASE.index(fitted["base"]),int(use))
            raw+=records[k]["sums"]["policy"].to_bytes(16,"little")
            raw+=bytes.fromhex(fitted["fit"]["protocol"])
            raw+=struct.pack("<"+"q"*len(y),*y)
    return zlib.compress(raw,9)


if __name__=="__main__":
    src,test,grid,details,dest=map(Path,sys.argv[1:])
    data=make(src,test,grid,details)
    with dest.open("xb") as f:
        f.write(data)
    print(sha256(data).hexdigest(),len(data))
