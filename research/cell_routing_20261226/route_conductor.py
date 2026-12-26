"""Prepare one relay wave or validate its outputs. This process does not train a model."""
from pathlib import Path
import json
import sys

from route_worker import canonical,request,require
from route_relay import parents,receive,report


def prepare(folder,path,depth):
    meta = json.loads((folder/"public.json").read_bytes())
    ids = meta["ids"]
    packets = {}
    scores = []
    for i in range(1,depth):
        add = {}
        for rank in range(4):
            result = (path/f"reply-{i}-{rank}.json").read_bytes()
            out = json.loads(result)
            require(result==canonical(out),"canonical reply")
            if i<4:
                add.update(receive(rank,ids,i,packets,out))
            else:
                scores.append(out)
        packets.update(add)
    if depth==5:
        result = report(meta,packets,scores,None)
        (path/"receipt.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    else:
        for rank in range(4):
            req = request(rank,ids,depth,packets,parents(packets))
            (path/f"request-{depth}-{rank}.json").write_bytes(canonical(req))


if __name__=="__main__":
    prepare(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))
