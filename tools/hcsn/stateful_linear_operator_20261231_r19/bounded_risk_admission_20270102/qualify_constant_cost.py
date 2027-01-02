"""Frozen original-cost qualification; retain failures and all tradeoffs."""
import argparse
from copy import deepcopy
from datetime import datetime,timezone
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback
import mpmath as mp

from outward_decimal import Outward, encode
from constant_policy_cost import passage_integrals,evaluate_constant_policy
from hold_budget import HoldBudget
import constant_cost_reference as reference

HERE=Path(__file__).resolve().parent
SOURCES=['outward_decimal.py','bounded_risk_floor.py','risk_projection.py','hold_budget.py',
         'constant_policy_cost.py','constant_cost_reference.py','qualify_constant_cost.py',
         'CONSTANT_COST_PROTOCOL.json','../count_potential.py']


def identities():
    return {name:hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in SOURCES}


def dump(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n')


def qualify(output):
    output.mkdir(parents=True,exist_ok=False)
    protocol=json.loads((HERE/'CONSTANT_COST_PROTOCOL.json').read_text())
    frozen=json.loads((HERE/'CONSTANT_COST_SOURCE_FREEZE.json').read_text())
    before=identities()
    if before!=frozen['sha256']:
        raise ValueError('cost scientific input differs from its pre-run freeze')
    dump(output/'SOURCE_BEFORE.json',before)
    mp.mp.dps=protocol['reference_digits']
    checks,results,primitives,comparisons,guards=[],[],[],[],[]
    candidate_calls=0
    def check(name,condition,**details):
        checks.append(dict(name=name,passed=bool(condition),**details))
        if not condition:
            raise AssertionError(name)
    def enclosed(name,interval,truth):
        lo,hi=map(mp.mpf,interval)
        check(name+'.contains_reference',lo<=truth<=hi,
              interval=interval,reference=mp.nstr(truth,mp.mp.dps))
        width=(hi-lo)/(1+abs(truth))
        check(name+'.scaled_width',0<=width<=mp.mpf(protocol['maximum_scaled_interval_width']),
              scaled_width=mp.nstr(width,30),limit=protocol['maximum_scaled_interval_width'])
    def one(case,actions=None):
        nonlocal candidate_calls
        actual=case['actions'] if actions is None else actions
        candidate_calls+=1
        candidate=evaluate_constant_policy(case['problem'],case['caps'],actual,case['fees'],precision=protocol['precision'])
        truth=reference.evaluate(case['problem'],actual,case['fees'])
        for field in ('risk','original_count_cost','original_active_energy','original_total_cost'):
            enclosed(case['id']+'.'+field,candidate[field],truth[field])
        for i,(row,ref) in enumerate(zip(candidate['cells'],truth['cells'])):
            for field in ('mean','second_moment','active_time'):
                enclosed(f"{case['id']}.cell{i}.{field}",row[field],ref[field])
        check(case['id']+'.all_cells_evaluated',len(candidate['cells'])==len(truth['cells'])==len(actual))
        check(case['id']+'.no_discrete_science',candidate['counters']['time_steps']==candidate['counters']['sampled_paths']==candidate['counters']['owner_writes']==0)
        return candidate,truth
    started=datetime.now(timezone.utc).isoformat()
    wall,cpu=time.perf_counter(),time.process_time()
    status,error='running',None
    try:
        for i,p in enumerate(protocol['primitives']):
            candidate=passage_integrals(Outward(protocol['precision']),p['beta'],p['diffusion'],p['distance'],p['duration'])
            truth=reference.passage_quadrature(p['beta'],p['diffusion'],p['distance'],p['duration'])
            for field,value in zip(('cdf','truncated_time','integrated_cdf'),truth):
                enclosed(f'primitive{i}.{field}',encode(candidate[field]),value)
            primitives.append(dict(input=p,result={k:encode(v) for k,v in candidate.items()}))
        for case in protocol['cases']:
            candidate,truth=one(case)
            results.append(dict(id=case['id'],candidate=candidate,
                reference={k:mp.nstr(truth[k],mp.mp.dps) for k in ('risk','original_count_cost','original_active_energy','original_total_cost')}))
        for group in protocol['hold_comparisons']:
            case=group['case'];epsilon=group['epsilon'];duration=case['problem']['duration']
            ledger=HoldBudget(case['problem'],case['caps'],epsilon,[0,duration],0,precision=protocol['precision'])
            initial=ledger.snapshot()
            held=ledger.advance(0,case['actions'],Fraction(initial['balance_exact']))
            candidate,truth=one(case,held['action'])
            base_case=deepcopy(case);base_case['id']+='.__upper_reference'
            baseline,base_truth=one(base_case,case['caps'])
            check(case['id']+'.original_epsilon',mp.mpf(candidate['risk'][1])<=reference.number(epsilon))
            check(case['id']+'.root_ledger_complete',ledger.snapshot()['completed'] and
                  Fraction(ledger.snapshot()['balance_exact'])>=0 and held['owner_writes']==0)
            arithmetic=Outward(protocol['precision'])
            diff=arithmetic.sub(tuple(Decimal(v) for v in candidate['original_total_cost']),
                                tuple(Decimal(v) for v in baseline['original_total_cost']))
            enclosed(case['id']+'.original_J_difference',encode(diff),truth['original_total_cost']-base_truth['original_total_cost'])
            relation='strictly_lower' if diff[1]<0 else ('strictly_higher' if diff[0]>0 else 'unresolved')
            comparisons.append(dict(id=case['id'],epsilon_exact=str(Fraction(epsilon)),ledger_initial=initial,
                actual_hold=held,held_policy=candidate,upper_policy=baseline,
                original_J_held_minus_upper=encode(diff),cost_relation=relation,
                cost_gain_is_acceptance_gate=False))
        for name in protocol['guards']:
            case=deepcopy(protocol['cases'][0])
            if name=='negative_cap':case['caps']=[-1]
            elif name=='action_outside_cap':case['actions']=[2]
            elif name=='nonfinite_action':case['actions']=[float('nan')]
            elif name=='wrong_action_dimension':case['actions']=[]
            elif name=='negative_diffusion':case['problem']['cells'][0]['diffusion']=-1
            elif name=='invalid_phase':case['problem']['cells'][0]['kind']='unknown'
            elif name=='invalid_prior':case['fees']['prior_counts']=[65]
            elif name=='zero_temperature':case['fees']['temperature']=0
            elif name=='duplicate_pair':
                case=deepcopy(protocol['cases'][4]);case['fees']['pair_costs']*=2
            elif name=='missing_fee_field':del case['fees']['temperature']
            elif name=='mismatched_fee_dimension':
                case['fees']['hit_costs']=[.1,.1];case['fees']['prior_counts']=[0,0]
            snapshot=json.dumps(case,sort_keys=True)
            try:
                evaluate_constant_policy(case['problem'],case['caps'],case['actions'],case['fees'],precision=protocol['precision'])
            except (ValueError,ArithmeticError) as exc:
                guards.append(dict(id=name,type=type(exc).__name__,message=str(exc)))
                check(name+'.rejected',True)
            else:
                check(name+'.rejected',False)
            check(name+'.input_unchanged',snapshot==json.dumps(case,sort_keys=True))
        check('source_identity_after',identities()==before)
        status='passed'
    except Exception as exc:
        status='failed';error=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
    finally:
        after=identities()
        summary=dict(schema=protocol['schema'],status=status,error=error,started_utc=started,
            finished_utc=datetime.now(timezone.utc).isoformat(),wall_seconds=time.perf_counter()-wall,
            cpu_seconds=time.process_time()-cpu,assertions=len(checks),candidate_evaluations=candidate_calls,
            completed=dict(primitives=len(primitives),cases=len(results),hold_comparisons=len(comparisons),guards=len(guards)),
            reference_cache=dict(passage=str(reference.passage_quadrature.cache_info()),clock=str(reference.clock_quadrature.cache_info())),
            source_sha256=before,environment=dict(python=sys.version,platform=platform.platform(),mpmath=mp.__version__),
            physical_scope='fixed complete original state, deterministic constant active controls and original CountPotential',
            time_steps=0,sampled_paths=0,owner_writes=0,training_updates=0,task_episodes=0,
            all_blockers_closed=False)
        for name,value in [('SUMMARY',summary),('CHECKS',checks),('PRIMITIVES',primitives),('CASES',results),
                           ('HOLD_COMPARISONS',comparisons),('GUARDS',guards),('SOURCE_AFTER',after)]:
            dump(output/(name+'.json'),value)
        print(json.dumps(summary,ensure_ascii=False,allow_nan=False),flush=True)
    if status!='passed':
        raise SystemExit(1)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--freeze',action='store_true');parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    if args.freeze:
        target=HERE/'CONSTANT_COST_SOURCE_FREEZE.json'
        with target.open('x') as f:
            json.dump(dict(schema='source_identity_v1',sha256=identities()),f,indent=2);f.write('\n')
        print(target.name)
    elif args.output:
        qualify(args.output.resolve())
    else:
        parser.error('--freeze or --output required')
