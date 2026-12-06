"""Frozen exact arithmetic audit of saved candidates; no model refitting."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback

sys.dont_write_bytecode = True
sys.set_int_max_str_digits(100000)
import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits

import exact

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n')


def append(path, value):
    with path.open('a') as stream:
        stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + '\n')


def time_call(call):
    wall, cpu = time.perf_counter(), time.process_time()
    value = call()
    return value, {'wall_seconds': time.perf_counter()-wall, 'cpu_seconds': time.process_time()-cpu}


def propose_preconditioner(p):
    try:
        with np.errstate(over='raise', invalid='raise', divide='raise'):
            rounded = np.array([[float(x) for x in row] for row in p['normal']], dtype=np.float64)
            if not np.isfinite(rounded).all():
                raise ValueError('exact normal is not representable as finite binary64')
            proposed = np.linalg.solve(rounded, np.eye(len(rounded)))
            if not np.isfinite(proposed).all():
                raise ValueError('nonfinite approximate inverse')
        return proposed, {'status': 'proposed', 'method': 'numpy solve on rounded exact normal'}
    except (OverflowError, ValueError, FloatingPointError, np.linalg.LinAlgError) as exc:
        return None, {'status': 'unavailable', 'reason': type(exc).__name__+': '+str(exc)}


def audit_candidate(p, omega, reference, preconditioner):
    cert, parameter_bound2, gap_bound = exact.certificate(p, omega, preconditioner)
    error2 = exact.squared_norm(exact.subtract(omega, reference))
    gap = exact.objective(p, omega)-exact.objective(p, reference)
    e = exact.flatten(exact.subtract(omega, reference))
    g = exact.flatten(exact.gradient(p, omega))
    identity = sum((a*b for a, b in zip(e, g)), exact.Fraction(0))
    scale = max(exact.Fraction(1), exact.squared_norm(omega))
    actual_meets_gate = (error2/scale <= exact.Fraction(1, 10**16)
        and gap <= (1+exact.squared_norm(p['residual']))/exact.Fraction(10**8))
    checks = {'nonnegative_gap': gap >= 0, 'quadratic_identity': gap == identity,
              'parameter_bound_contains_reference': error2 <= parameter_bound2,
              'objective_bound_contains_reference': gap <= gap_bound,
              'accepted_implies_actual_gate': not cert['accepted_frozen_accuracy_gate'] or actual_meets_gate}
    return {'certificate': cert, 'actual_parameter_squared_error': exact.describe(error2),
        'actual_parameter_error_upper_display': exact.describe(exact.upper_sqrt(error2)),
        'actual_relative_parameter_error_upper_display': exact.describe(exact.upper_sqrt(error2/scale)),
        'actual_objective_gap': exact.describe(gap), 'actual_meets_frozen_accuracy_gate': actual_meets_gate,
        'proof_checks': checks, 'all_proof_checks_pass': all(checks.values())}


def run_controls(p, reference):
    results = []
    zero_m = np.zeros((len(p['rhs']), len(p['rhs'])))
    c, _, _ = exact.certificate(p, reference, zero_m)
    results.append({'name': 'zero_preconditioner_q_equals_one',
                    'pass': not c['preconditioner']['qualified'], 'certificate': c})
    for name, call in [
        ('nan_candidate', lambda: exact.rational_matrix(np.array([[np.nan]]))),
        ('infinite_preconditioner', lambda: exact.certificate(p, reference,
            np.full((len(p['rhs']), len(p['rhs'])), np.inf))),
        ('nonpositive_gamma', lambda: exact.problem(np.ones((1, 1)), np.ones((1, 1)), np.ones((1, 1)), 0.)),
        ('dimension_cap', lambda: exact.problem(np.ones((1, 33)), np.ones((33, 1)), np.ones((1, 1)), 1.)),
        ('wrong_rows', lambda: exact.problem(np.ones((1, 2)), np.ones((3, 1)), np.ones((2, 1)), 1.)),
    ]:
        try:
            call()
            results.append({'name': name, 'pass': False, 'accepted': True})
        except ValueError as exc:
            results.append({'name': name, 'pass': True, 'refusal': str(exc)})
    # Rational reference has exactly zero g; this also checks the bound's origin.
    oracle, _, _ = exact.certificate(p, reference)
    results.append({'name': 'exact_optimum_zero_certificate',
                    'pass': oracle['gradient_squared']['numerator'] == '0'
                            and oracle['accepted_frozen_accuracy_gate']})
    return {'cases': results, 'all_pass': all(x['pass'] for x in results)}


def execute(output, protocol):
    frozen = json.loads((HERE / 'FREEZE.json').read_text())
    if any(sha(ROOT / path) != digest for path, digest in frozen['files'].items()):
        raise ValueError('frozen source or original candidate identity changed')
    dump(output / 'run_lock.json', {'sources': frozen['files'], 'python': sys.version,
        'numpy': np.__version__, 'threadpools': threadpool_info(), 'freeze_sha256': sha(HERE / 'FREEZE.json')})
    inputs = np.load(ROOT / protocol['input_path'], allow_pickle=False)
    candidates = np.load(ROOT / protocol['candidate_path'], allow_pickle=False)
    original = json.loads((ROOT / protocol['original_report_path']).read_text())
    diagnostics = {row['case']: row for row in original['cases']}
    results, references, arrays = [], {}, {}
    for name in protocol['cases']:
        p, construction_cost = time_call(lambda: exact.problem(inputs[name+'_F'], inputs[name+'_W'],
                                               inputs[name+'_R'], float(inputs[name+'_gamma'])))
        reference, reference_cost = time_call(lambda: exact.bareiss_reference(p))
        references[name] = {'omega': [[exact.describe(x) for x in row] for row in reference],
                             'exact_half_gradient_is_zero': True}
        proposed, proposal_cost = time_call(lambda: propose_preconditioner(p))
        preconditioner, proposal = proposed
        if preconditioner is not None:
            arrays[name+'_preconditioner'] = preconditioner
        for arm in ['dense', 'reduced']:
            omega = exact.rational_matrix(candidates[name+'_'+arm+'_omega'])
            audited, cost = time_call(lambda: audit_candidate(p, omega, reference, preconditioner))
            row = {'case': name, 'arm': arm, 'variables': len(p['rhs']),
                'source': 'saved materialized binary64 omega; learner not rerun',
                'problem_construction_cost': construction_cost, 'reference_cost_shared': reference_cost,
                'preconditioner_proposal_cost_shared': proposal_cost, 'preconditioner_proposal': proposal,
                'audit_including_reference_comparison_cost': cost,
                'original_float_diagnostic': diagnostics[name]['arms'][arm]['certificate'], **audited}
            results.append(row)
            append(output / 'observations.jsonl', row)
            print(json.dumps({'case': name, 'arm': arm, 'proofs': row['all_proof_checks_pass'],
                'certified': row['certificate']['accepted_frozen_accuracy_gate'],
                'actual': row['actual_meets_frozen_accuracy_gate']}), flush=True)
            if not row['all_proof_checks_pass']:
                raise AssertionError('a claimed exact inequality failed')
        if name == protocol['cases'][0]:
            controls = run_controls(p, reference)
            dump(output / 'controls.json', controls)
            if not controls['all_pass']:
                raise AssertionError('exact arithmetic control failed')
            changed = exact.rational_matrix(candidates[name+'_reduced_omega'])
            changed[0][0] += exact.Fraction(1, 4)
            tampered = audit_candidate(p, changed, reference, preconditioner)
            tampered['all_proof_checks_pass'] &= not tampered['certificate']['accepted_frozen_accuracy_gate']
            dump(output / 'deliberately_changed_candidate.json', tampered)
            if not tampered['all_proof_checks_pass']:
                raise AssertionError('changed candidate control failed')
    # Reconstruct the old finite-overflow zero result, without running its invalid solver.
    p = exact.problem(np.array([[1e154]]), np.array([[1e154]]), np.ones((1, 1)), 1.)
    reference = exact.bareiss_reference(p)
    overflow = audit_candidate(p, [[exact.Fraction(0)]], reference, None)
    overflow['candidate_origin'] = 'original overflow_initial.stdout records zero for the 1e154 input'
    overflow['correctly_refused_accuracy_gate'] = not overflow['certificate']['accepted_frozen_accuracy_gate']
    dump(output / 'finite_overflow_zero_candidate.json', overflow)
    np.savez_compressed(output / 'proposed_preconditioners.npz', **arrays)
    dump(output / 'exact_references.json', references)
    unchanged = all(sha(ROOT / path) == digest for path, digest in frozen['files'].items())
    report = {'schema': 'exact-residual-certificate-study.v1', 'cases': results,
        'sources_unchanged': unchanged, 'controls_all_pass': controls['all_pass'],
        'all_proof_checks_pass': all(row['all_proof_checks_pass'] for row in results)
             and controls['all_pass'] and tampered['all_proof_checks_pass']
             and overflow['all_proof_checks_pass'] and overflow['correctly_refused_accuracy_gate'] and unchanged,
        'certified_candidates': sum(row['certificate']['accepted_frozen_accuracy_gate'] for row in results),
        'actual_accurate_candidates': sum(row['actual_meets_frozen_accuracy_gate'] for row in results),
        'references_sha256': sha(output / 'exact_references.json'),
        'preconditioners_sha256': sha(output / 'proposed_preconditioners.npz')}
    dump(output / 'report.json', report)
    if not report['all_proof_checks_pass']:
        raise AssertionError('overall proof qualification failed')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((HERE / 'PROTOCOL.json').read_text())
    wall, cpu = time.perf_counter(), time.process_time()
    result = {'exit_code': 1, 'status': 'failed'}
    try:
        with threadpool_limits(limits=1):
            execute(args.output, protocol)
        result = {'exit_code': 0, 'status': 'completed'}
    except Exception as exc:
        result.update({'error': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()})
        dump(args.output / 'failure.json', result)
    finally:
        result.update({'wall_seconds_after_imports': time.perf_counter()-wall,
                       'cpu_seconds_after_imports': time.process_time()-cpu})
        dump(args.output / 'execution.json', result)
    print(json.dumps(result), flush=True)
    return result['exit_code']


if __name__ == '__main__':
    raise SystemExit(main())
