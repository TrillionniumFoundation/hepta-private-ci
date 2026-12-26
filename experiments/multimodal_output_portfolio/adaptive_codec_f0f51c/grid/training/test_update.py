"""Check all four objective arms including a restart after checkpoint 8."""

import argparse
from pathlib import Path
import json
import os

import replica_update as u

r,w,it=u.r,u.w,u.it


def audit(cache,assets,arm,stage):
    folder,d,b,z=r.recover(cache,small=True)
    g,_=r.reference(assets)
    net=r.constructor(g,{})(arm[0],17)
    frame,_=r.paired.basis.estimate(net,d)
    expected=it.summary(it.v.appraise(net,frame,d,b,z))
    def signature():
        return {
            "inputs":u.fit.fingerprint(folder),"self":w.rg.sha(Path(__file__)),
            "update":w.rg.sha(Path(u.__file__)),
        }
    name="17"+arm
    dest=folder/"uninterrupted"/name
    other=folder/"interrupted"/name
    if stage=="initial":
        if dest.exists() or other.exists():
            raise ValueError("unused folders required")
    outcome=u.training(dest if stage=="initial" else other,signature(),signature,
                       name,net,frame,(d,b,z),expected,steps=9)
    if stage=="initial":
        other.mkdir(mode=0o700,parents=True)
        os.link(dest/"state_08.npz",other/"state_08.npz")
    else:
        ref=r.read(dest/"record.json")
        if (
            ref.keys()!=outcome.keys()
            or any(ref[k]!=outcome[k] for k in ref if k not in ("wall","cpu"))
        ):
            raise ArithmeticError("changed trajectory")
    return dict(
        weights=outcome["weights"],state=outcome["at"],start=outcome["initial"]["J"],
        end=outcome["current"]["J"],coefficient=outcome["coefficient"],
        choices=[t["kept"] for t in outcome["trajectory"]],
    )


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("cache",type=Path)
    p.add_argument("assets",type=Path)
    p.add_argument("arm",choices=it.PAIRS)
    p.add_argument("stage",choices=("initial","reopen"))
    r.mode()
    print(json.dumps(audit(**vars(p.parse_args()))))
