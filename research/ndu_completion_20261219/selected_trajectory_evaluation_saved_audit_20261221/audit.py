"""One saved-data audit only: no generated samples, original scorer or model."""
import argparse
import datetime
from pathlib import Path
import sys
import time
import traceback
import numpy as np
from audit_common import (BASELINES,METRICS,N,PLAN,POLICIES,SEEDS,Checks,arrays,dump,identity,modes,read,require)
from audit_gate import HERE,PUB,FREEZE,bind
from audit_math import actual,law
from audit_paths import traces
from audit_tables import retained,tables


def options():
    p=argparse.ArgumentParser(__doc__)
    for name in ('evaluation-source','export','score','baselines','baseline-receipt','targets',
                 'training','training-terminal','h-terminals','output'):
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--freeze-sha256',required=True);p.add_argument('--publication',required=True)
    a=p.parse_args()
    for name in ('evaluation_source','export','score','baselines','baseline_receipt','targets',
                 'training','training_terminal','h_terminals','output'):
        require(getattr(a,name).is_absolute(),'Absolute audit path required')
    require(len(a.publication)==40 and all(c in '0123456789abcdef' for c in a.publication),'Exact audit publication')
    protected=(HERE,a.evaluation_source,a.export,a.score,a.baselines,a.training,a.targets.parent,a.h_terminals.parent)
    require(all(not a.output.resolve().is_relative_to(v.resolve()) and not v.resolve().is_relative_to(a.output.resolve())
                for v in protected),'Audit output overlaps immutable data')
    a.output.mkdir(parents=True,exist_ok=False)
    return a


def target_data(args,export):
    observed=arrays(args.export/'export/input_ids.npz')
    require(set(observed)=={'id'},'Export ID fields')
    data=arrays(args.targets)
    require(set(data)=={'id','label','target'} and data['id'].dtype==data['label'].dtype==np.int64
            and data['id'].shape==data['label'].shape==(N,) and data['target'].dtype==np.float32
            and data['target'].shape==(N,64) and np.isfinite(data['target']).all()
            and ((data['target']>=0)&(data['target']<=1)).all()
            and np.isin(data['label'],range(10)).all() and len(np.unique(data['id']))==N
            and ((data['id']>=0)&(data['id']<1797)).all()
            and observed['id'].dtype==np.int64 and np.array_equal(observed['id'],data['id']), 'Target/ID contract')
    expected=[f'{s}_{p}' for s in SEEDS for p in POLICIES]
    require(export['completed']==expected and set(export['policies'])==set(expected)
            and export['targets_opened'] is False and export['test_or_external_opened'] is False
            and export['training_artifacts_unchanged'] is True,'Original target-blind export inventory')
    return data['id'],data['label'],data['target'].astype(np.float64)


def new_policy(args,bound,seed,policy,ids,labels,target,checks,record):
    key=f'{seed}_{policy}';folder=args.export/'export'/key
    info=bound['export']['result']['policies'][key]
    require(info==read(folder/'RESULT.json') and info['seed']==seed and info['policy']==policy
            and info['static'] is False and info['actual_paths']==N and len(info['law_batches'])==6,'Policy metadata')
    expected={m:{k:[] for k in (*METRICS,'route_probability')} for m in ('stochastic','greedy')}
    trace_law={k:[] for k in ('p0','pt','pit','a0','at','ai','image0','image_i','image_ti')}
    for batch,start in zip(info['law_batches'],range(0,N,64),strict=True):
        rows=min(64,N-start);name=f'law_{start:04d}.npz'
        require(batch==dict(file=name,offset=start,rows=rows,identity=bound['export']['members'][key+'/'+name]),'Law batch identity/order')
        record['active']=dict(seed=seed,policy=policy,stage='law',offset=start)
        packed=arrays(folder/name)
        result=law(packed,target[start:start+rows],labels[start:start+rows],ids[start:start+rows],checks,f'{key}/{start}')
        for mode,values in result.items():
            for metric,value in values.items():
                expected[mode][metric].append(value)
        for name in trace_law:
            trace_law[name].append(packed[name])
        record['law_batches']+=1
    expected={m:{k:np.concatenate(v) for k,v in values.items()} for m,values in expected.items()}
    trace_law={k:np.concatenate(v) for k,v in trace_law.items()}
    samples=arrays(folder/'samples.npz');record['active']=dict(seed=seed,policy=policy,stage='actual')
    expected['actual']=actual(samples,target,labels,ids)
    ledger=traces(folder/'paths.jsonl.gz',samples,trace_law,info,seed,policy,checks)
    record['path_ledgers'][key]=ledger;record['actual_paths']+=ledger['paths']
    saved={}
    for mode,computed in expected.items():
        values=retained(args.score/'score/per_input'/f'{key}_{mode}.npz',ids,labels)
        for metric in (*METRICS,'route_probability'):
            checks.numeric(f'{key}/{mode}/{metric}/independent',computed[metric],values[metric],metric)
        saved[(seed,policy,mode)]=values
        record['new_groups']+=1
    return saved


def main():
    args=options();started=time.monotonic();code=1;checks=None
    record=dict(schema='hepta.selected-evaluation-saved-audit.result.v1',publication=args.publication,
        source_freeze_sha256=args.freeze_sha256,plan=PLAN,passed=False,law_batches=0,actual_paths=0,new_groups=0,
        retained_groups=0,path_ledgers={},targets_opened=False,model_rerun=False,original_scorer_imported=False,
        generated_samples=0,optimizer_updates=0,sampler_or_rng_transition_executed=False,
        author_also_wrote_original_joint_scorer=True,numerical_implementation_is_separate=True,
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    try:
        record['identity_before']=bound=bind(args)
        dump(args.output/'START.json',record)
        record['targets_opened']=True
        ids,labels,target=target_data(args,bound['export']['result'])
        score=bound['score']['result']
        require(score['completed']==bound['export']['result']['completed'] and score['per_input_groups']==27
                and score['law_batches_scored']==54 and score['actual_paths_scored']==3231
                and score['target_gate_preceded_by_complete_export'] is True and score['input_ids']==ids.tolist()
                and score['model_executed'] is False and score['training_performed'] is False, 'Original score scope')
        groups={}
        with (args.output/'checks.jsonl').open('x') as journal:
            checks=Checks(args.output,journal)
            for seed in SEEDS:
                for policy in POLICIES:
                    groups.update(new_policy(args,bound,seed,policy,ids,labels,target,checks,record))
            for seed in SEEDS:
                for policy in BASELINES:
                    for mode in modes(policy):
                        groups[(seed,policy,mode)]=retained(args.baselines/'per_input'/f'{seed}_{policy}_{mode}.npz',ids,labels)
                        record['retained_groups']+=1
            record['tables']=tables(args.score/'score',groups,ids,labels,bound['export']['result']['training_gate'],
                                     bound['training']['result'],checks)
            checks.condition('complete_fixed_inventory',record['law_batches']==54 and record['actual_paths']==3231
                             and record['new_groups']==27 and record['retained_groups']==48)
        code=0
    except BaseException:
        record['failure']=traceback.format_exc()
        print(record['failure'],file=sys.stderr,flush=True)
    try:
        record['identity_after']=bind(args)
        require(record['identity_before']==record['identity_after'],'Source or saved input changed')
    except BaseException:
        code=1;record['identity_failure']=traceback.format_exc()
    record.update(passed=code==0,exit_code=code,checks=0 if checks is None else checks.count,
        maximum_numeric_error={} if checks is None else checks.maximum,elapsed_seconds=time.monotonic()-started,
        validation_previously_used=True,new_holdout=False,bootstrap_or_selection=False,
        actual_os_exit_requires_external_wait=True,ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump(args.output/'AUDIT.json',record)
    files={p.relative_to(args.output).as_posix():identity(p) for p in sorted(args.output.rglob('*')) if p.is_file()}
    dump(args.output/'MANIFEST.json',files)
    print('selected saved-score audit exit '+str(code),flush=True)
    return code


if __name__=='__main__':
    raise SystemExit(main())
