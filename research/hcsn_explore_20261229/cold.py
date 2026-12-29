"""Post-hoc empty-history ablation. No primary outcomes loaded."""
from collections import Counter
from hashlib import sha256
from tempfile import TemporaryDirectory
from pathlib import Path
import argparse
import json
import sys
from verify import HERE,SOURCES,HIA,FIELD,CASES,BANK,PROTOCOL,Quota

PINS = {
    'PROTOCOL_ZH.md':PROTOCOL,
    'COLD_PROTOCOL_ZH.md':'debf37ef7ccf02b1e35e836e646c15ac0cc59c57a4abd5693f65419fd6630f92',
    'verify.py':'88b28a99f564e15b6b1c81fbedb140cfed54bb932c182629d83f6c64fd1a8c6a',
    'policy.py':'45f1789c4a87e34f8ada74e51813878daa5a92339ccf93a4d7b762788bb7521e',
    'quota.py':'c239a642865cdbde4685d11fa78b9352a7795d9aa888b0884c99cc27a5fc4f7a',
    'quota.hepta':'6b73010a9d1c327eac9106131a52f805ac6bcee814a94a889d956a5582158998',
}


def causal(inc,run,held):
    from bank import EMPTY,choice,column,label,MISSING,SUCCESS,FAIL
    assert run.learn and run.start==EMPTY
    state = EMPTY
    open_now = {}
    previously_opened = set()
    detail = Counter()
    rows = [Counter() for _ in range(12)]
    kind = {}
    def record(k,event):
        detail[event]+=1
        rows[k][event]+=1
    for phase,trace in [('adapt',run.rows),('held',held.rows)]:
        for task in trace:
            for k,op in task.operations:
                code,mode = task.queries[k]
                assert code==choice(column(state,k))
                assert (k in open_now)==(code==1)
                if mode=='ordinary':
                    assert op!=MISSING
                    record(k,phase+'_'+kind[k]+'_calls')
                    record(k,phase+'_'+kind[k]+'_hits') if op==SUCCESS else None
                    if open_now[k]==0:
                        record(k,'openings_used')
                    open_now[k]+=1
            if phase=='held':
                continue
            updates = task.operations if run.name=='cautious_probe' else [
                        (k,op) for k,op in task.operations if op!=MISSING]
            after = inc.commit(state,updates)
            for k,op in updates:
                code,mode = task.queries[k]
                new = choice(column(after,k))
                if code!=1 and new==1:
                    assert mode=='probe' and op==SUCCESS
                    if k in previously_opened:
                        group = 'reopened'
                    elif code==-3:
                        group = 'first_evidence'
                    elif code==0 and column(state,k)[2]>0:
                        group = 'prior_failure'
                    else:
                        group = 'uncertain'
                    record(k,group+'_openings')
                    open_now[k]=0
                    kind[k]=group
                    previously_opened.add(k)
                if code==1 and new!=1:
                    assert mode=='ordinary' and op==FAIL
                    record(k,'closed')
                    del open_now[k]
            state = after
        assert state==run.decision_bank()==held.start
    assert sum(v for k,v in detail.items() if k.endswith('_openings'))==run.describe()['activity'].get('opening',0)
    return dict(aggregate=dict(detail),by_cell={label(k):dict(v) for k,v in enumerate(rows)})


def assess(repo,src,patch,tmp):
    for base,pins in ((HERE,PINS),(repo,SOURCES)):
        for name,pin in pins.items():
            assert sha256((base/name).read_bytes()).hexdigest()==pin
    sys.path[1:1] = [str(repo/x) for x in (HIA,FIELD,CASES,BANK)]
    import native,field_check,workers,ledger,bank,sequential
    for mod,name in ((bank,BANK),(sequential,BANK),(native,HIA),(field_check,FIELD),(workers,CASES),(ledger,CASES)):
        assert Path(mod.__file__).resolve()==repo/name/(mod.__name__+'.py')
    from sequential import Run,aggregate,prefix,contrast
    from policy import cohorts,Policy,POLICIES,MAIN,diagnostic,digest
    inc = bank.Increment(tmp,native.WEIGHTS)
    guard = native.Offline(tmp)
    quota = Quota(tmp)
    w = workers.Workers(field_check,repo,patch)
    catalog,streams,judge = ledger.data(src,field_check.tokens)
    (_,adapt,terminal),split = cohorts(w,streams)
    assert list(map(len,(adapt,terminal)))==[1545,765]
    source = dict(pins=PINS,files=SOURCES,data=ledger.PINS,weights=w.pins,
                  assembly=inc.info,control=guard.info,split=split,quota=quota.info)
    seal = digest(ledger.canonical(source))
    query = inc,guard,quota,w,catalog,streams,judge
    warm = {k:Policy(k,'adapt',seal,bank.EMPTY,len(adapt)).run(*query,adapt) for k in POLICIES}
    report = {k:v.describe() for k,v in warm.items()}
    first = digest(ledger.canonical(report))
    held = {k:Policy(k,'held',first,v.decision_bank(),0).run(*query,terminal) for k,v in warm.items()}
    transfer = {k:v.describe() for k,v in held.items()}
    second = digest(ledger.canonical([first,transfer]))
    # After sealing the task trajectories, real full attempts will be acquired independently.
    controls = {}
    combined = {k:aggregate(warm[k].rows+held[k].rows) for k in POLICIES}
    fixed = {}
    for phase,items,runs in [('adapt',adapt,warm),('held',terminal,held)]:
        all_run = Run('full',bank.EMPTY,second+phase).execute(inc,guard,w,catalog,streams,judge,items)
        fixed[phase] = {'ABCD'[:i]:prefix(all_run.rows,i) for i in range(1,5)}
        alternatives = {k:v.rows for k,v in runs.items() if k!=MAIN}
        contrasts = {k:contrast(runs[MAIN].rows,v) for k,v in {**alternatives,**fixed[phase]}.items()}
        controls[phase] = dict(full=all_run.describe(),comparisons=contrasts,
                               fixed={k:aggregate(v) for k,v in fixed[phase].items()},
                               missing=diagnostic(runs[MAIN],all_run))
        assert contrasts['A']==contrasts['fixed']
    for k in fixed['adapt']:
        combined[k]=aggregate(fixed['adapt'][k]+fixed['held'][k])
    details = {k:causal(inc,v,held[k]) for k,v in warm.items() if v.learn}
    assert report=={k:v.describe() for k,v in warm.items()}
    assert transfer=={k:v.describe() for k,v in held.items()}
    return dict(source=source,adapt=report,held=transfer,freeze_adapt=first,freeze_held=second,
                controls=controls,combined=combined,attribution=details,
                end_matrices={k:bank.table(v.decision_bank()) for k,v in warm.items() if v.learn},
                physical=w.stats)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('repo',type=Path)
    p.add_argument('banking_data',type=Path)
    p.add_argument('patch',type=Path)
    p.add_argument('--emit',type=Path)
    a = p.parse_args()
    with TemporaryDirectory(dir=HERE) as tmp:
        result = assess(a.repo.resolve(),a.banking_data,a.patch,tmp)
    data = (json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    if a.emit:
        a.emit.write_bytes(data)
    else:
        assert data==(HERE/'cold.json').read_bytes()
    print(sha256(data).hexdigest())


if __name__=='__main__':
    main()
