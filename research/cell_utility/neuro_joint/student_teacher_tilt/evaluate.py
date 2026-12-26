"""One frozen comparison, with descriptive costs and panel counts for independent audit."""
from collections import Counter
from fractions import Fraction as Q
from pathlib import Path
import json
import sys

from . import train as f

x,m,e,r,np,h,check = f.x,f.m,f.e,f.r,f.np,f.h,f.check
UNIT = m.P*e.UNIT


def ledger(people,data):
    gains = e.gain_table()[people]
    starts = data[:,:,:2].astype(np.int64)
    left = np.where(starts>0,m.N-starts,0)
    difference = (left[:,:,0]-left[:,:,1])*gains
    y = np.where(gains>0,difference,0)
    remainder = difference-y
    counts = Counter(zip(y.sum(axis=1).tolist(),remainder.sum(axis=1).tolist(),strict=True))
    return [[i,j,n] for (i,j),n in sorted(counts.items())]


def verify(result,rows):
    B,M,_ = h.load()
    amounts = [v for v,_,n in rows for _ in range(n)]
    check(len(amounts)==result["panels"] and all(n>0 for v,w,n in rows))
    check(Q(sum(n*(v+w) for v,w,n in rows),UNIT*len(amounts))==Q(result["average_x"]))
    recalculated = h.test(amounts,UNIT,B,M)
    check(all(result[key]==v for key,v in recalculated.items()))


def charges(effect,raw):
    amount = Q(effect["lower"])
    return {key:dict(measured_increment=raw[key]["increment_cpu_seconds"],
                     byte_count=raw[key]["payload_per_device"],
                     byte_only_at_lower=str(amount/raw[key]["payload_per_device"]),
                     cpu_only_at_lower=str(amount/Q(raw[key]["increment_cpu_seconds"]))
                     if Q(raw[key]["increment_cpu_seconds"])>0 else None)
            for key in ("batch","relay_estimate","repeat_estimate")}


def run(stream,clock):
    locked = (f.HERE/"selection.json").read_bytes()
    selection = json.loads(locked)
    raw = stream.read()
    check(x.digest(raw)==selection["choices"] and selection["bytes"]==len(raw)==r.PANEL_BYTES*f.PANEL_COUNT)
    check(selection["files"]==f.identity() and selection["columns"]==list(f.u.METHODS+f.u.MODES))
    number,commit = f.seed()
    check(commit==selection["seed"] and selection["panels"]==f.PANEL_COUNT)
    people = np.stack([f.profiles(number,j) for j in range(f.PANEL_COUNT)])
    data = np.frombuffer(raw,dtype="<u2").reshape(f.PANEL_COUNT,m.P,r.WIDTH)
    effect = h.analyze(people,data)
    panels = ledger(people,data)
    verify(effect,panels)
    gains = e.gain_table()
    margins = gains[people]
    arms = data[:,:,len(f.u.METHODS):len(f.u.METHODS)+2].astype(np.int64)-1
    selected = data[:,:,:2].astype(np.int64)
    check(((arms!=-1)|(selected==0)).all() and arms.min()>=-1 and arms.max()<m.K)
    peer,peer_report = e.evaluate(margins,selected[:,:,0])
    local,local_report = e.evaluate(margins,selected[:,:,1])
    limits = e.REMAINING*int(np.abs(gains).max())
    diff = e.difference(peer,local,limits,(arms[:,:,0],arms[:,:,1]),(selected[:,:,0],selected[:,:,1]))
    check(effect["average_x"]==diff["delta"])
    prior = e.costs(f.PANEL_COUNT*m.P,json.loads(clock),Q(diff["delta"]))
    check(locked==(f.HERE/"selection.json").read_bytes() and f.identity()==selection["files"])
    return dict(selection=x.digest(locked),runtime=x.digest(clock),primary=effect,descriptive=diff,
                peer=peer_report,local=local_report,costs=prior,conditional_prices=charges(effect,prior),
                counts=panels,unit=UNIT)


if __name__=="__main__":
    with Path(sys.argv[1]).open("rb") as stream:
        print(json.dumps(run(stream,(f.HERE/"runtime.json").read_bytes()),indent=2,sort_keys=True))
