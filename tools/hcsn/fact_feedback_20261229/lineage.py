"""Four feedback rounds. No changed answers or English questions in proposal or gate."""
import sys,json,tempfile
from pathlib import Path
from time import perf_counter as now
from ..multihop_20261229.facts import records,questions,tables,check
from ..multihop_20261229.physical import Resident
from ..multihop_20261229.native import Writer
from .source import bind,EMPTY,support,first_unanswered,choose
from .write import append,restore,existing

ROOT=Path(__file__).resolve().parents[3]/'research'
INPUT='CF-3k-v2'


def initial(kit,source,writer):
    rows=records(source,INPUT)
    keys,base,edits=tables(rows)
    db={**base,**edits}
    x=questions(rows)
    del rows
    m=Resident(kit)
    m.configure(keys)
    m.overwrite(range(len(keys)),[db[k] for k in keys],writer)
    ref=json.loads((ROOT/'hcsn_multihop_20261229'/f'{INPUT}.json').read_text())
    check(m.digest()==ref['edited_sha256'],'prior checkpoint')
    return m,keys,db,x


def gate(x,y,z,valid,unchanged):
    check(len(x)==len(y)==len(z),'gate coverage')
    keep=[j for j,(q,a) in enumerate(zip(x,y)) if len(q[1])==len(a)]
    same=sum(y[j]==z[j] for j in keep)
    return dict(retention_count=len(keep),retained=same,invalid_rejected=valid,old_bytes_equal=unchanged,
                passed=unchanged and valid==len(EMPTY) and same==len(keep))


def measure(m,x):
    start=now()
    y,h=m.evaluate(x)
    return y,dict(n=len(y),seconds=now()-start,paths=bind(y),physical=h)


def evolve(kit,source,writer):
    start=now()
    m,keys,db,x=initial(kit,source,writer)
    extra,amb,reference=support(source,x)
    protected=[q for q in x if q[0]%10 in {4,5}]
    parent=m.digest()
    baseline,pre=measure(m,protected+EMPTY)
    check(not any(baseline[-len(EMPTY):]),'invalid parent')
    before=baseline[:-len(EMPTY)]
    series=[]
    setup=now()-start
    for gen in range(4):
        t=now()
        group=[q for q in x if q[0]%10==gen]
        out,events=measure(m,group)
        misses=first_unanswered(group,out)
        pairs,meta=choose(misses,db,extra,amb)
        old=existing(m)
        base=m.digest()
        w=now()
        log,cost=append(m,pairs,writer)
        written=now()-w
        candidate=m.digest()
        proposed,checked=measure(m,protected+EMPTY)
        accepted=gate(protected,before,proposed[:-len(EMPTY)],sum(not r for r in proposed[-len(EMPTY):]),
                      existing_at(m,len(keys))==old)
        u=now()
        restore(m,log)
        check(m.digest()==base,'inverse')
        undo_time=now()-u
        v=now()
        if accepted['passed'] and pairs:
            append(m,pairs,writer)
            check(m.digest()==candidate,'replay')
            db.update(pairs)
            keys.extend(pairs)
            before=proposed[:-len(EMPTY)]
        else:
            pairs={}
        active=m.digest()
        rebuild=now()-v
        series.append(dict(generation=gen+1,group=gen,prior=base,proposed=candidate,checkpoint=active,
                 feedback=events,support=meta,write=cost,inserted=len(pairs),active=len(db),
                 insert_sha256=bind(sorted(pairs.items())),gate=accepted,protected=checked,
                 inverse_verified=True,seconds=dict(append=written,restore_with_verify=undo_time,
                 reapply_with_verify=rebuild,total=now()-t)))
        print('generation',gen+1,'inserted',len(pairs),'active',len(db),file=sys.stderr,flush=True)
    seals=[(s['checkpoint'],s['insert_sha256']) for s in series]
    del m
    fresh=Resident(kit)
    fresh.configure(keys)
    fresh.overwrite(range(len(keys)),[db[k] for k in keys],writer)
    check(fresh.digest()==active,'fresh build')
    return dict(source=reference,native=writer.report,start=parent,controlled_read=pre,rounds=series,
                seal=bind(seals),final=active,recompile=True,seconds_setup=setup,total_seconds=now()-start)


def existing_at(m,n):
    count=m.output_columns
    try:
        m.output_columns=n
        return existing(m)
    finally:
        m.output_columns=count


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        print(json.dumps(evolve(Path(sys.argv[1]),Path(sys.argv[2]),Writer(tmp)),indent=2))
