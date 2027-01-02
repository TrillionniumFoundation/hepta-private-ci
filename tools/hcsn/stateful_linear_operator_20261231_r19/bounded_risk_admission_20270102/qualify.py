"""Execute the pre-frozen finite panel; preserve failures and source identity."""

import argparse
import copy
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import mpmath
from mpmath import mp

from bounded_risk_floor import bounded_risk_floor, classify_budget
from outward_decimal import Outward
from risk_projection import project_box_halfspace
import independent_reference as reference


ROOT = Path(__file__).resolve().parent


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)+'\n')


def source_state(freeze):
    return {name:dict(bytes=(ROOT/name).stat().st_size,
                     sha256=hashlib.sha256((ROOT/name).read_bytes()).hexdigest())
            for name in freeze['files']}


def run(output):
    output.mkdir(parents=True, exist_ok=False)
    start, cpu = time.perf_counter(), time.process_time()
    freeze = json.loads((ROOT/'SOURCE_FREEZE.json').read_text())
    protocol = json.loads((ROOT/'PROTOCOL.json').read_text())
    before = source_state(freeze)
    save(output/'SOURCE_BEFORE.json', before)
    if before != freeze['files']:
        raise RuntimeError('frozen scientific input mismatch before execution')
    mp.dps = protocol['reference_digits']
    checks, results, projections, primitives, guards = [], [], [], [], []
    def check(name, passed, detail=None):
        checks.append(dict(name=name, passed=bool(passed), detail=detail))
    def enclosed(interval, value, label):
        lo, hi = [mp.mpf(str(x)) for x in interval]
        check(label+'/contains_reference', lo <= value <= hi)
        check(label+'/width', 0 <= hi-lo <= mp.mpf(protocol['max_probability_width']))
        return hi-lo
    for case in protocol['risk_cases']:
        entry = dict(id=case['id'])
        try:
            candidate = bounded_risk_floor(case['problem'],case['upper_actions'],
                                           precision=protocol['candidate_precision'])
            expected, laws, method = reference.resource_risk(case['problem'],case['upper_actions'])
            if candidate['structural'] == 'overflow':
                # Every finite support row exceeds the budget, including zero hits.
                check(case['id']+'/structural_overflow',
                      case['problem']['resource_initial'] > case['problem']['resource_budget'])
                expected = mp.mpf(1)
            width = enclosed(candidate['risk_minimum'],expected,case['id']+'/risk')
            if candidate['count_probabilities']:
                for i,(law,truth) in enumerate(zip(candidate['count_probabilities'],laws)):
                    check(case['id']+f'/support_{i}',len(law)==len(truth))
                    for n,(interval,p) in enumerate(zip(law,truth)):
                        enclosed(interval,p,case['id']+f'/cell_{i}_count_{n}')
            decisions = []
            for epsilon in case['epsilon_checks']:
                decision = classify_budget(candidate,epsilon)
                target = reference.high(epsilon,mp)
                check(case['id']+'/decision_'+repr(epsilon),
                    decision=='numerically_unresolved' or
                    (decision=='feasible' and expected<=target) or
                    (decision=='infeasible' and expected>target))
                decisions.append(dict(epsilon=epsilon,decision=decision))
            lo,hi = [Fraction(Decimal(v)) for v in candidate['risk_minimum']]
            if lo<hi:
                midpoint=(lo+hi)/2
                check(case['id']+'/unresolved_boundary',
                      classify_budget(candidate,midpoint)=='numerically_unresolved')
            entry.update(candidate=candidate,reference_risk=mp.nstr(expected,190),
                         reference_method=method,interval_width=mp.nstr(width,12),decisions=decisions)
        except Exception as error:
            entry['error']=dict(type=type(error).__name__,message=str(error))
            check(case['id']+'/completed',False,entry['error'])
        results.append(entry)
    arithmetic = Outward(protocol['candidate_precision'])
    for raw in protocol['primitive_erfc']:
        interval = arithmetic.erfc_point(Decimal(raw))
        expected = mp.erfc(mp.mpf(raw))
        enclosed(interval,expected,'erfc_'+raw)
        primitives.append(dict(input=raw,interval=list(map(str,interval)),reference=mp.nstr(expected,190)))
    for case in protocol['projection_cases']:
        args={k:v for k,v in case.items() if k!='id'}
        candidate=project_box_halfspace(**args)
        expected=reference.projection(args)
        check(case['id']+'/feasibility',(candidate['status']=='infeasible')==(expected is None))
        if expected is not None:
            value,action=expected
            check(case['id']+'/optimal_value',Fraction(candidate['objective'])==value)
            check(case['id']+'/unique_action',tuple(map(Fraction,candidate['action']))==action)
            check(case['id']+'/kkt',candidate['exact_kkt_verified'])
        projections.append(dict(id=case['id'],candidate=candidate,
            reference=None if expected is None else dict(objective=str(expected[0]),action=list(map(str,expected[1])))))
    base=protocol['risk_cases'][1]
    for name in protocol['guards']:
        problem, actions = copy.deepcopy(base['problem']), list(base['upper_actions'])
        kwargs={}
        callback=None
        if name=='negative_weight': problem['resource_weights'][0]=-1
        elif name=='zero_refractory': problem['cells'][0]['refractory']=0
        elif name=='negative_upper': actions[0]=-1
        elif name=='bool_upper': actions[0]=True
        elif name=='zero_diffusion': problem['cells'][0]['diffusion']=0
        elif name=='active_boundary': problem['cells'][0]['coordinate']=0
        elif name=='age_at_release': problem['cells'][0].update(kind='refractory',coordinate=1.)
        elif name=='count_budget': problem['duration']=10
        elif name=='resource_slots': kwargs['max_slots']=1
        elif name=='convolution_work': kwargs['max_work']=1
        elif name=='invalid_epsilon': callback=lambda:classify_budget(dict(risk_minimum=['0','1']),-1)
        elif name=='invalid_precision': kwargs['precision']=79
        elif name=='erfc_domain': callback=lambda:arithmetic.erfc_point(Decimal(65))
        elif name=='projection_metric': callback=lambda:project_box_halfspace([0],[-1],[1],[0],[1],0)
        elif name=='projection_lengths': callback=lambda:project_box_halfspace([0],[-1],[1],[1],[],0)
        else: raise ValueError('unknown frozen guard')
        try:
            (callback or (lambda:bounded_risk_floor(problem,actions,**kwargs)))()
        except (ValueError,ArithmeticError) as error:
            guards.append(dict(id=name,rejected=True,type=type(error).__name__,message=str(error)))
            check('guard/'+name,True)
        else:
            guards.append(dict(id=name,rejected=False))
            check('guard/'+name,False)
    after=source_state(freeze)
    check('sources_unchanged',after==before)
    summary=dict(passed=all(c['passed'] for c in checks),assertions=len(checks),
        failed=sum(not c['passed'] for c in checks),risk_cases=len(results),
        projection_cases=len(projections),guards=len(guards),primitive_cases=len(primitives),
        elapsed_wall_seconds=time.perf_counter()-start,cpu_seconds=time.process_time()-cpu,
        environment=dict(python=platform.python_version(),mpmath=mpmath.__version__),
        training_steps=0,task_samples=0,model_calls=0,owner_writes=0,
        continuous_projected_policy_qualified=False,all_blockers_closed=False)
    for name,value in [('SUMMARY',summary),('CHECKS',checks),('RISK_CASES',results),
                       ('PROJECTIONS',projections),('PRIMITIVES',primitives),
                       ('GUARDS',guards),('SOURCE_AFTER',after)]:
        save(output/(name+'.json'),value)
    (output/'SOURCE_FREEZE.json').write_bytes((ROOT/'SOURCE_FREEZE.json').read_bytes())
    print(json.dumps(summary,sort_keys=True))
    return 0 if summary['passed'] else 1


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True,type=Path)
    sys.exit(run(parser.parse_args().output))
