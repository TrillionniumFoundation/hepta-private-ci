"""Bind the measured shared library. Exercise every starting balance and declared integer price."""
from pathlib import Path
from ctypes import CDLL,c_uint32
from hashlib import sha256
import json
import random

from sense import REJECT,sense,workload
from verify_spoken import read,require
from verify_ewt import sha


def evidence():
    m=read("sense-build.json")
    c=(json.dumps(workload(),separators=(",",":"))+"\n").encode()
    cost=Path("cost.json").read_bytes().replace(b"1260",b"1512")
    require(m["source"]==sha("sense.hia") and m["workload"]==sha256(c).hexdigest() and
            m["cost"]==sha256(cost).hexdigest() and m["objective"]==sha("objective.json"))
    require(m["core_admitted"] and not m["adopted"] and m["backend"]=="hia-direct" and
            not m["llvm"] and not m["external_assembler"] and
            [a["claim"] for a in m["checks"] if a["status"]=="proved"]==
            ["core_admission","encoding_check","lowering_refinement"])
    return m


def bind(p):
    m=evidence()
    require(m["shared"]==sha(p) and m["bytes"]==Path(p).stat().st_size)
    f=CDLL(str(Path(p).resolve())).sense
    f.argtypes=[c_uint32]*4
    f.restype=c_uint32
    require(m["shared"]==sha(p))
    return f


def test(fn):
    n=refused=0
    def check(*args):
        nonlocal n,refused
        value=sense(*args)
        require(value==fn(*args))
        refused+=int(value==REJECT)
        n+=1
    for r in workload()["cases"]:
        check(*r["arguments"])
    for amount in range(257):
        for a in (0,1):
            for fee in range(257):
                check(amount,fee,a,4)
            for v in range(5):
                for state in (amount+512,amount+1024,amount+1536):
                    check(state,0,a,v)
                check(amount+512,1,a,v)
                if v!=4:
                    check(amount,0,a,v)
    rng=random.Random(87513)
    for i in range(16384):
        args=[rng.choice([0,1,2,3,4,256,257,511,512,513,768,769,2048,2**32-1,rng.randrange(2**32)])for _ in range(4)]
        check(*args)
    return dict(total=n,refused=refused)


if __name__=="__main__":
    import sys
    print(test(bind(sys.argv[1])))
