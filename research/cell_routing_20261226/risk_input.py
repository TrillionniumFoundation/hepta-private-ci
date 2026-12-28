"""Reuse the historical experts and predeclared service winners unchanged."""
from hashlib import sha256
from pathlib import Path
from typing import NamedTuple
import numpy as np

from circuit_recount import BIDS
from expand_features import project,properties,ridge,value
from extend_check import PINS,ROOT
from extend_source import read
from massive_data import checked
from massive_panel import digest,require
from reserve_check import FROZEN
from reserve_trial import arrays

REJECT=-3
POLICY=("common","separate","open")
ROOM=(None,0,1)
ORDER=("asc","desc",*range(16))
PANELS=("dev","reserve","official")


class Offer(NamedTuple):
    index:int
    old:bool
    a:int
    b:int
    vote:int
    merged:int
    pool:tuple
    common:bool
    separate:bool

    def requests(self,gate):
        if self.old:
            return tuple(dict.fromkeys((self.vote,self.a,self.b)))
        if (self.common,self.separate,True)[gate]:
            return (self.merged,)
        return ()


def sequence(panel,rows,seed):
    def key(i):
        original=rows[i].index
        if seed=="asc":
            return original
        if seed=="desc":
            return -original
        raw=f"hepta-order-v1/{panel}/{seed}/{original}".encode()
        return sha256(raw).digest(),original
    return sorted(range(len(rows)),key=key)


def features(row,w,cuts):
    s=value(row,w)
    def accepted(i,name):
        return cuts[name] is not None and bool(s[i]>=cuts[name])
    result=[]
    for i,n in enumerate(row["ids"]):
        opts=tuple(sorted({int(x) for x in row["all_answers"][i] if x>=0}))
        a,b,v,m=(int(row[k][i]) for k in ("adaptive","bp","vote","merged"))
        require(set((a,b,v,m))<=set(opts) and max(opts)<15,"candidate membership")
        result.append(Offer(int(n),bool(row["old"][i]),a,b,v,m,opts,
                            accepted(i,"common"),accepted(i,"separate")))
    return result


def inputs(folder,settings,bids,larger):
    meta={k:checked(ROOT/(k+".json"),v) for k,v in PINS.items()}
    menus=checked(Path(settings)/"reserve_frozen.json",FROZEN)["menus"]
    bid=checked(Path(bids)/"circuit_bid.json",BIDS)
    q=arrays(Path(folder),"freeze")
    dev=properties(q,menus,bid,True)
    params=[ridge(*dev,i) for i in range(10)]
    require([digest(k) for k in params]==[p["fit"] for p in meta["expand_frozen"]["rules"]],
            "frozen fits")
    masks=meta["extend_mask"]
    z,labels=read(Path(larger),checked(ROOT/"extend_source.json",masks["source"]))
    panels=[dev,properties(arrays(Path(folder),"score"),menus,bid,False),
            project(q,menus,bid,z,labels,masks["decisions"])]
    limits=meta["extend_frozen"]["limits"]
    for p,(raw,truth),n,key in zip(PANELS,panels,(3100,1252,5498),
                                   ("frozen","reserve","official"),strict=True):
        history=meta["extend_"+key]["study"]
        groups=[features(r,w,c) for r,w,c in zip(raw,params,limits,strict=True)]
        ids=[o.index for g in groups for o in g]
        require(len(groups)==10 and len(set(ids))==len(ids)==history["winners"] and
                min(ids)>=0 and max(ids)<n==history["panel"],"winner inventory")
        yield p,groups,[list(map(int,y)) for y in truth],history
