"""Public pure-Python edge tests; no model imports or private inputs."""
import argparse
import copy
from fractions import Fraction as F
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from static_artifacts import verify_sources
from static_policy import PLANS,bits,fee,pair,select
from static_ledger import Ledger,CarryObserver,aggregate


def work_retention_checks(require):
    """Public stand-ins test bookkeeping only; no physical model is imported."""
    class Words:
        shape=(1,2,4,2)
        def tobytes(self): return b'public-ledger-probe'
    work={'cell_rhs_evaluations':64,'scalar_channel_evaluations':128,
          'rk4_cell_substeps':16,'logical_trajectories':1}
    transition=SimpleNamespace(initial=Words(),final=Words(),held_input=Words(),
                               work=work,profile='public-bookkeeping-stand-in')
    class Engine:
        def __init__(self,fail=False): self.fail=fail
        def step(self,*args,**kwargs):
            if self.fail: raise ArithmeticError('Public mid-carry failure probe')
            return transition
    class Store:
        def __init__(self,fail_at=None): self.calls=0;self.fail_at=fail_at
        def write(self,name,raw):
            self.calls+=1
            if self.calls==self.fail_at: raise OSError('Public storage failure probe')
            return {'bytes':len(raw),'sha256':'public-stand-in'}
    ledgers=[]
    for fail_at in (1,2,None):
        ledger=Ledger();ledger.charge('initial_bundle_reservation',F(1,8))
        engine=Engine();observer=CarryObserver(engine,ledger,Store(fail_at),'public')
        try:
            with observer: returned=engine.step(None,None,None,steps=4)
        except OSError:
            require('trace_write_failure_'+str(fail_at),fail_at is not None)
        else:
            require('successful_trace_preserves_original_return',returned is transition and fail_at is None)
        require('work_retained_before_trace_write_'+str(fail_at),
                ledger.completed['initial_carry']==1 and len(ledger.completed_physical_work)==1
                and ledger.completed_physical_work[0]['work']==work)
        require('engine_method_restored_'+str(fail_at),'step' not in engine.__dict__)
        require('reservation_not_refunded_'+str(fail_at),ledger.paid==F(1,8))
        ledgers.append(ledger.record())
    # Completed carry survives a later decoder failure, independently of Delivery success.
    ledger=Ledger();ledger.charge('initial_bundle_reservation',F(1,8))
    with CarryObserver(Engine(),ledger,Store(),'public') as observer:
        observer.engine.step(None,None,None,steps=4)
    try: ledger.call('head_0',lambda:(_ for _ in ()).throw(ValueError('Public head failure probe')))
    except ValueError: pass
    require('downstream_failure_keeps_completed_work',len(ledger.completed_physical_work)==1
            and ledger.attempts['head_0']==1 and ledger.completed.get('head_0',0)==0)
    ledgers.append(ledger.record())
    ledger=Ledger();ledger.charge('initial_bundle_reservation',F(1,8))
    engine=Engine(fail=True)
    try:
        with CarryObserver(engine,ledger,Store(),'public'): engine.step(None,None,None,steps=4)
    except ArithmeticError: pass
    require('failed_carry_partial_work_unknown',not ledger.completed_physical_work
            and len(ledger.partial_physical_work_unknown)==1
            and ledger.partial_physical_work_unknown[0]['partial_work_unknown'])
    require('failed_carry_not_claimed_zero_or_refunded',ledger.paid==F(1,8)
            and ledger.attempts['initial_carry']==1 and ledger.completed.get('initial_carry',0)==0)
    known=aggregate(ledgers)
    require('aggregate_success_and_late_failure_work',known['physical_work']==
            {**{k:4*v for k,v in work.items()},'macro_steps':16}
            and known['completed_physical_work_records']==4 and known['physical_work_is_complete'])
    total=aggregate(ledgers+[ledger.record()])
    require('aggregate_unknown_partial_work_explicit',not total['physical_work_is_complete']
            and len(total['partial_physical_work_unknown'])==1
            and total['physical_work']==known['physical_work']
            and total['total_paid_exact']==pair(F(5,8)))


def run(source_sha):
    verify_sources(Path(__file__).resolve().parent,source_sha)
    checks=[]
    def require(name,condition):
        if not condition: raise AssertionError(name)
        checks.append(name)
    def reject(name,fn):
        try: fn()
        except (ValueError,TypeError): checks.append(name)
        else: raise AssertionError('Accepted '+name)
    visible=(17,2304,8000,6144)
    sizes=(31,3172,32044,12620)
    require('0000_exact_old_copy_fee',fee('0000',visible,sizes)==F(1,1024)+F(1,256)+F(sum(sizes),1<<24))
    require('1111_exact_old_root_stop_fee',fee('1111',visible,sizes)==F(1,8)+F(1,256)+F(1,1024)+F(sum(visible),1<<24))
    for plan in PLANS:
        expected=F(1,1024)+F(1,256)+(F(1,8) if '1' in plan else 0)
        expected+=F(sum(v if p=='1' else b for p,v,b in zip(plan,visible,sizes)),1<<24)
        require('fee_'+plan,fee(plan,visible,sizes)==expected)
    for i,value in enumerate(('', '000','00000','0102',0,None,True)):
        reject('invalid_plan_'+str(i),lambda value=value:bits(value))
    reject('negative_copy_count',lambda:fee('0000',(-1,1,1,1),sizes))
    reject('boolean_copy_count',lambda:fee('0000',(True,1,1,1),sizes))
    require('planned_begin_count',sum(any(bits(p)) for p in PLANS)*8==120)
    require('planned_head_counts',all(sum(bits(p)[m] for p in PLANS)*8==64 for m in range(4)))
    def candidates():
        return {p:{'completed_deliveries':8,'failed_deliveries':0,'valid_four_output_probability':1,
                   'nonempty_text_probability':1,'pooled_ce_decimal':'0.1',
                   'expected_fee_exact':pair(F(1,2))} for p in PLANS}
    rows=candidates()
    rows['0000'].update(pooled_ce_decimal='0.8',expected_fee_exact=pair(F(1,100)))
    rows['0001'].update(pooled_ce_decimal='0.80000002',expected_fee_exact=pair(F(1,5)))
    require('CE_above_tolerance_beats_cost',select(rows)['selected_plan']=='0001')
    rows['0001']['pooled_ce_decimal']='0.80000001'
    require('exact_tolerance_includes_cheaper_copy',select(rows)['selected_plan']=='0000')
    rows['0001']['pooled_ce_decimal']='0.800000010000000000001'
    require('strictly_outside_tolerance_excludes_copy',select(rows)['selected_plan']=='0001')
    rows['0001'].update(pooled_ce_decimal='0.800000008',expected_fee_exact=pair(F(1,50)))
    rows['0010'].update(pooled_ce_decimal='0.800000016',expected_fee_exact=pair(F(1,10)))
    require('global_band_avoids_chained_epsilon',select(rows)['selected_plan']=='0001')
    rows=candidates()
    require('exact_cost_and_CE_tie_uses_fixed_mask_order',select(rows)['selected_plan']=='0000')
    for field in ('valid_four_output_probability','nonempty_text_probability'):
        invalid=copy.deepcopy(rows)
        invalid['0000'].update(pooled_ce_decimal='100',**{field:0})
        require('eligibility_'+field,select(invalid)['selected_plan']=='0001')
    failed=copy.deepcopy(rows)
    failed['0000'].update(completed_deliveries=7,failed_deliveries=1,pooled_ce_decimal=None)
    require('failed_plan_not_renormalized',select(failed)['selected_plan']=='0001')
    incomplete=copy.deepcopy(rows);del incomplete['1111']
    reject('missing_fixed_candidate',lambda:select(incomplete))
    for value in ('NaN','Infinity','-Infinity'):
        bad=copy.deepcopy(rows);bad['0000']['pooled_ce_decimal']=value
        reject('nonfinite_CE_'+value,lambda bad=bad:select(bad))
    none=copy.deepcopy(rows)
    for row in none.values(): row['valid_four_output_probability']=0
    reject('all_ineligible',lambda:select(none))
    work_retention_checks(require)
    require('no_scientific_imports',not any(n in sys.modules for n in ('torch','numpy','neural_media_model','stateful_phase_media')))
    return {'schema':'natural-static-public-contract-result-v1','passed':True,
            'profile_source_sha256':source_sha,'checks':checks,'check_count':len(checks),
            'private_inputs_read':0,'models_executed':0,'target_reads':0,'actual_media_claimed':False}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--profile-source-sha256',required=True);p.add_argument('--output',required=True)
    args=p.parse_args();result=run(args.profile_source_sha256)
    with open(args.output,'x') as out: out.write(json.dumps(result,sort_keys=True,indent=2)+'\n')
    print(json.dumps({'passed':result['passed'],'checks':result['check_count']}),flush=True)
