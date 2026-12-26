"""Recover terminal coefficients without access to the extrapolation archive."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np

from prefix import DOMAINS
from ..direct_bids.replay import prices
from ..direct_bitstar.protocol import Position
from ..direct_cache.wire import Prior
from ..direct_line.dyadic import prepare
from ..direct_plane.plane import guarded
from ..direct_plane.wire import install,single,upstream as plain
from ..direct_residual.codec import improved
from ..direct_residual.lock import bind
from ..direct_residual.replay import METHODS
from ..direct_residual.wire import projected_reply,upstream
from ..direct_shrink.schedule import roster
from ..direct_stream.reference import panels
from ..model import check
from ..teacher_transfer.streams import TEACHERS,donors,histories,inventory


HERE = Path(__file__).resolve().parent
ARMS = ("plain",*METHODS)
PRIMARY = "previous_tight"
CONTROLS = ("plain","previous_coarse","random_tight")
FILES = ("PLAN.md","freeze.py","targets.py","score.py","test_transfer.py",
         "../direct_residual/source.json","../direct_residual/results.json","../direct_residual/lock.py",
         "../direct_residual/wire.py","../direct_residual/replay.py","../direct_residual/codec.py",
         "../direct_plane/results.json","../direct_plane/plane.py","../direct_plane/wire.py",
         "../direct_plane/replay.py","../direct_stream/reference.py","../teacher_transfer/streams.py",
         "../teacher_transfer/scoring.py","../../../transfer_domain/visibility.py",
         "../../../transfer_domain/dialogue/events.py","../../../transfer_domain/freeze.py",
         "../../../prefix.py","../../student_teacher_fresh/sources.json","../../../recheck/exposure.json")


def read(path):
    return json.loads((HERE/path).read_bytes())


def method(kind,h,v,z,active,fine,inputs,seq):
    center,radius,refined,error,size,_ = projected_reply(inputs,v,z,active,fine,seq)
    old = single(h,v,center,radius)
    base = (*old,0.)
    if kind=="plain":
        return {"plain":base},size
    coarse = tight = base
    if active:
        coarse,proposal,_,bounds = guarded(h,v,z,old,center,radius)
        proof = improved(h,v,z,old,proposal,bounds,refined,error) if fine else bounds
        tight = proposal if proof and proof[1]<0 else coarse
    return {kind+"_coarse":coarse,kind+"_tight":tight},size


def rebuild(waves,previous,control):
    states = dict(previous,plain=control)
    position = Position(0)
    old = [None]*8
    history = [[] for _ in old]
    terminal = {}
    spent = dict.fromkeys(ARMS,0)
    for seq,blocks in enumerate(waves,1):
        quotes,_ = prices(blocks)
        for i,(x,y,_) in enumerate(blocks):
            history[i].append((np.c_[np.ones(len(x)),x],y.astype(float)))
        rows = [tuple(np.concatenate(t) for t in zip(*q,strict=True)) for q in history]
        inputs = [prepare(*rows[i]) for i in roster(position.root)]
        transition = None
        for kind in ("plain","previous","random"):
            if kind=="plain":
                h,v,z,active,raw,bill,nxt,nominal = plain(rows,quotes,seq,position,[None]*8,kind)
                fine = False
            else:
                h,v,z,active,fine,raw,bill,nxt,nominal = upstream(rows,quotes,seq,position,old,kind)
            check(transition in (None,(raw,nxt)),"same basis and roles")
            transition = raw,nxt
            choices,bill["reply"] = method(kind,h,v,z,active,fine,inputs,seq)
            for name,params in choices.items():
                weights,extra = install(v,z,params,active,nxt,seq)
                terminal[name] = weights
                fees = bill+extra
                record = states[name]["waves"][seq-1]
                check(fees==record["bill"] and fees.total()==record["fee"]<=nominal,"prior cost")
                check(sha256(weights.astype("<f8").tobytes()).hexdigest()==record["model"],"prior weights")
                spent[name] += fees.total()
        position = transition[1]
        old = [Prior(seq,transition[0])]*8
    check(seq==4 and set(terminal)==set(ARMS),"complete")
    return terminal,{k:dict(fee=spent[k],model=states[k]["waves"][-1]["model"]) for k in ARMS}


def freeze(archive,*args):
    code = {f:sha256((HERE/f).read_bytes()).hexdigest() for f in FILES}
    with TemporaryDirectory() as tmp:
        source,prior,_ = bind(*args,Path(tmp))
    old = read("../direct_residual/results.json")
    check(source==old["source"]==read("../direct_residual/source.json"),"prior source")
    plain_data = read("../direct_plane/results.json")["panels"]
    models,proofs,seen = {},{},{}
    for key,waves in panels(archive,prior):
        models[key],proofs[key] = rebuild(waves,old["panels"][key],plain_data[key]["plain"])
    for domain in DOMAINS:
        groups,_,_ = inventory(archive,domain,True)
        for excluded in TEACHERS:
            history = set()
            for name in donors(excluded):
                history.update(histories(groups[name]).tolist())
            for order in ("forward","reverse"):
                seen["_".join((domain,excluded,order))] = history
    check(models.keys()==seen.keys()==old["panels"].keys() and len(seen)==12,"paths")
    return dict(code=code,terminals=proofs),models,seen


if __name__=="__main__":
    print(json.dumps(freeze(*sys.argv[1:])[0],sort_keys=True,indent=1,allow_nan=False))
