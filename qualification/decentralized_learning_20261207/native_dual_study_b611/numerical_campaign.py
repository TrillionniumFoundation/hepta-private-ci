"""Frozen synthetic native solver campaign with exact residual verification."""
import argparse
import copy
from fractions import Fraction
from pathlib import Path
import time
from exact_relation import check, Q
from native_runs import execute, read, save, sha


def fixture(n,d,k,p):
    def row(i):
        values=[(((i+1)*1103515245+(j+1)*12345+(i+1)*(j+1)*2654435761)%2049-1024)*1024
                for j in range(d)]
        return dict(id='synthetic-'+str(i),features_q24=values,action=i%k)
    train=[row(i) for i in range(n)];validation=[row(i) for i in range(n+1,n+9)]
    assert len({tuple(v['features_q24']) for v in train+validation})==n+8
    return dict(profile='native-dual-head-study-v1',encoder_context='synthetic-integer-arithmetic-v1',
                source_context='synthetic fixture only; no teacher or real task claim',
                input_width=d,action_width=k,parent_action_weights_q24=[0]*(d*k),
                parent_action_bias_q24=[0]*k,ridge=p['ridge'],
                maximum_solver_payload_bytes=p['maximum_solver_payload_bytes'],
                maximum_solver_multiply_adds=p['maximum_solver_multiply_adds'],train=train,validation=validation)


def negative(name,source):
    result=copy.deepcopy(source)
    if name=='payload_budget_one':result['maximum_solver_payload_bytes']=1
    elif name=='operation_budget_one':result['maximum_solver_multiply_adds']=1
    elif name=='missing_label':del result['train'][0]['action']
    elif name=='boolean_label':result['train'][0]['action']=False
    elif name=='wrong_feature_shape':result['train'][0]['features_q24'].pop()
    elif name=='duplicate_train_id':result['train'][1]['id']=result['train'][0]['id']
    elif name=='renamed_training_holdout':result['validation'][0]['features_q24']=result['train'][0]['features_q24'][:]
    elif name=='native_output_range':
        result['parent_action_weights_q24'][0]=8*Q;result['train'][0]['features_q24'][0]=8*Q
    else:raise AssertionError(name)
    return result


def main():
    p=argparse.ArgumentParser()
    for name in ['binary','binary-pin','protocol','out']:p.add_argument('--'+name,required=True)
    args=p.parse_args();out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
    protocol=read(args.protocol);assert protocol['profile']=='native-dual-numerical-cost-study-v1'
    assert sha(args.binary)==args.binary_pin
    save(out/'INTENT.json',dict(protocol=protocol,protocol_sha256=sha(args.protocol),
          source_pins={name:sha(Path(__file__).with_name(name)) for name in ['numerical_campaign.py','exact_relation.py','native_runs.py']},
          binary_sha256=args.binary_pin))
    results=[]
    for n in protocol['rows']:
        for d,k in protocol['width_action_pairs']:
            label=f'n{n}-d{d}-k{k}';case=out/label;case.mkdir();source=fixture(n,d,k,protocol)
            save(case/'INPUT.json',source)
            actual=execute(Path(args.binary),args.binary_pin,case/'INPUT.json',case/'native',case/'execution')
            record=dict(case=label,n=n,d=d,k=k,execution=actual,status='refused')
            if actual['returncode']==0:
                native=read(case/'native/RESULT.json')
                try:
                    relation=check(source,read(case/'native/PARENT.json'),read(case/'native/CANDIDATE.json'),native)
                    save(case/'EXACT_RELATION.json',relation)
                    gap=relation['objective_gap_upper_bound']
                    passed=Fraction(int(gap['numerator']),int(gap['denominator']))<=Fraction(1,1000000)
                    assert relation['improvement']['approximate']>=0
                    record.update(status='passed' if passed else 'gap_goal_failed',relation=relation,
                        native_counters={key:native[key] for key in ['fit_elapsed_nanos','solver_elapsed_nanos','freeze_elapsed_nanos',
                        'solver_payload_bytes_bound','solver_multiply_adds','dual_condition_estimate','dual_maximum_relative_residual']})
                except Exception as error:
                    record.update(status='verifier_refused',error_type=type(error).__name__,error=str(error))
            save(case/'RESULT.json',record);results.append(record);print(label,record['status'],flush=True)
    base=fixture(2,64,2,protocol)
    for name in protocol['negative_controls']:
        case=out/name;case.mkdir();save(case/'INPUT.json',negative(name,base))
        actual=execute(Path(args.binary),args.binary_pin,case/'INPUT.json',case/'native',case/'execution')
        record=dict(case=name,status='passed' if actual['returncode']!=0 and not actual['timed_out'] and not actual['completed_fit_result'] else 'unexpected',execution=actual)
        save(case/'RESULT.json',record);results.append(record);print(name,record['status'],flush=True)
    all_passed=all(r['status']=='passed' for r in results)
    save(out/'RESULT.json',dict(status='passed' if all_passed else 'failed',rows=results,
         actual_positive_cases=12,actual_negative_controls=8,full_fresh_evaluations=0,usefulness_qualified=False,
         timings_are_single_observations_under_possible_concurrency=True))
    raise SystemExit(0 if all_passed else 1)


if __name__=='__main__':main()
