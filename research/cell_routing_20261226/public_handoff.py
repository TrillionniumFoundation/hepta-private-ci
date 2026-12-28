"""Controller-side public display only. Answer keys stay outside the consumer."""
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

from live_bundle import ROOT,replay
from massive_guard import fourth
from massive_panel import require

VERSION=b"public-528c-S-01"
BOUND="f4850acc2995e045506f4cd885df8f7d7f92692093b7669f15a857d4a2b72408"


def inputs():
    state=replay([ROOT/"live_session_s.json"])
    require(state.head==BOUND,"session")
    data=fourth(state.task)
    return state,data


def fixed_weights(w):
    require(w.shape==(64,60) and np.isfinite(w).all() and abs(w).max()<1,"weights")
    return np.rint(w.T*2**38).astype("<i8").tobytes()


def payload(state,data):
    learn=state.state.leaf.fit
    z=data.examples[:,:63]
    x=np.rint(z*31)
    require(x.shape==(1990,63) and (abs(x)<=124).all() and np.array_equal(x/31,z),"input")
    return (VERSION+bytes.fromhex(BOUND)+bytes(state.task.owner.tolist())+
            x.astype("i1").tobytes()+fixed_weights(learn.base)+fixed_weights(learn.w))


if __name__=="__main__":
    packet=payload(*inputs())
    with Path(sys.argv[1]).open("xb") as f:
        f.write(packet)
    print(len(packet),sha256(packet).hexdigest())
