"""Deterministic state oracle, independent of the worker and Calc."""
from copy import deepcopy
import json
from pathlib import Path
import sys

BASE='c7cf599940fc49a034257394c695ede72822876586e5a0eb6170fa0289f964ee'
CELLS='bad981d019a287edafc39f2cd4307900d344809942a89b032293301458ec01ec'
NAMES={'I':'intent.json','B':'drafts.ods','R':'ready.json','A':'active.json',
       'X':'aborted.json','D':'removing.json','C':'withdrawn.json','P':'unpublished.ods',
       'T':'active.writing'}
FAULTS=[
    ('changed-bytes','IRBA','workbook bytes'),
    ('lost-workbook','IRA','missing active workbook'),
    ('lost-intent','RBA','marker gap'),
    ('changed-receipt','IRBA','marker contents'),
    ('changed-binding','IRBA','marker contents'),
    ('missing-published','IR','ambiguous publication'),
    ('two-copies','IRBP','ambiguous publication'),
    ('staged-only','IRP','staged only'),
    ('revived','IRADCB','orphan file'),
    ('broken-tombstone','IRADC','marker contents'),
    ('wrong-cells','IRB','workbook cells'),
    ('unfinished-temp','IRBAT','unexpected files')]


def check(ok,message):
    if not ok:
        raise ValueError(message)


def pack(x):
    return json.dumps(x,separators=(',',':'),sort_keys=True,allow_nan=False)


def entries(spec):
    return sorted(NAMES[key] for key in spec)


def oracle():
    plan=[]
    def step(case,op,result,before,after,phase,*,calls=0,read=0,publish=0,unlink=0,kill=False,error=None):
        x=dict(worker=len(plan)+1,case=case,op=op,result=result,before=entries(before),after=entries(after),
               exit=73 if error else -9 if kill else 0,unchanged=before==after,
               same_book=True if 'B' in before and 'B' in after else None)
        if error:
            x['reason']=error
        else:
            x.update(workbook='B' in after,phase=NAMES[phase],publications=publish,deletions=unlink,
                     office_calls=calls,reads=read,expected_cells=CELLS,observed_cells=CELLS if read else None)
        plan.append(x)
    step('intent','prepared','prepared','','I','I',kill=True)
    step('intent','recover','aborted_no_write','I','IX','X')
    step('intent','replay','aborted','IX','IX','X')
    step('intent','recover','aborted','IX','IX','X')
    step('main','published','published','','IRB','R',calls=2,read=1,publish=1,kill=True)
    step('main','recover','adopted_existing','IRB','IRBA','A',calls=1,read=2)
    step('main','replay','already_active','IRBA','IRBA','A',read=1)
    step('main','recover','active','IRBA','IRBA','A',read=1)
    step('main','withdraw','removed','IRBA','IRAD','D',read=1,unlink=1,kill=True)
    step('main','recover','finished_withdrawal','IRAD','IRADC','C')
    step('main','replay','revoked','IRADC','IRADC','C')
    step('main','withdraw','already_withdrawn','IRADC','IRADC','C')
    step('main','recover','withdrawn','IRADC','IRADC','C')
    step('before-delete','recover','finished_withdrawal','IRBAD','IRADC','C',read=1,unlink=1)
    step('before-delete','replay','revoked','IRADC','IRADC','C')
    for name,files,reason in FAULTS:
        step(name,'recover','rejected',files,files,None,error=reason)
    step('copy-active','recover','active','IRBA','IRBA','A',read=1)
    step('copy-active','replay','already_active','IRBA','IRBA','A',read=1)
    return dict(schema='booking.recovery.fixture.v1',baseline=BASE,synthetic=True,delivery=False,
                workers=len(plan),events=plan)


def validate(data):
    reference=oracle()
    cold=data['events'][5]['office_calls']
    check(type(cold) is int and 1<=cold<=3,'cold reopen count')
    reference['events'][5]['office_calls']=cold
    check(pack(data)==pack(reference),'state, observation, operation or denominator')
    seq=data['events']
    main=[x for x in seq if x['case']=='main']
    return dict(cold_retries=cold-1,workers=data['workers'],killed=[x['result'] for x in seq if x['exit']==-9],
                preserved_faults=[x['case'] for x in seq if x['exit']==73 and x['unchanged']],
                main_publications=sum(x['publications'] for x in main),
                main_deletions=sum(x['deletions'] for x in main),
                main_office_calls=sum(x['office_calls'] for x in main),
                main_after_replay=main[-1]['result'],synthetic_rows=4,
                old_snapshot_seen_as_active=seq[-2]['result']=='active',
                complete_rollback_detected=False)


def main(path):
    def pairs(entries):
        obj=dict(entries)
        check(len(obj)==len(entries),'duplicate key')
        return obj
    data=json.loads(path.read_bytes(),object_pairs_hook=pairs)
    report=validate(data)
    mutations=[]
    for name in ['truncated','signal','extra_save','new_workbook','missing_read','ignored_loss',
                 'cell_content','premature_ack','partial_delete','wrong_epoch','claim_rollback']:
        bad=deepcopy(data)
        trace=bad['events']
        if name=='truncated':trace.pop()
        if name=='signal':trace[0]['exit']=0
        if name=='extra_save':trace[6]['publications']=1
        if name=='new_workbook':trace[5]['same_book']=False
        if name=='missing_read':trace[5]['reads']=1
        if name=='ignored_loss':trace[16]['result']='nothing'
        if name=='cell_content':trace[5]['observed_cells']=''
        if name=='premature_ack':trace[4]['after'].append('active.json')
        if name=='partial_delete':trace[8]['after'].append('drafts.ods')
        if name=='wrong_epoch':trace[7]['phase']='aborted.json'
        if name=='claim_rollback':trace[-2]['result']='rejected'
        try:
            validate(bad)
        except ValueError:
            mutations.append(name)
        else:
            raise ValueError('accepted mutation '+name)
    print(pack(dict(report,trace_mutations_rejected=mutations)))


if __name__=='__main__':
    main(Path(sys.argv[1]))
