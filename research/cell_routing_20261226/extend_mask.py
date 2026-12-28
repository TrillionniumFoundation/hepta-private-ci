"""Reconstruct the earlier service cut without reading any new test labels."""
import sys
from pathlib import Path
import numpy as np
from circuit_bid import propose
from circuit_recount import BIDS
from feedback_experts import MODE
from massive_data import checked
from massive_panel import body,digest,require
from reserve_check import FROZEN
from reserve_trial import arrays
from wide_source import pin


def stamp(folder,settings,bids,panel,meta,signature):
    conf=checked(Path(meta),signature)
    with np.load(panel,allow_pickle=False) as f:
        z=f["z"]
    require(pin(z)==conf["vectors"],"embeddings")
    q=arrays(Path(folder),"freeze")
    menus=checked(Path(settings)/"reserve_frozen.json",FROZEN)["menus"]
    cut=checked(Path(bids)/"circuit_bid.json",BIDS)["config"]["cuts"][MODE]
    offers=propose(q,menus,z)
    prices=np.column_stack([t[3] for t in offers])
    high=prices.max(1)
    first=prices.argmax(1)
    mask=np.zeros_like(prices,dtype=bool)
    for i,j in enumerate(first):
        if cut[j] is not None and high[i]>=cut[j] and (prices[i]==high[i]).sum()==1:
            mask[i,j]=True
    return dict(source=signature,decisions=digest(mask.tolist()),counts=mask.sum(0).tolist())


if __name__=="__main__":
    sys.stdout.buffer.write(body(stamp(*sys.argv[1:]))+b"\n")
