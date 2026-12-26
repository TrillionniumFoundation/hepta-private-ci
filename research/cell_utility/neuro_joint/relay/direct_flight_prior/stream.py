"""Seal chronological local inputs before fitting. Return fingerprints, never raw tables."""
from hashlib import sha256
from pathlib import Path
import json
import sys
from ..direct_flight.run import elapsed,tick
from ..direct_flight.simulator import check,digest,encode,fingerprint
from ..direct_flight_delay.route import SEEDS
from ..direct_flight_implicit.selection import inputs
from ..direct_flight_retry.policy import path,PRIMARY
from ..direct_flight_purchase.buy import buy
from ..direct_flight_visibility.view import Retained,Trace,minimum,INF
from ..direct_flight_witness.price import Cell
from ..direct_flight_bound.run import dependencies
from ..direct_flight_retry.run import HERE as RETRY,lock as retry_lock,provider
from ..direct_flight_purchase.run import HERE as PURCHASE,lock as purchase_lock
from ..direct_flight_visibility.run import HERE as FARE,lock as fare_lock
from ..direct_flight_witness.run import HERE as PRIOR,lock as prior_lock

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","stream.py",
         "../direct_flight_retry/source.json","../direct_flight_retry/selection.json",
         "../direct_flight_purchase/source.json","../direct_flight_purchase/selection.json",
         "../direct_flight_visibility/source.json","../direct_flight_visibility/selection.json",
         "../direct_flight_witness/source.json","../direct_flight_witness/selection.json",
         "../direct_flight_meter/results.json","../direct_flight_cohort/results.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def day_log(recorder,paid,retained,previous):
    bought = {e.q for e,x in zip(recorder.events,paid,strict=True) if x is not None}
    roster = {(retained.airport[u],retained.airport[v]):idx
              for (u,v),idx in retained.source.roster.items()}
    direct = {}
    for e in recorder.direct:
        direct.setdefault(e.batch,[]).append(e)
    views,days,requests = [],[],[]
    for j,batch in enumerate(recorder.rounds):
        if j%48 == 0:
            day = batch[0][0].date
            cells = [Cell(roster) for _ in range(8)]
            gate,complete,legs = {},{},set()
            snapshots = {}
        for e in direct.get(j,()):
            u,v = retained.airport[e.q.origin],retained.airport[e.q.dest]
            k = 3*roster[u,v]+e.q.profile
            local = cells[e.cell].price.get(k,INF)
            offer = min(local,complete.get(k,INF))
            all_paid = minimum(legs|cells[e.cell].legs,u,v,e.q.profile)
            views.append((local,min(local,gate.get(k,INF)),offer,all_paid))
            requests.append((j,e.cell,k,e.primary,local))
        for cell,(q,arm,retry) in zip(cells,batch,strict=True):
            check(q.date == day and not (retry and q in bought),"dated")
            cell.add(retained.legs(q,arm))
            if retry or q in bought:
                cell.add(retained.legs(q,1-arm))
        if j%48==47:
            check(len(snapshots)==11,"boundaries")
            days.append((snapshots,[c.direct.copy() for c in cells]))
        elif j%4==3:
            snapshots[j//4+1] = [(cell.price.copy(),cell.direct.copy()) for cell in cells]
            legs = set.union(*(c.legs for c in cells))
            for cell in cells:
                gate.update(cell.proposals(gate,True))
                complete.update(cell.proposals(complete,False))
    check(len(days)==12 and digest(views)==previous["trace"],"same paid price histories")
    # After matching all old events, use only the previously purchased complete candidates.
    check(previous["views"]["complete"][:2]==[sum(x[2]<r[3] for x,r in zip(views,requests,strict=True))]*2,
          "no missing paid outcome")
    outcomes = {}
    for row,e,event in zip(views,recorder.direct,requests,strict=True):
        check(event[:2]==(e.batch,e.cell) and event[3]==e.primary,"aligned events")
        if row[2]<e.primary:
            price = retained.source.selected(e.q,1).price
            check(price is not None and price <= row[2],"actual historical outcome")
            if row[0] >= e.primary:
                outcomes[8*e.batch+e.cell] = True
    check(len(outcomes)==previous["views"]["complete"][0]-previous["views"]["local"][0],"eligibility")
    data = dict(local=digest(days),buyers=digest(requests),historical=digest(outcomes),
                events=len(requests),potential=len(outcomes),
                closes=[sum(len(row) for row in offers) for _,offers in days])
    return data,days,requests,outcomes


def replay(repo,order,clock_path,callback=None,freeze=None):
    t = tick()
    source = lock()
    check(source==json.loads((HERE/"stream_source.json").read_bytes()) and order in ("0","1"),"lock")
    dependencies()
    base = json.loads((RETRY/"selection.json").read_bytes())
    purchase = json.loads((PURCHASE/"selection.json").read_bytes())
    fare = json.loads((FARE/"selection.json").read_bytes())
    witness = json.loads((PRIOR/"selection.json").read_bytes())
    check(base["source"]==retry_lock() and purchase["source"]==purchase_lock(),"base")
    check(fare["source"]==fare_lock() and witness["source"]==prior_lock(),"same paid histories")
    reverse = bool(int(order))
    times = dict(reverse=int(reverse),units="ns [wall,cpu]")
    out = dict(source=source,previous=digest(witness))
    for name in ("original","exchanged"):
        clocks = times.setdefault(name,{})
        src = provider(repo,name,reverse,False,clocks.setdefault("harness",{}))
        prior = witness[name]["observed"]
        retained = Retained(src,clocks.setdefault("replay",{}))
        traces = []
        for i,seed in enumerate(SEEDS):
            _,batches = inputs(src,seed)
            recorder = Trace(src)
            raw,_,_ = path(recorder,batches,4,PRIMARY,reverse,recorder.trigger)
            check(raw==base[name]["observed"]["panels"]["4"][i][PRIMARY],"primary")
            first,paid = buy(src,recorder.events,10,"first")
            check(first==purchase[name]["observed"]["panels"][i]["prices"]["10"]["first"],"existing purchases")
            h = tick()
            trace,days,requests,outcomes = day_log(recorder,paid,retained,prior["panels"][i])
            clocks.setdefault("stream",[]).append(elapsed(h))
            traces.append(trace)
            if callback is not None:
                check(trace==freeze[name]["traces"][i],"pre-fit seal")
                callback(name,i,days,requests,outcomes,reverse,clocks)
        check(fingerprint(retained.tool)==src.expected and len(retained.cache)==prior["replay_calls"]
              and retained.scans==prior["replay_scans"],"old paid calls")
        physical = src.accounting()
        physical["total_calls"] = physical["calls"]+len(retained.cache)
        physical["total_scans"] = physical["scans"]+retained.scans
        check(all(n <= witness[name]["physical"][k] for k,n in physical.items()),"call ceiling")
        out[name] = dict(traces=traces,physical=physical)
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return out


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv)==1 else replay(*sys.argv[1:])).decode())
