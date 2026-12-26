"""Continue frozen decisions on the same teacher stream, including both decision signs."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import select as prior
from . import audit

d=prior.d
np,t,fit,b,g,check=d.np,d.t,d.fit,d.b,d.g,d.check
HERE=d.HERE
SLOTS=479


def tariffs(values):
    _,response,(earlier,_,_)=fit.r.sources()
    with fit.g.a.library() as (solver,cc), b.c.library() as (dll,old):
        check(cc==response["compiler"] and old==earlier["compiler"])
        table,profile,_=b.prepare(dll,solver,earlier)
        check(profile==response["profiles"])
    margins=np.asarray(b.a.MARGINS,dtype=np.int64)
    cost=[]
    for j,words in enumerate(table.words):
        check(np.array_equal(table.answers[j][words]*margins,values[:,j]))
        cost.append(table.prices[j][words])
    charges=np.column_stack(cost)
    check(charges.shape==(58905,7) and int(charges.min())>0)
    gains=d.m.report.lag.r.e.gain_table()
    check(gains.shape==(288,) and d.m.report.lag.r.e.UNIT==audit.UNIT)
    check(int(np.abs(gains).max())==audit.MAX_GAIN)
    rest=json.loads((HERE/"../student_teacher_tilt/constants.json").read_bytes())
    check(rest["rest"]==audit.MAX_LEFT and all(x["attained_left"]<=audit.MAX_LEFT for x in rest["arms"]))
    return table.policy,charges,gains


def first(plan,tape,ids,fees):
    n=len(ids)
    check(n>0 and tape.shape==(n,SLOTS) and fees.shape==(n,))
    check(ids.min()>=-1 and ids.max()<=6 and min(fees)>0)
    selected=np.maximum(ids,0)
    steps=plan.steps[selected[:,None],tape]
    score=steps.cumsum(axis=1,dtype=np.int64)
    margin=score+plan.cuts[selected,SLOTS:0:-1]-fees[:,None]
    flags=margin>=0
    out=np.where((ids>=0)&flags.any(axis=1),33+flags.argmax(axis=1),0)
    # Replay the original 48-device function. Pads are discarded, never scored.
    for j in range(0,n,48):
        at=np.minimum(j+np.arange(48),n-1)
        trigger,above=b.p.decisions(plan,selected[at],fees[at],tape[at])
        check(np.array_equal(above,flags[at]))
        check(np.array_equal(np.where(ids[at]>=0,trigger,0),out[at]))
    check(np.all((out==0)|((out>=512-audit.MAX_LEFT)&(out<=511))))
    return out


def tally(rows,checksum,stops,gains,suffix):
    changed=len(stops)
    check(0<=changed<=rows and stops.shape==(changed,2) and gains.shape==(changed,))
    left=np.where(stops>0,512-stops,0).astype(np.int64)
    check(np.all((0<=left)&(left<=audit.MAX_LEFT)) and np.all(np.abs(gains)<=audit.MAX_GAIN))
    result=(left[:,0]-left[:,1])*gains
    plus,minus=int((result>0).sum()),int((result<0).sum())
    values=result.tolist()
    check(all(abs(v)<=audit.B for v in values))
    nonzero=stops[stops>0]
    earliest=int(nonzero.min()) if len(nonzero) else None
    return dict(decision=checksum,changed=changed,suffix=sha256(suffix).hexdigest(),
                pair=sha256(stops.astype("<u2").tobytes()+gains.astype("<i8").tobytes()).hexdigest(),
                totals=left.sum(axis=0).tolist(),triggered=(stops>0).sum(axis=0).tolist(),
                earliest=earliest,up=plus,down=minus,unchanged=rows-plus-minus,
                total=sum(values),square=sum(x*x for x in values),max_abs=max(map(abs,values),default=0))


def evaluate(fn,law,sample,arms,expected,tariff,source):
    check(d.describe(sample.evidence,arms)==expected)
    plan,prices,margin=tariff
    ids=np.flatnonzero(arms[:,0]!=arms[:,1])
    stops=np.zeros((len(ids),2),dtype=np.int64)
    tape=b""
    if len(ids):
        draws=source.integers(0,law[0],size=(len(ids),SLOTS),dtype=np.uint64)
        tape,_=g.simulate(fn,law,sample.states[ids],sample.teachers[ids],draws)
        for j in range(2):
            picks=arms[ids,j]
            fees=prices[sample.keys[ids],np.maximum(picks,0)]
            stops[:,j]=first(plan,tape,picks,fees)
        tape=tape.tobytes()
    return tally(len(arms),expected["choices"],stops,margin[sample.states[ids]],tape)


def summarize(batches):
    check(len(batches)==d.BATCHES)
    total=sum(x["total"] for x in batches)
    second=sum(x["square"] for x in batches)
    evidence=audit.bounds(total,second,d.TOTAL)
    return dict(evidence=evidence,batches=batches,
                totals=[sum(x["totals"][k] for x in batches) for k in range(2)],
                triggered=[sum(x["triggered"][k] for x in batches) for k in range(2)],
                suffix_slots=sum(x["changed"] for x in batches)*SLOTS,
                earliest=min((x["earliest"] for x in batches if x["earliest"] is not None),default=None),
                max_abs=max(x["max_abs"] for x in batches))


def run(path):
    start=t.start()
    original=(HERE/"selection.json").read_bytes()
    locked=json.loads(original)
    check(locked["files"]==prior.identity() and locked["numpy"]==np.__version__)
    seed,stamp=d.entropy()
    check(stamp==locked["entropy"] and d.TOTAL==audit.COUNT)
    law,cuts=d.cdf()
    model=d.frozen(path)
    fees=tariffs(model[2])
    clock=dict(setup=t.elapsed(start),streams={})
    output={}
    with d.library() as fn:
        for kind in d.KINDS:
            expected=locked["records"][kind]
            check(prior.combine(expected["batches"])==expected)
            entries=[]
            times=[]
            for i,reference in enumerate(expected["batches"]):
                before=t.start()
                sample=d.observed(fn,law,cuts[kind],seed,kind,i)
                arms=d.choose(model,sample.keys,sample.peers)
                prep=t.elapsed(before)
                before=t.start()
                source=d.rng(seed,kind,i,d.SUFFIX)
                entries.append(evaluate(fn,law,sample,arms,reference,fees,source))
                times.append(dict(rebuild=prep,score=t.elapsed(before)))
                if i%32==31:
                    print(kind,i+1,file=sys.stderr,flush=True)
            output[kind]=summarize(entries)
            clock["streams"][kind]=times
    check(original==(HERE/"selection.json").read_bytes() and d.entropy()[1]==stamp)
    check(locked["files"]==prior.identity())
    clock["total"]=t.elapsed(start)
    return dict(selection=sha256(original).hexdigest(),unit=audit.UNIT,amplitude=audit.B,records=output),clock


if __name__=="__main__":
    result,clock=run(Path(sys.argv[2]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,sort_keys=True,separators=(",",":")),file=out)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
