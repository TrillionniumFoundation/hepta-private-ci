"""Evaluate the precommitted tree policy once. Secondary contrasts are descriptive."""
from collections import Counter
from fractions import Fraction as Q
import json
from pathlib import Path
import sys

from . import train as f

h,e,m,x,np,check=f.mean,f.mean.e,f.m,f.x,f.np,f.check
UNIT=m.P*e.UNIT


def moments(gains,delta,B,M):
    keep=np.where(gains>0,delta,0)
    observed=keep.sum(axis=1).tolist()
    removed=(delta-keep).sum(axis=1).tolist()
    counts=Counter(zip(observed,removed,strict=True))
    result=h.test(observed,UNIT,B,M)
    result.update(average_x=e.average(delta),average_omitted=e.average(delta-keep))
    check(Q(result["average_x"])==Q(result["average_y"])+Q(result["average_omitted"]))
    return result,[[a,b,k] for (a,b),k in sorted(counts.items())]


def pricing(lower,average,timing,ledger,receipt,old_clock):
    n=f.N*m.P
    check(ledger==f.t.tree.ledger(f.N,4,f.WIDTH))
    phases=timing["phases"]
    live=timing["communication"]
    exchange=live["transport"]
    per=lambda value:Q(value,10**9*n)
    cpu=per(exchange["cpu"]+exchange["children"]+live["encode"]["cpu"])
    cpu+=per(phases["four"]["cpu"]-phases["local"]["cpu"])
    traffic=Q(ledger["wire"],n)
    def scenario(bytes_per,seconds):
        return dict(wire=str(bytes_per),cpu=str(seconds),byte_price_lower=str(lower/bytes_per),
                    byte_price_mean=str(average/bytes_per),cpu_price_lower=str(lower/seconds) if seconds>0 else None,
                    cpu_price_mean=str(average/seconds) if seconds>0 else None)
    result=dict(infinite=scenario(traffic,cpu))
    for profile,load in (("PKS1_zlib",timing["receiver"]["all"]["cpu"]),
                          ("PKM1_zlib",old_clock["receiver_decode"]["cpu"])):
        unpack=old_clock[profile]["verify_and_open"]["cpu"]
        once=Q(load+unpack,10**9)
        size=receipt["transfers"][profile]["bytes"]
        result[profile]=dict(bytes=size,cpu=str(once),
            windows={k:scenario(traffic+Q(size,k),cpu+once/k) for k in (1,100,1000,10000)})
    peer_increment=per(phases["legacy_peer_posterior"]["cpu"]+phases["legacy_peer_choice"]["cpu"]
                       -phases["legacy_local_choice"]["cpu"])
    result["full_other"] = dict(logical_wire=e.SENDS,batch_increment=str(peer_increment))
    return result


def run(choices):
    raw=(f.HERE/"selection.json").read_bytes()
    timing=(f.HERE/"runtime.json").read_bytes()
    historical=(f.packet.HERE/"shipping_runtime.json").read_bytes()
    selection=json.loads(raw)
    number,seed=f.seed()
    check(selection["files"]==f.identity() and seed==selection["seed"])
    check(selection["choices"]==x.digest(choices) and len(choices)==f.N*m.P*12)
    _,_,_,receipt=f.sources()
    people=np.stack([f.g.profiles(value,f.CATEGORY,index) for value,index in
                     (f.point(number,j) for j in range(f.N))])
    check(people.min()>=0 and people.max()<96)
    for lo,hi in f.g.t.t.INTERVALS:
        included=(people>=lo)&(people<hi)
        check((included.sum(axis=1)==16).all())
        check((np.where(included,people,-1).max(axis=1)==np.where(included,people,96).min(axis=1)).all())
    B,M,rest=h.load()
    records=np.frombuffer(choices,dtype="<u2").reshape(f.N,m.P,6).astype(np.int64)
    starts=records[:,:,:3]
    arms=records[:,:,3:]-1
    check(((starts==0)|((starts>=m.N-rest)&(starts<m.N))).all())
    check(arms.min()>=-1 and arms.max()<m.K and ((arms!=-1)|(starts==0)).all())
    table=e.gain_table()
    gains=table[people]
    limit=e.REMAINING*int(np.abs(table).max())
    values,methods=[],{}
    for j,tag in enumerate(("four","local","full")):
        score,stats=e.evaluate(gains,starts[:,:,j])
        values.append(score)
        methods[tag]=stats
    result,counts=moments(gains,values[0]-values[1],B,M)
    comparisons={}
    for j,name in ((1,"local"),(2,"full")):
        comparisons[name]=e.difference(values[0],values[j],limit,
                                       (arms[:,:,0],arms[:,:,j]),(starts[:,:,0],starts[:,:,j]))
    check(comparisons["local"]["delta"]==result["average_x"])
    cost=pricing(Q(result["lower"]),Q(result["average_x"]),json.loads(timing),selection["network"]["ledger"],
                 receipt,json.loads(historical))
    check(f.identity()==selection["files"] and raw==(f.HERE/"selection.json").read_bytes())
    return dict(selection=x.digest(raw),runtime=x.digest(timing),earlier_runtime=x.digest(historical),
                primary=result,comparisons=comparisons,methods=methods,prices=cost,unit=UNIT,counts=counts)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1]).read_bytes()),sort_keys=True,indent=2))
