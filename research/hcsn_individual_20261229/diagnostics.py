"""Post-commit checks. Full execution is observable here only, never by a decision run."""
from collections import Counter
from hashlib import sha256
from bank import MISSING,SUCCESS,FAIL,column,choice,label,table
from sequential import aggregate,Task,contrast


def diagnostics(inc,dynamic,frozen,full):
    saved = dynamic.initial
    online = previous = observed = all_rows = saved
    counts = [Counter() for _ in range(12)]
    effects = Counter()
    full_replay = []
    for i,(task,all_task) in enumerate(zip(dynamic.rows,full.rows,strict=True)):
        assert task.actions==all_task.actions[:len(task.actions)]
        assert task.operations==all_task.operations[:len(task.operations)] or (
            task.operations[-1][1]==MISSING and
            task.operations[:-1]==all_task.operations[:len(task.operations)-1])
        done = dict(task.operations)
        n = 1
        for k,actual in all_task.operations:
            # all_rows includes only completed earlier tasks in the separate diagnostic.
            code,exact = inc.query(all_rows,k)
            assert actual in (SUCCESS,FAIL)
            if n==k//4+1 and code==1:
                n+=1
            bucket = counts[k]
            category = 'upstream' if k not in done else 'withheld' if done[k]==MISSING else 'entered'
            for partition in ('full',category):
                bucket[partition]+=1
                bucket[partition+'_wins']+=int(actual==SUCCESS)
            if k not in done:
                continue
            before,col = inc.query(online,k)
            naive,ncol = inc.query(observed,k)
            prior,pcol = inc.query(previous,k)
            readonly = choice(column(saved,k))
            assert task.queries[k]==(before,col[:4])
            assert (before==1)==(done[k]!=MISSING)==(naive==1)
            assert col[1:3]==ncol[1:3] and ncol[3]==0
            assert (done[k]==MISSING or done[k]==actual)
            for name,ok in (
                ('queries',True),('previous_task_changed_weights',pcol[4:]!=col[4:]),
                ('previous_task_changed_status',prior!=before),
                ('previous_task_changed_admission',(prior==1)!=(before==1)),
                ('different_weights_vs_readonly',col[4:]!=column(saved,k)[4:]),
                ('different_admission_vs_readonly',(before==1)!=(readonly==1)),
                ('different_status_ignore_missing',before!=naive),
                ('different_admission_ignore_missing',(before==1)!=(naive==1)),
                ('different_status_with_complete_past',before!=code),
                ('different_admission_with_complete_past',(before==1)!=(code==1))):
                effects[name]+=int(ok)
                bucket[name]+=int(ok)
        full_replay.append(Task(all_task.actions[:n]))
        previous = online
        online = inc.commit(online,task.operations)
        observed = inc.commit(observed,[(k,op) for k,op in task.operations if op!=MISSING])
        all_rows = inc.commit(all_rows,all_task.operations)
        for k,op in task.operations:
            was = choice(column(previous,k))
            now = choice(column(online,k))
            effects['column_admission_changes_on_commit']+=int((was==1)!=(now==1))
            effects['column_status_changes_on_commit']+=int(was!=now)
            effects['missing_writes']+=int(op==MISSING)
            effects['actual_feedback_writes']+=int(op!=MISSING)
    assert online==dynamic.state
    assert effects['queries']==dynamic.control['individual_reads']
    assert all_rows!=saved
    for key,bucket in enumerate(counts):
        assert bucket['full']==sum(bucket[x] for x in ('upstream','withheld','entered'))
        assert bucket['full_wins']==sum(bucket[x+'_wins'] for x in ('upstream','withheld','entered'))
        d,s,f,u = (a-b for a,b in zip(column(online,key)[:4],column(saved,key)[:4]))
        assert d==bucket['entered']+bucket['withheld'] and s==bucket['entered_wins']
        assert f==bucket['entered']-s and u==bucket['withheld']
    totals = sum(counts,Counter())
    phase = {}
    for k in range(3):
        amount = sum(counts[4*k:4*k+4],Counter())
        phase['BCD'[k]] = {name:[amount[name+'_wins'],amount[name]]
                           for name in ('full','entered','withheld','upstream')}
    return dict(effects=dict(effects),by_condition={label(k):dict(row) for k,row in enumerate(counts)},
                evaluation_successes_and_totals=phase,complete_past_diagnostic=aggregate(full_replay),
                complete_past_vs_dynamic=contrast(full_replay,dynamic.rows),
                observed_only_final_sha256=sha256(observed).hexdigest(),
                complete_history_final_sha256=sha256(all_rows).hexdigest())
