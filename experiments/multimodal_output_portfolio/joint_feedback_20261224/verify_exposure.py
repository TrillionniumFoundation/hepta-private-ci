"""Recompute public probes and debit counts. Native re-execution needs the pinned libraries."""
from hashlib import sha256
from pathlib import Path
from random import Random
import json

from verify_spoken import read, require, sources, sha
from exposure_parts import workload, squares, holdback
from exposure import workload as direct, exposure, TOP, CAP, REFUSE


def verify():
    r = read("exposure-check.json")
    sources(r)
    installed = read("exposure-build.json")
    total = 0
    for k in ("exposure", "squares", "holdback"):
        d = read(k+"-build.json")
        w = workload(k) if k != "exposure" else direct()
        n = len(w["cases"])
        count = str(n*w["repetitions"])
        cost = Path("cost.json").read_bytes().replace(b"1260",count.encode())
        data = json.dumps(w,separators=(",",":"))+"\n"
        require(d["catalog"] == installed["catalog"] == d["installation"]["catalog_sha256"]
                and d["installation"] == installed["installation"] and d["profiles"] == installed["profiles"]
                and d["source"] == sha(k+".hia") and d["objective"] == sha("objective.json")
                and d["cost"] == sha256(cost).hexdigest() and d["workload"] == sha256(data.encode()).hexdigest())
        require(d["core_admitted"] and not d["adopted"] and d["linker"] and not d["llvm"]
                and not d["external_assembler"] and d["backend"] == "hia-direct")
        checks = d["checks"]
        require([v["claim"] for v in checks] == ["core_admission","encoding_check","lowering_refinement"]
                and all(not v["execution_authority_granted"] and not v["global_safety_proved"] for v in checks)
                and [v["status"] for v in checks[:2]] == ["proved"]*2)
        if k == "exposure":
            require(checks[-1]["status"]=="unsupported" and "int.mul.wrap" in d["reason"]
                    and d["bytes"] is None and len(bytes.fromhex(d["shared"]))==32 and n==r["original"])
        else:
            require(checks[-1]["status"]=="proved" and len(bytes.fromhex(d["shared"]))==32
                    and d["bytes"]==13712)
            total += n
    tab = [0]
    for i in range(65535):
        tab.append(squares(i,tab[-1]))
        require(tab[-1]==(i+1)**2)
    require(total==r["built"] and r["entries"]==len(tab))
    rng = Random(2026122503)
    bad = 0
    for i in range(2**17):
        s = 255 if i<65536 else 65535
        x,y = divmod(i,256) if i<65536 else (i-65536,rng.randrange(65536))
        a,b = (x,y) if x<=y else (s-x,s-y)
        charge = (b-a)*(b+a)
        for cash in (max(0,charge-1),charge,CAP):
            actual = holdback(cash,tab[a],tab[b])
            require(actual==exposure(cash,s,x,y))
            bad += actual==REFUSE
    require(bad==r["insufficient"] and r["valid"]+bad==393216 and r["overflow"]==4096)
    for _ in range(r["overflow"]):
        require(holdback(*[rng.randrange(TOP+1) for _ in range(3)])==REFUSE)
    for phase in ("training","evaluation"):
        z = read("exposure-"+phase+".json")
        sources(z)
        a = read("sure-edit-"+phase+".json")
        require(z["n"]==8 and z["phase"]==phase and z["offers"]==a["counts"] and
                z["squares"]==65535 and 0<z["service"]<z["seconds"])
        hidden = (16*16*3,8000,2*32*32*3)
        visible = (32*32*3-hidden[0],8000,hidden[2])
        passed = refused = limit = 0
        for order in z["offers"].values():
            for dim,v in zip(hidden,order,strict=True):
                passed += dim*v["offers"]
                refused += v["partial"]
                limit += dim*v["partial"]
        c = z["calls"]
        require(c["success"]==passed and c["copy"]==sum(visible)*17*8 and
                refused<=c["failure"]<=limit)
        print(phase,passed,"coordinate debits,",refused,"refusals checked")


if __name__ == "__main__":
    verify()
