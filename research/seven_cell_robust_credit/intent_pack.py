"""Export masks only. No words, model checkpoints, stored provider replies or private task data."""
import json
from pathlib import Path
import struct
import sys
import zlib
from sense_prepare import HERE,digest,check,put,pin

ARMS=("base","safe","exact_safe")
RECORD=struct.Struct("<IIII")


def pack(folder,dest):
    summary={}
    for domain in ("MixATIS","MixSNIPS"):
        for phase,part in zip("bc",("dev","test"),strict=True):
            root=folder/domain
            name="mixed_"+domain+"_"+phase
            truth=root/part/"judge"/"items"
            src=HERE/("mixed_"+domain+"_"+part+".json")
            order=HERE/(name+"_orders.json")
            report=HERE/(name+".json")
            ticket=json.loads(order.read_bytes())
            basis=json.loads(report.read_bytes())
            proposals=root/(phase.upper()+".bin")
            check(digest(truth)==json.loads(src.read_bytes())["judge"] and digest(src)==basis["original"],"truth")
            check(digest(order)==basis["ticket"] and digest(proposals)==ticket["proposals"],"proposals")
            labels=ticket["vocabulary"]
            extra=["atis_day_name"] if domain=="MixATIS" and phase=="c" else []
            def mask(keys):
                check(len(keys)==len(set(keys)),"duplicate")
                return sum(1<<(labels+extra).index(k) for k in keys)
            buf=bytearray()
            changes=0
            n=0
            for i,(r1,r2) in enumerate(zip(truth.open("rb"),proposals.open("rb"),strict=True)):
                j,y=json.loads(r1)
                k,_,answers,_,_=json.loads(r2)
                check(i==j==k,"row")
                options=[mask(answers[key]) for key in ARMS]
                check(max(options)<(1<<len(labels)),"proposal vocabulary")
                changes+=int(len(set(options))>1)
                buf.extend(RECORD.pack(*options,mask(y)))
                n+=1
            check(n==ticket["n"],"panel size")
            path=dest/(name+".z")
            put(path,zlib.compress(buf,level=9))
            summary[name]=dict(report=digest(report),count=n,distinct=changes,mask=pin(buf),bytes=len(buf))
    return dict(code=digest(Path(__file__)),tables=summary,arms=ARMS)


if __name__=="__main__":
    root,out=map(Path,sys.argv[1:])
    out.mkdir(mode=0o700)
    print(json.dumps(pack(root,out),sort_keys=True,indent=2))
