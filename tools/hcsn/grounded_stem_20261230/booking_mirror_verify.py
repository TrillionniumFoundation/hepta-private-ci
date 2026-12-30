"""Independent oracle for every joint state and refusal. No imports from either recovery worker."""
from copy import deepcopy
import json
from pathlib import Path
import sys

PIN='650906b175f1e3d5c3803bac0a2c1f8111957dc9e4dc53dcc3decd81f6432de3'
CELLS='bad981d019a287edafc39f2cd4307900d344809942a89b032293301458ec01ec'
FAULT={'missing-record':'witness gap','missing-witness':'witness gap',
       'different-image':'foreign witness','different-batch':'foreign witness',
       'missing-active-file':'missing active workbook','revived-file':'orphan file',
       'changed-last-link':'foreign witness'}


def check(x,msg):
    if not x:
        raise ValueError(msg)


def wire(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)


def origin(ops,office):
    a=sorted(['drafts.ods','intent.json','ready.json'])
    b=sorted(a+['active.json'])
    c=sorted((set(b)-{'drafts.ods'})|{'removing.json'})
    expected=[]
    def append(k,op,status,x,y,phase,returncode,calls,reads,publications,deletions):
        expected.append(dict(worker=k,case='origin',op=op,exit=returncode,result=status,before=x,after=y,
                             unchanged=False,same_book=True if k==2 else None,office_calls=calls,
                             publications=publications,deletions=deletions,reads=reads,
                             phase=phase,workbook=k!=6,expected_cells=CELLS,observed_cells=CELLS))
    save=ops[0]['office_calls']
    check(type(save) is int and save==2,'staging attempts')
    append(1,'published','published',[],a,'ready.json',-9,save,1,1,0)
    check(len(ops)==3,'origin count')
    cold=ops[1]['office_calls']
    check(type(cold) is int and cold in (1,2,3),'cold attempts')
    append(2,'recover','adopted_existing',a,b,'active.json',0,cold,2,0,0)
    append(6,'withdraw','removed',b,c,'removing.json',-9,0,1,0,1)
    check(wire(ops)==wire(expected),'origin transitions')
    check(len(office)==save+cold,'office audit count')
    for i,entry in enumerate(office):
        kind='ods:calc8' if not i else 'reopen-ods'
        check(set(entry)=={'kind','returncode','regular'} and entry['kind']==kind and
              type(entry['returncode']) is int and type(entry['regular']) is bool,'audit shape')
        ok=entry['returncode']==0 and entry['regular']
        check(ok==(i in {0,save-1,save+cold-1}),'conversion result')
    return save+cold


def validate(x):
    check(wire({k:v for k,v in x.items() if k not in ('origins','steps','office')})==
          wire(dict(schema='booking.mirror.fixture.v1',baseline=PIN,synthetic=True,delivery=False,workers=32)),
          'run binding')
    calls=origin(x['origins'],x['office'])
    records=[]
    def op(code,name,before,after,status,removed=0):
        records.append(dict(trial=code,op=name,unchanged=[i==j for i,j in zip(before,after,strict=True)],
                            before=before,after=after,result=status,workbook=after[0]==0,deleted=removed,
                            publishes=0,office=0))
    op('origin','initialize',[0,-1],[0,0],'initialized')
    op('origin','recover',[0,0],[0,0],'active')
    op('origin','fence',[0,0],[0,1],'withdrawal_requested')
    op('origin','recover',[1,1],[2,2],'withdrawn')
    for first in range(3):
        for second in range(3):
            tag=f'grid{first}{second}'
            closed=bool(first or second)
            end=[2,2] if closed else [0,0]
            status='withdrawn' if closed else 'active'
            op(tag,'recover',[first,second],end,status,int(first==0 and closed))
            op(tag,'recover',end,end,status)
    for tag,why in FAULT.items():
        records.append(dict(trial=tag,op='recover',unchanged=[True,True],result='halt',reason=why))
    check(wire(x['steps'])==wire(records),'witness, refusal, idempotence or denominator')
    return dict(workers=32,origin_calc_calls=calls,grid=9,converged_withdrawn=8,
                single_store_rollback_from_closed=4,stable_repeats=9,old_workbook_deletions=2,
                complete_rollback_visible=False,complete_rollback_result='active',
                faults_untouched=list(FAULT))


def main(path):
    def pairs(entries):
        d=dict(entries)
        check(len(entries)==len(d),'duplicate field')
        return d
    x=json.loads(path.read_bytes(),object_pairs_hook=pairs)
    checks=validate(x)
    tests=[('lost_origin',-1,'exit',0),('truncated',None,None,None),
           ('hide_full_rollback',4,'result','withdrawn'),('repeat_mutation',5,'unchanged',[False,True]),
           ('lost_primary_rollback',8,'after',[0,2]),('extra_publish',9,'publishes',1),
           ('witness_not_repaired',16,'after',[2,0]),('deleted_twice',17,'deleted',1),
           ('wrong_source',19,'before',[0,0]),('fault_side_effect',22,'unchanged',[True,False]),
           ('different_batch',25,'result','active')]
    caught=[]
    for label,i,key,value in tests:
        y=deepcopy(x)
        if i is None:
            y['steps'].pop()
        elif i==-1:
            y['origins'][2][key]=value
        else:
            y['steps'][i][key]=value
        try:
            validate(y)
        except ValueError:
            caught.append(label)
        else:
            raise ValueError('accepted mutation '+label)
    print(wire(dict(checks,tampering_rejected=caught)))


if __name__=='__main__':
    main(Path(sys.argv[1]))
