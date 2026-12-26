"""Paired diagnostic on previously visible panels. No data from either confirmation sample."""
from hashlib import sha256
from fractions import Fraction as Q
import json
from pathlib import Path
import struct
import sys

from . import rollout as r
from ..student_teacher_roc import replay as old

dev,t,d,np,check,HERE=r.dev,r.t,r.d,r.np,r.check,r.HERE
prev,g,e=old.prev,r.g,old.e
N,M=t.g.N,t.g.M
FILES=("selection.json","rollout.json","drift.json","assess.py","test_assess.py",
       "../student_teacher_roc/replay.py","../student_teacher_roc/selection.json","../student_teacher_roc/results.json",
       "../student_teacher_roc/runtime.json","../student_teacher_pilot/price.json","../student_teacher_pilot/replay.py",
       "../student_teacher_confirm/results.json","../student_teacher_decide/evaluate.py",
       "../student_teacher_decide/results.json")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def reference(keys,packet,k):
    decisions=[]
    check(len(keys)%N==0)
    jumps=struct.unpack_from("<"+"h"*t.a.N,packet)
    for left in range(0,len(keys),N):
        j=0
        for i in range(M+1):
            action=(d.USE if j>k else d.LOCAL if j < -k else packet[2*t.a.N+i*(2*k+1)+j+k])
            if action==d.ASK:
                check(i<M)
                j+=jumps[keys[left+i]]
                decisions.append(action)
            else:
                check(action in (d.LOCAL,d.USE))
                decisions.extend([action]*(N-i))
                break
    check(len(decisions)==len(keys))
    return np.asarray(decisions,dtype=np.uint8)


def visible(raw,packet,online,legacy):
    stamp=t.start()
    peers,tags,seed,_=prev.prev.visible(raw)
    cost=dict(prepare=t.elapsed(stamp))
    allkeys=np.array([r.old.l.rank(np.bincount(v,minlength=4).tolist()) for v in tags],dtype="<u2")
    oracle=json.loads((prev.prev.HERE/"results.json").read_bytes())
    check(sha256(allkeys.tobytes()).hexdigest()==oracle["keys"])
    signals=np.asarray(t.previous.read(bytes.fromhex(legacy["signal"])))[allkeys]
    cut=r.wire.a.TRAIN
    tags,peers=tags[cut:],peers[cut:]
    check(sha256(tags.tobytes()).hexdigest()==online["tags"])
    complete=np.ones_like(tags)
    runs=[]
    with dev.compiled() as (dll,info):
        check(info==online["compiler"])
        adapter=dev.Adapter(dll,packet)
        expected=reference(allkeys[cut:],packet,adapter.k)
        for _ in range(11):
            stamp=t.start()
            requests,outcome=adapter.run(peers,tags,complete)
            runs.append(t.elapsed(stamp))
            check((requests==expected[:,None]).all() and (outcome==np.where(expected[:,None]==d.USE,d.USE,d.LOCAL)).all())
        check(sha256(expected.tobytes()).hexdigest()==online["demand"])
        # In every period, inject a common barrier failure on the first probe.
        complete[::N,:]=0
        need,use=adapter.run(peers,tags,complete)
        check((need[::N]==d.ASK).all() and (use==0).all() and int((need>0).sum())==len(need)//N*48)
        # A single receiver missing the barrier can only disable that local receiver.
        complete[:]=1
        complete[::N,0]=0
        need,use=adapter.run(peers,tags,complete)
        check((use[:,0]==d.LOCAL).all() and (use[:,1:]==outcome[:,1:]).all())
    cost.update(batch=runs,per_window=str(Q(sorted(x["cpu"] for x in runs)[5],10**9*tags.size)))
    return seed,expected,signals[cut:],cost


def schedule(modes):
    active=modes==d.USE
    ask=modes==d.ASK
    table=active.reshape(-1,N)
    probes=ask.reshape(-1,N).sum(axis=1)
    count=table.sum(axis=1)
    check((probes<=M).all() and (count==(N-probes)*(count>0)).all())
    check((ask.reshape(-1,N)==(np.arange(N)<probes[:,None])).all())
    return dict(periods=len(probes),declared=int((count>0).sum()),probe=int(probes.sum()),
                active=int(active.sum()),sent=int((active|ask).sum()),wire=int((active|ask).sum())*145,
                probe_lengths=np.bincount(probes,minlength=M+1).tolist())


def score(seed,body,commands,signal,online,legacy,history):
    previous=json.loads((prev.prev.HERE/"results.json").read_bytes())
    alpha=json.loads((r.wire.HERE/"selection.json").read_bytes())
    check(sha256(body).hexdigest()==alpha["choices"])
    data=np.frombuffer(body,dtype="<u2").reshape(-1,48,4,2)[r.wire.a.TRAIN:]
    chosen=np.where((commands==d.USE)[:,None,None],data[:,:,2],data[:,:,3])
    check(sha256(chosen.tobytes()).hexdigest()==online["outputs"])
    scores=e.gain_table()
    limit=e.REMAINING*int(np.abs(scores).max())
    groups={}
    for name,key,left,right,offset in r.wire.slices():
        if name=="train":
            continue
        part=slice(offset-r.wire.a.TRAIN,offset-r.wire.a.TRAIN+right-left)
        previous_signal=signal[part]
        old_use,_=prev.masks(legacy["adaptive"]["policy"],previous_signal)
        other=history["cases"][name]["trials"]["adaptive"]
        check(sha256(old_use.astype(np.uint8).tobytes()).hexdigest()==other["active_schedule"])
        rows=data[part].astype(np.int64)
        labels=np.stack([g.profiles(seed,key,j) for j in range(left,right)])
        gain=scores[labels]
        baselines=[]
        for column,method in ((2,"always"),(3,"local")):
            first=rows[:,:,column,0]
            rewards,stats=e.evaluate(gain,first)
            check(stats==previous["categories"][name][method])
            baselines.append((rewards,first,rows[:,:,column,1]))
        mask=commands[part]==d.USE
        current=prev.prev.group(gain,rows,mask,baselines,limit)
        oldstats=prev.prev.group(gain,rows,old_use,baselines,limit)
        check(oldstats["versus_local"]==other["versus_local"])
        def outputs(where):
            return tuple(np.where(where[:,None],v,u) for v,u in zip(*baselines,strict=True))
        pair=prev.prev.contrast(outputs(mask),outputs(old_use),limit)
        check(Q(pair["delta"])==Q(current["versus_local"]["delta"])-Q(other["versus_local"]["delta"]))
        usage=schedule(commands[part])
        check(usage["active"]==current["active"])
        groups[name]=dict(measured=current,usage=usage,against_binary=pair,
                          wire_change=usage["wire"]-other["wire"],panels=right-left)
    return groups


def charges(entry,fees,clock,prior):
    # Single operating-point model, not a bound on network congestion or processor time.
    price=Q(clock)
    value=Q(423817,10**9)
    costs={}
    unit=lambda v:Q(v,t.GRID*N)
    for name,group in entry["mechanisms"].items():
        row=group["measures"]
        active=unit(row["active"][1])
        sent=unit(row["sent"][1])
        cpu=sent*Q(fees["tree"])+active*Q(fees["extra_choice"])+price
        wire=sent*Q(145,48)
        baseline=prior["adaptive"][name]
        diff_cpu=cpu-Q(baseline["cpu"])
        diff_wire=wire-Q(baseline["wire"])
        report=dict(cpu=str(cpu),wire=str(wire),change_cpu=str(diff_cpu),change_wire=str(diff_wire))
        if name=="hidden":
            low=unit(row["active"][0])*value
            report.update(lower=str(low),cpu_crossing=str(low/cpu),wire_crossing=str(low/wire))
        costs[name]=report
    return costs


def run(raw,packet,body):
    files=identity()
    record=json.loads((HERE/"selection.json").read_bytes())
    online=json.loads((HERE/"rollout.json").read_bytes())
    check(online["files"]==r.identity() and online["matched"] and record["files"]==t.identity())
    legacy=json.loads((t.bit.HERE/"selection.json").read_bytes())
    history=json.loads((t.bit.HERE/"results.json").read_bytes())
    check(legacy["files"]==t.bit.identity() and history["files"]==old.identity())
    seed,modes,signal,clock=visible(raw,packet,online,legacy)
    mark=t.start()
    groups=score(seed,body,modes,signal,online,legacy,history)
    clock["score"]=t.elapsed(mark)
    fees=json.loads((prev.HERE/"price.json").read_bytes())
    proof=json.loads((HERE/"../student_teacher_confirm/results.json").read_bytes())
    check(Q(proof["primary"]["lower"])==Q(423817,10**9))
    prior=json.loads((t.bit.HERE/"runtime.json").read_bytes())
    entry=record["trials"][str(record["selected"])]
    clock["prices"]=charges(entry,fees,clock["per_window"],prior)
    delta=Q(entry["mechanisms"]["hidden"]["measures"]["active"][0]-
            legacy["adaptive"]["states"]["hidden"]["active"][1],t.GRID*N)
    check(delta>0 and files==identity())
    return dict(files=files,classes=groups,
                extra_lower=str(delta*Q(proof["primary"]["lower"])),devices=len(modes)*48,
                common_failure="local_until_reset",single_failure="local_receiver_only",
                binary=t.metadata(bytes.fromhex(legacy["signal"])+"".join(legacy["adaptive"]["policy"]).encode()),
                release=record["packet"]),clock


if __name__=="__main__":
    results,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:5]))
    with Path(sys.argv[1]).open("x") as stream:
        print(json.dumps(clock,indent=2,sort_keys=True),file=stream)
    print(json.dumps(results,indent=2,sort_keys=True))
