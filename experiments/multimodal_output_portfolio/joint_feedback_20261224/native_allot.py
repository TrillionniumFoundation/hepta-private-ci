"""Through the original Q24 solver and a distinct native per-provider receipt."""
import ctypes as C
from pathlib import Path
import json
import random
from hashlib import sha256

from allot import allot,workload,LIMIT,REFUSE,U
from verify_spoken import read,sources,require
from verify_ewt import sha


def evidence():
    z=read("allot-build.json")
    cases=(json.dumps(workload(),separators=(",",":"))+"\n").encode()
    cost=Path("cost.json").read_bytes().replace(b"1260",b"1350")
    require(z["source"]==sha("allot.hia") and z["workload"]==sha256(cases).hexdigest() and
            z["cost"]==sha256(cost).hexdigest() and z["objective"]==sha("objective.json"))
    require([x["claim"] for x in z["checks"] if x["status"]=="proved"]==
            ["core_admission","encoding_check","lowering_refinement"] and
            z["core_admitted"] and not z["adopted"] and z["backend"]=="hia-direct" and
            not z["llvm"] and not z["external_assembler"])
    return z["shared"]


def bind(path):
    digest=evidence()
    require(sha(path)==digest)
    library=C.CDLL(str(Path(path).resolve()))
    fn=library.allot
    fn.argtypes=[C.c_uint32]*4
    fn.restype=C.c_uint32
    require(sha(path)==digest)
    return fn


def probes(fn):
    total=rejected=0
    def test(a):
        nonlocal total,rejected
        x=allot(*a)
        require(x==fn(*a))
        total+=1
        rejected+=int(x==REFUSE)
    for v in workload()["cases"]:
        test(v["arguments"])
    rng=random.Random(87311)
    for j in range(16384):
        due=rng.randrange(LIMIT+1)
        peer=rng.randrange(due+1)
        own=due-peer
        prev=rng.randrange(LIMIT-peer+1)
        for t in ((prev,due,own,peer),(prev,due,own+1,peer),(prev,due,U-1,due+1),
                  (LIMIT-peer+1,due,own,peer),(prev,due,own,(peer-1)%U),
                  (prev,LIMIT+1,0,LIMIT+1),(U-1,due,own,peer)):
            test(t)
    return dict(calls=total,rejected=rejected)


class Receipts:
    def __init__(self,path):
        self.fn=bind(path)
        self.positive=0
        self.negative=0

    def replay(self,law,cap,part):
        import numpy as np
        state=[(0,)*4]
        for t in range(4):
            loc=law.leaf[law.at[t]]
            before=[0]*len(loc) if t==0 else law.parent[t-1]
            after=[]
            for j,i in enumerate(loc):
                prior=state[before[j]]
                row=[]
                for m in range(4):
                    due,peer=int(cap[i,t,m]),int(part[i,t,m])
                    nxt=self.fn(prior[m],due,due-peer,peer)
                    require(nxt!=REFUSE and nxt==prior[m]+peer and nxt==int(part[i,:t+1,m].sum()))
                    require(self.fn(prior[m],due,due-peer+1,peer)==REFUSE)
                    self.positive+=1
                    self.negative+=1
                    row.append(nxt)
                after.append(row)
            group=law.tree.raw[t][law.tree.first]
            require(np.array_equal(np.asarray(after)[group],part[:,:t+1].sum(1)))
            state=after


if __name__=="__main__":
    import sys
    print(probes(bind(sys.argv[1])))
