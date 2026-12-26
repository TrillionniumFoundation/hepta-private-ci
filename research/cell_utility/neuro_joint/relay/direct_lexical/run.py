"""One residual per owner and one complete downlink under an incremental envelope."""
from collections import Counter
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

import numpy as np

from ..direct_history.system import COLUMNS,score,solution
from ..direct_history.wire import acknowledge,encode as history_packet,stats
from ..direct_personal.edit import dual,permutations
from ..direct_shards.wire import N
from ..direct_stream.protocol import SCHEDULE,schedule,start
from ..direct_stream.reference import panels
from ..model import check
from .diagnostic import approximate,audit,form
from .lock import HERE,bind
from .wire import attach,broadcast,encode,reserve,restore,separate,width


MODES = ("isotropic","root","zeros","coordinates","labels")
FORMATS = {"b4":(4,4),"b8":(8,8),"matched4":(4,8)}
PRIMARY = "first16_b4_isotropic"
FIELDS = ("credit","requested","charged","balance","virtual","exchanged","pending_rows")


def evaluate(waves,key,credits,cols,bits,limit,mode):
    idx = np.r_[0,1+cols]
    d = len(idx)
    shared = start().astype(float)
    local = [shared]*8
    history = [[] for _ in range(8)]
    seen = [0]*8
    state = np.zeros(d*(d+3)//2,"<i8")
    actual = virtual = 0
    outputs,ledger,checks = [],[],[]
    timing,cost = Counter(),Counter()
    for seq,(blocks,credit) in enumerate(zip(waves,credits,strict=True),1):
        begin = perf_counter_ns()
        design = [np.c_[np.ones(len(x)),x] for x,_,_ in blocks]
        p = np.concatenate([np.clip(a@shared,0.,1.) for a in design])
        q = np.concatenate([np.clip(a@b,0.,1.) for a,b in zip(design,local,strict=True)])
        predicted = perf_counter_ns()
        y,ids = (np.concatenate(v) for v in zip(*(b[1:] for b in blocks),strict=True))
        outputs.append((ids,y,p,q))
        mixed = permutations(blocks,key) if mode=="labels" else [v for _,v,_ in blocks]
        for i,(_,v,_) in enumerate(blocks):
            history[i].append((design[i],v.astype(float),mixed[i].astype(float)))
        rows = [tuple(np.concatenate(v) for v in zip(*h,strict=True)) for h in history]
        merged = perf_counter_ns()
        counts = [stats(a[seen[i]:,idx],v[seen[i]:]) for i,(a,v,_) in enumerate(rows)]
        packets = [history_packet(counts[i],int(counts[i][0]),i,seq)[0] for i in range(1,8)]
        up = sum(map(len,packets))
        entry = reserve(actual,virtual,credit,d,up,bits,limit)
        _,_,spent,actual,virtual,take = entry
        cost.update(schedule=SCHEDULE,proposed=entry[1])
        charged = perf_counter_ns()
        timing.update(prediction=predicted-begin,append=merged-predicted,history_schedule=charged-merged)
        if take:
            values = form(rows,idx,mode)
            formed = perf_counter_ns()
            payload = [encode(v,bits) for v in values]
            messages = [attach(blob,payload[i],i,seq,bits) for i,blob in enumerate(packets,1)]
            source = sum(map(len,messages))
            check(source==up+7*width(bits),"uplink")
            sent = perf_counter_ns()
            incoming = [restore(payload[0],bits)]
            state += counts[0]
            for i,blob in enumerate(messages,1):
                restored,gradient = separate(blob,i,seq,d,bits)
                check(np.array_equal(restored,counts[i]),"counts")
                state += restored
                incoming.append(gradient)
            seen = [len(v) for _,v,_ in rows]
            check(int(state[0])==sum(seen),"admission")
            decoded = perf_counter_ns()
            center = solution(state,d)
            lexical = approximate(incoming,rows[0][0][:,65:],int(state[0]),mode)
            fitted = perf_counter_ns()
            h,x,down = broadcast(center,lexical,bits,seq)
            shared = np.zeros(N)
            shared[idx],shared[65:] = h,x
            installed = perf_counter_ns()
            ack = acknowledge(seq)
            check(source+down+ack+SCHEDULE==spent,"receipt")
            received = perf_counter_ns()
            cost.update(upload=source,down=down,ack=ack,updates=1,
                        lexical_both=14*width(bits),history_up=up)
            checks.append(audit(rows,idx,center,shared,lexical,values,incoming,mode))
            audited = perf_counter_ns()
            timing.update(residual=formed-charged,encode=sent-formed,decode=decoded-sent,
                          fit=fitted-decoded,distribution=installed-fitted,
                          acknowledgement=received-installed,audit=audited-received)
        pending = sum(len(v)-seen[i] for i,(_,v,_) in enumerate(rows))
        check((pending==0)==bool(take),"backlog")
        ledger.append([*entry,pending])
        ready = perf_counter_ns()
        local = [dual(a,v,shared) for a,v,_ in rows]
        finished = perf_counter_ns()
        timing.update(edit=finished-ready,total=finished-begin)
        if seq==len(waves):
            timing["last_edit"] = finished-ready
    check(sum(r[2] for r in ledger)==sum(cost[k] for k in ("schedule","upload","down","ack")),
          "traffic")
    overview = {k:[float(np.mean([v[k] for v in checks])),max(v[k] for v in checks)]
                for k in (checks[0] if checks else {})}
    return dict(all=score(outputs),later=score(outputs[1:]),ledger=ledger,
                cost=dict(cost),audit=overview),dict(timing)


def panel(key,waves,reference,old):
    credits = []
    balance = 0
    for blocks,ref in zip(waves,reference["waves"],strict=True):
        bill = schedule(balance,blocks)
        check(bill==ref["bill"],"new rows only")
        balance = bill["balance"]
        credits.append(bill["credit"])
    results,timing = {},{}
    controls = dict(old["controls"])
    for name in ("first16","first64"):
        for fmt,(bits,limit) in FORMATS.items():
            head = name+"_"+fmt+"_"
            for mode in MODES:
                result,clock = evaluate(waves,key,credits,COLUMNS[name],bits,limit,mode)
                results[head+mode],timing[head+mode] = result,clock
                check(result["ledger"]==results[head+"isotropic"]["ledger"],"equal bytes")
                if fmt=="matched4":
                    other = results[name+"_b8_"+mode]
                    for left,right in zip(result["ledger"],other["ledger"],strict=True):
                        check(left[4:]==right[4:] and left[2]<=right[2],"matched time")
            baseline = old["variants"][name+"_all_b8"]
            empty = results[head+"zeros"]
            if sum(v[5] for v in empty["ledger"])==4:
                check(all(empty[k]==baseline[k] for k in ("all","later")),"history replay")
        controls[name] = {k:baseline[k] for k in ("all","later")}
    return dict(variants=results,controls=controls),timing


def run(archive,*args):
    begin = perf_counter_ns()
    folder = Path(args[-1])
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=folder) as tmp:
        source,prior,frozen,old = bind(*args[:-1],Path(tmp))
        check(source==json.loads((HERE/"source.json").read_text()),"binding")
        bound = perf_counter_ns()
        data = dict(panels(archive,prior))
        projected = perf_counter_ns()
        check(data.keys()==frozen["panels"].keys()==old["panels"].keys() and len(data)==12,"roster")
        results,timing = {},{}
        for key,waves in data.items():
            results[key],timing[key] = panel(key,waves,frozen["panels"][key],old["panels"][key])
    clock = dict(total=perf_counter_ns()-begin,binding=bound-begin,projection=projected-bound,panels=timing)
    (folder/"timing.json").write_text(json.dumps(clock,sort_keys=True,separators=(",",":")))
    return dict(source=source,fields=FIELDS,primary=PRIMARY,panels=results)


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
