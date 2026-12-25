"""Image identities, signed payment coverage and quotient counts."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from shrink import workload,REFUSE,shrink
from verify_spoken import require,read,sources,sha


def verify(prefix):
    r=read(prefix+"-native.json")
    sources(r)
    meta=[read(t+"-build.json") for t in ("shrink","prorate","debit","quarter")]
    require(r["images"]==[m["shared"] for m in meta])
    for t in meta:
        require([c["claim"] for c in t["checks"] if c["status"]=="proved"]==
                ["core_admission","encoding_check","lowering_refinement"] and
                not t["adopted"] and t["core_admitted"] and t["backend"]=="hia-direct"
                and not t["llvm"] and not t["external_assembler"])
    n=meta[0]
    b=(json.dumps(workload(),separators=(",",":"))+"\n").encode()
    cost=Path("cost.json").read_bytes().replace(b"1260",b"1350")
    require(n["source"]==sha("shrink.hia") and n["objective"]==sha("objective.json") and
            n["workload"]==sha256(b).hexdigest() and n["cost"]==sha256(cost).hexdigest())
    reference=read("fluid-evaluation.json")["panels"]
    require(set(r["panels"])==set(reference) and r["split"]==(prefix=="two"))
    calls=0
    for k,p in r["panels"].items():
        t=p["calls"]
        require(p["n"]==reference[k]["n"] and len(p["amounts"])==64 and
                t["products"]==t["debits"]==t["settlements"]==sum(p["nodes"])*24*4*2 and
                t["quotients"]==3*t["products"] and 0<=t["digits"]<=13*t["products"])
        calls+=t["products"]
    invalid=sum(shrink(*a["arguments"])==REFUSE for a in workload()["cases"])
    require(r["checks"]==dict(total=60450,rejected=50000+invalid))
    print(prefix,calls,3*calls,r["checks"])


if __name__=="__main__":
    verify("fluid")
    if sys.argv[1:]==["split"]:
        verify("two")
