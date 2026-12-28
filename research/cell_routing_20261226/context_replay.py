"""Recompute the two native studies on the CPU without compiling or loading HIA."""
from hashlib import sha256
import json
from pathlib import Path

from context_checks import Full,Readout,need
from context_reference import reference
from context_run import SEEDS,STEPS,MODES,summary,trial

PINS={4:"10bc3ef7a89fb1260693ab5d029dc7a0292d033bb971686c0654190a403d8506",
      8:"4761a28d44672ffc7d335d7c0419640ece37506be1508a472cf50e39b3149321"}


def check(v):
    raw=Path(__file__).with_name(f"context_v{v}.json").read_bytes()
    need(sha256(raw).hexdigest()==PINS[v],"raw")
    data=json.loads(raw)
    need(data["native"]==[Full.image,Readout.image] and data["v"]==v
         and data["total"]==SEEDS*(v-1)**2 and data["length"]==STEPS
         and tuple(data["modes"])==MODES and data["aggregate"]==summary(data["per_seed"]),
         "identity")
    stream=sha256()
    checks=0
    for i,stored in enumerate(data["per_seed"]):
        replayed=trial(v,i,reference,lambda frame:reference(frame,True),stream)
        need(set(stored)==set(replayed),"tasks")
        for domain,rows in replayed.items():
            for j,r in enumerate(rows):
                known=stored[domain][j]
                need(len(known)==5 and known[:3]==r[:3] and known[3]>=0 and known[4]>=0,
                     (v,i,domain,MODES[j]))
                checks+=1
    need(stream.hexdigest()==data["states_and_tokens_sha256"],"output bytes")
    print(v,checks,stream.hexdigest(),flush=True)


if __name__=="__main__":
    for v in PINS:
        check(v)
