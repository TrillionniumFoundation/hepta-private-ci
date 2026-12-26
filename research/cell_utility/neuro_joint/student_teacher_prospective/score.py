"""Replay every frozen visibility decision, then continue the paired outcomes."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import select as s, audit
from ..student_teacher_paired import score as old
from ..student_teacher_streaming import rebuild

d,np,t,check,HERE=s.d,s.np,s.t,s.check,s.HERE
TAGS=s.TAGS


def tariffs(values):
    table,meta=rebuild.curves()
    expected=json.loads((s.live.HERE/"rtable.json").read_bytes())
    _,reference,(earlier,_,_)=rebuild.fit.r.sources()
    original=dict(response=reference["compiler"],calibration=earlier["compiler"])
    check(meta==original or all(meta[key]==expected[key] for key in meta))
    charges=[]
    for j,keys in enumerate(table.words):
        check(np.array_equal(table.answers[j][keys]*np.asarray(old.b.a.MARGINS,np.int64),values[:,j]))
        charges.append(table.prices[j][keys])
    prices=np.column_stack(charges)
    check(prices.shape==(58905,7) and int(prices.min())>0)
    gains=old.d.m.report.lag.r.e.gain_table()
    check(gains.shape==(288,) and old.d.m.report.lag.r.e.UNIT==audit.UNIT==old.audit.UNIT)
    check(int(np.abs(gains).max())==old.audit.MAX_GAIN==50832 and old.audit.MAX_LEFT==458)
    constants=json.loads((HERE/"../student_teacher_tilt/constants.json").read_bytes())
    check(constants["rest"]==458 and all(row["attained_left"]<=458 for row in constants["arms"]))
    return table.policy,prices,gains


def continue_pair(fn,law,batch,tariff,random):
    policy,prices,gains=tariff
    changed=np.flatnonzero(batch.arms[:,0]!=batch.arms[:,1])
    ids=batch.indices[changed]
    moves=batch.arms[changed]
    stops=np.zeros((len(changed),2),dtype=np.int64)
    digest=sha256()
    for start in range(0,len(changed),4096):
        span=slice(start,start+4096)
        at=ids[span]
        draws=random.integers(0,law[0],size=(len(at),old.SLOTS),dtype=np.uint64)
        tape,_=d.g.simulate(fn,law,batch.trial.state[at],batch.trial.teacher[at],draws)
        digest.update(tape.tobytes())
        for j in range(2):
            arms=moves[span,j]
            fees=prices[batch.trial.local.reshape(-1)[at],np.maximum(arms,0)]
            stops[span,j]=old.first(policy,tape,arms,fees)
    digest.update(stops.astype("<u2").tobytes())
    return ids,stops,gains[batch.trial.state[ids]],digest.digest()


def assign(paths,ids,stops,gains):
    check(stops.shape==(len(ids),2) and gains.shape==ids.shape)
    check(not len(ids) or (np.diff(ids)>0).all())
    check(((stops==0)|((stops>=54)&(stops<=511))).all())
    left=np.where(stops>0,512-stops,0)
    raw=(left[:,0]-left[:,1])*gains
    check((np.abs(raw)<=audit.BOUND).all())
    increments=s.additions(paths)
    report={}
    for tag in TAGS:
        paid,active=increments[tag]
        included=active[ids//48]
        period=(ids[included]//48)//64
        values=raw[included]
        total=np.zeros(d.BATCH,dtype=np.int64)
        np.add.at(total,period,values)
        rows=list(map(list,zip(total.tolist(),paid.tolist(),active.reshape(-1,64).sum(axis=1).tolist(),
                              [1]*d.BATCH,strict=True)))
        hits=stops[included]
        points=left[included]
        numbers=dict(changed=len(values),up=int((values>0).sum()),down=int((values<0).sum()),
                     triggered_peer=int((hits[:,0]>0).sum()),triggered_local=int((hits[:,1]>0).sum()),
                     left_peer=int(points[:,0].sum()),left_local=int(points[:,1].sum()))
        check(sum(row[0] for row in rows)==int(values.sum()))
        report[tag]=rows,numbers
    return report


def panel(fn,law,words,case,model,table,tariff,pinned,clock):
    start=t.start()
    calibration,_=s.initialize(fn,law,words,case,model)
    check(calibration==pinned["admit"])
    totals={tag:Counter() for tag in TAGS}
    rows={tag:[] for tag in TAGS}
    digest=sha256()
    generated=0
    elapsed=dict(rebuild=Counter(),paired=Counter())
    mixed=np.zeros(12,dtype=np.int64)
    for i in range(d.BATCHES):
        now=t.start()
        batch,_=s.decide(fn,law,words,case,model,table,i)
        check(batch.checksum==pinned["batches"][i])
        mixed+=np.bincount(batch.trial.path,minlength=12)
        elapsed["rebuild"].update(t.elapsed(now))
        now=t.start()
        random=d.source(words,case,False,i,d.SUFFIX)
        ids,stops,gains,part=continue_pair(fn,law[0],batch,tariff,random)
        digest.update(part)
        generated+=len(ids)
        results=assign(batch.paths,ids,stops,gains)
        for tag in TAGS:
            periods,numbers=results[tag]
            check(numbers["changed"]==batch.summary[str(tag)]["changed"])
            rows[tag].extend(periods)
            totals[tag].update(numbers)
        elapsed["paired"].update(t.elapsed(now))
        if i%16==15:
            print(case,i+1,file=sys.stderr,flush=True)
    check(mixed.tolist()==pinned["path_counts"])
    check(generated==pinned["totals"]["union"]["changed"])
    scenarios={}
    for line in (*TAGS,"adaptive"):
        use=calibration["tag"] if line=="adaptive" else line
        numbers=totals[use]
        counts=pinned["totals"][str(use)]
        check(numbers["changed"]==counts["changed"])
        cases=audit.summary(rows[use],use,counts,line=="adaptive",clock)
        scenarios[str(line)]=dict(periods=cases,up=numbers["up"],down=numbers["down"],
            zero=d.FUTURE*64*48-numbers["up"]-numbers["down"],
            triggers=[numbers["triggered_peer"],numbers["triggered_local"]],
            opportunities=[numbers["left_peer"],numbers["left_local"]])
    elapsed["total"]=t.elapsed(start)
    return dict(cases=scenarios,suffix_items=generated*old.SLOTS,digest=digest.hexdigest()),elapsed


def run(path,packet):
    stamp=t.start()
    words,digest=d.entropy()
    lock=(HERE/"selection.json").read_bytes()
    timing=(HERE/"select_runtime.json").read_bytes()
    selection=json.loads(lock)
    clock=json.loads(timing)["panel"]
    check(selection["files"]==s.identity() and selection["numpy"]==np.__version__)
    check(digest==selection["entropy"] and old.SLOTS==479)
    law=d.law()
    table=d.d.frozen(path)
    tariff=tariffs(table[2])
    results={}
    with s.live.compiled() as (dll,meta),d.g.library() as (fn,cc):
        s.generator(cc)
        check(meta==selection["compiler"] and cc==selection["generator"])
        model=s.live.old.install(dll,packet)
        times=dict(setup=t.elapsed(stamp),panels={})
        for case in d.CASES:
            results[case],times["panels"][case]=panel(fn,law,words,case,model,table,tariff,
                                                      selection["panels"][case],clock[case])
    check(s.identity()==selection["files"] and d.entropy()[1]==digest)
    check((HERE/"selection.json").read_bytes()==lock and (HERE/"select_runtime.json").read_bytes()==timing)
    times["total"]=t.elapsed(stamp)
    return dict(selection=sha256(lock).hexdigest(),clock=sha256(timing).hexdigest(),entropy=digest,panels=results),times


if __name__=="__main__":
    report,times=run(Path(sys.argv[2]),Path(sys.argv[3]).read_bytes())
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(times,indent=2,sort_keys=True),file=out)
    print(json.dumps(report,indent=2,sort_keys=True))
