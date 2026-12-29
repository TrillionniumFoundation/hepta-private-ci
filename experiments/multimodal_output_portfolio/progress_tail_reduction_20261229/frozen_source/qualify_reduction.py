"""Fixed exact-arithmetic qualification; no Torch, native solver, or training."""
import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
from itertools import product
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

from exact_reference import Problem, fraction_record, original_enumeration, reduced_recursion


def save(path, value):
    with Path(path).open('x') as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write('\n')


def case_definitions():
    profiles = [((2,1),0), ((1,2),2), ((1,1,1),0), ((2,1,1),2)]
    for profile, (maxima, slack) in enumerate(profiles):
        total = sum(2+3*i+j for i, maximum in enumerate(maxima) for j in range(maximum))
        for horizon in (3,5):
            for rho in (F(1,10),F(1,2)):
                for label, budget in (('zero',0),('partial',7),('full',total)):
                    yield f'p{profile}-h{horizon}-rho{rho}-{label}', Problem(maxima,horizon,rho,budget,slack)


def capacity():
    maximum, horizon = (32,2,2,8), 36
    states = [p for p in product(*(range(m+1) for m in maximum)) if sum(p)<=horizon]
    widths = Counter(map(sum, states))
    edges = sum(sum(x<m for x,m in zip(p,maximum)) for p in states if sum(p)<horizon)
    macros = sum(sum(p)<horizon for p in states)
    tails = sum(horizon-sum(p) for p in states)
    values = dict(states=len(states), layers=horizon+1, max_width=max(widths.values()),
        service_edges=edges, tail_macros=macros, total_edges=edges+macros, scalar_tail_steps_naive=tails)
    expected = dict(states=2478,layers=37,max_width=81,service_edges=7844,
        tail_macros=2415,total_edges=10259,scalar_tail_steps_naive=37968)
    return dict(case='four_modal_structural_capacity',passed=values==expected,
        observed=values,expected=expected,layer_widths=[widths[k] for k in range(horizon+1)],
        physical_budget_filter_applied=False,native_format_compatibility_claim=False,
        native_work_gate_claim=False)


def qualify(context):
    parser = argparse.ArgumentParser()
    parser.add_argument('--output',required=True)
    args = parser.parse_args()
    started = time.monotonic()
    root = Path(args.output)
    root.mkdir(parents=True,mode=0o700,exist_ok=False)
    context.update(output=str(root),stage='resource_and_source_checks')
    affinity = sorted(os.sched_getaffinity(0))
    if not affinity:
        raise ValueError('no admitted CPU')
    os.sched_setaffinity(0,{affinity[0]})
    resource.setrlimit(resource.RLIMIT_AS,(134217728,134217728))
    sources = {name:hashlib.sha256((Path(__file__).parent/name).read_bytes()).hexdigest()
               for name in ('exact_reference.py','qualify_reduction.py')}
    rows, tail_count, total_strings, total_feasible = [],0,0,0
    partial = root/'CASES.partial.jsonl'

    def emit(row):
        with partial.open('a') as stream:
            stream.write(json.dumps(row,sort_keys=True,allow_nan=False)+'\n')
            stream.flush()
            os.fsync(stream.fileno())
        rows.append(row)
        context['durable_records'] = len(rows)

    for name, problem in case_definitions():
        context.update(stage='positive_exact_comparison',current_case=name)
        if time.monotonic()-started>15:
            raise TimeoutError('fixed 15 second qualification boundary')
        original, reduced = original_enumeration(problem), reduced_recursion(problem)
        tail_passed = True
        for progress, closed in reduced['tail_values'].items():
            value = -F(problem.terminal_ticks(progress),100)
            fee = F(1+problem.holding_ticks(progress),100)
            for _ in range(problem.horizon-sum(progress)):
                value = (value-fee)/(1+problem.rho)
            tail_passed &= value==closed
            tail_count += 1
        passed = original['value']==reduced['value'] and not original['some_optimal_path_has_inversion'] and tail_passed
        row = dict(case=name,passed=passed,problem=problem.declaration(),
            exact_original_value=fraction_record(original['value']),
            exact_reduced_value=fraction_record(reduced['value']),
            original_best_path=original['path'],reduced_best_path=reduced['path'],
            wait_action_index=len(problem.maxima),enumerated_strings=original['enumerated_strings'],
            feasible_paths=original['feasible_paths'],rejection_counts=original['rejection_counts'],
            some_original_optimal_path_has_inversion=original['some_optimal_path_has_inversion'],
            reduced_states=reduced['states'],reduced_service_edges=reduced['service_edges'],
            exact_closed_tail_matches_iterated_value=tail_passed)
        emit(row)
        total_strings += original['enumerated_strings']
        total_feasible += original['feasible_paths']
    context.update(stage='negative_counterexample',current_case='holding_condition_cannot_be_removed')
    negative = Problem((1,),2,F(1),2,0,holding=False)
    original, reduced = original_enumeration(negative),reduced_recursion(negative)
    counter = dict(case='holding_condition_cannot_be_removed',
        passed=original['value']==-F(3,200) and reduced['value']==-F(1,50)
            and original['some_optimal_path_has_inversion'],problem=negative.declaration(),
        exact_original_value=fraction_record(original['value']),exact_reduced_value=fraction_record(reduced['value']),
        original_best_path=original['path'],reduced_best_path=reduced['path'])
    emit(counter)
    context.update(stage='capacity_arithmetic',current_case='four_modal_structural_capacity')
    emit(capacity())
    context.update(stage='tail_summary',current_case='all_closed_tails_match_separate_recurrence')
    tail = dict(case='all_closed_tails_match_separate_recurrence',
        passed=all(x['exact_closed_tail_matches_iterated_value'] for x in rows[:48]),
        compared_reachable_tail_states=tail_count)
    emit(tail)
    context.update(stage='final_source_and_result',current_case=None)
    unchanged = sources=={name:hashlib.sha256((Path(__file__).parent/name).read_bytes()).hexdigest() for name in sources}
    within_boundary = time.monotonic()-started<=15
    result = dict(schema='hepta.progress-tail-exact-qualification.v1',
        passed=len(rows)==51 and all(x['passed'] for x in rows) and unchanged and within_boundary,
        expected_cases=51,cases=rows,exact_positive_comparisons=48,
        enumerated_action_strings=total_strings,feasible_paths=total_feasible,
        source_sha256=sources,source_unchanged=unchanged,within_internal_boundary=within_boundary,
        elapsed_seconds=time.monotonic()-started,resources=dict(affinity=sorted(os.sched_getaffinity(0)),
            per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),internal_boundary_seconds=15),
        model_calls=0,native_calls=0,training_updates=0,
        all_comparisons_exact_fractions=True,nonzero_lambda_numerical_qualification=False,
        full_four_modal_controller_qualified=False,setup_cost_optimality_claim=False)
    save(root/'QUALIFICATION.json',result)
    print(json.dumps(dict(passed=result['passed'],cases=len(rows),enumerated_action_strings=total_strings)))
    return 0 if result['passed'] else 1


def main():
    started = time.monotonic()
    context = dict(stage='arguments',current_case=None,durable_records=0,output=None)
    try:
        return qualify(context)
    except BaseException as error:
        record = dict(schema='hepta.progress-tail-qualification-failure.v1',
            passed=False,context=context,error_type=type(error).__name__,error=str(error)[:512],
            traceback=traceback.format_exc()[-4096:],elapsed_seconds=time.monotonic()-started,
            pid=os.getpid(),model_calls=0,native_calls=0,scientific_retry=False)
        try:
            if context['output'] is not None:
                save(Path(context['output'])/'FAILED.json',record)
        except BaseException as write_error:
            try:
                print(json.dumps(dict(failure_record_error=type(write_error).__name__,
                    original_error_type=type(error).__name__),allow_nan=False),file=sys.stderr,flush=True)
            except BaseException:
                pass
        raise


if __name__=='__main__':
    raise SystemExit(main())
