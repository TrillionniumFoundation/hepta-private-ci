"""Recompute execution bookkeeping from saved ODE evidence; no ODE/model calls."""
import hashlib
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT/'research/hcsn_continuation_20261228/oscillation/results'
DEST = ROOT/'research/hcsn_continuation_20261228/runtime/OSCILLATION_EXECUTION_REVIEW.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def err(a, b):
    return float(np.max(np.abs(np.asarray(a)-np.asarray(b))))


def main():
    d = json.loads((SOURCE/'QUALIFICATION.json').read_bytes())
    with np.load(SOURCE/'TRAJECTORIES.npz', allow_pickle=False) as archive:
        arrays = {name: archive[name] for name in archive.files}
    checks, errors = {}, {}
    sources = d['source_identities']
    checks['all_eight_source_identities_match'] = len(sources)==8 and all(sha(ROOT/p)==h for p,h in sources.items())
    checks['source_identities_before_after_equal'] = sources==d['source_identities_after']
    checks['archive_identity'] = sha(SOURCE/'TRAJECTORIES.npz')==d['trajectory_sha256']
    checks['original_twenty_one_checks_pass'] = len(d['checks'])==21 and all(d['checks'].values()) and d['passed'] is True
    w = d['work']
    roots = [x for x in d['root_journal'] if x.get('kind')!='physical_event_sequence']
    kicks = [x for x in d['root_journal'] if x.get('kind')=='physical_event_sequence']
    checks['all_root_attempts_and_histories_accounted'] = len(roots)==w['cycle_root_attempts']==15 and sum(len(x['history']) for x in roots)==w['cycle_root_evaluations']==27 and all(x['completed'] for x in roots)
    checks['all_physical_returns_accounted'] = len(kicks)==4 and sum(len(x['times']) for x in kicks)==w['physical_full_return_attempts']==32 and all(x['completed'] for x in kicks)
    checks['return_map_attempts'] = w['return_map_attempts']==27+4+2
    checks['all_ivp_attempts'] = w['ivp_attempts']==1+2*(27+4)+1+1+2*32==129
    checks['rhs_work_matches_completed_solver_reports'] = sum(w[k+'_rhs_attempts'] for k in ('physical','variational','adjoint'))==w['completed_ivp_reported_nfev']==225066
    checks['shape_bundles'] = w['shape_bundle_attempts']==w['variational_rhs_attempts']+w['adjoint_rhs_attempts']
    checks['field_calls_include_diagnostics_and_speeds'] = w['field_bundle_attempts']==w['completed_ivp_reported_nfev']+1+4*(27+4)+1+1+258+3*32+1
    checks['dense_samples'] = w['dense_sample_points']==257*(27+4+1)
    checks['one_recorded_expected_event_failure'] = w['ivp_or_event_failures']==1 and d['negative_controls']['no_full_return']['rejected']
    checks['one_solve_eight_matrix_powers'] = w['linear_solve_attempts']==w['linear_solves_completed']==w['linear_solve_rhs_columns']==1 and w['diagnostic_matrix_power_calls']==8
    checks['independent_meter_equal'] = all(w[k]==v for k,v in d['independent_entry_counts'].items())
    for i,cycle in enumerate(d['refinements']):
        path, times = arrays[f'cycle_{i}_augmented'], arrays[f'cycle_{i}_times']
        errors[f'cycle_{i}_saved_end_matrix'] = err(path[-1,2:6].reshape(2,2),cycle['M'])
        errors[f'cycle_{i}_saved_sensitivity'] = err(path[-1,6:12].reshape(2,3),cycle['S'])
        errors[f'cycle_{i}_period'] = abs(times[-1]-cycle['period'])
        errors[f'cycle_{i}_fixed_point_derivative'] = err(cycle['q_p'],np.asarray(cycle['P_p'])/(1-cycle['P_q']))
        errors[f'cycle_{i}_period_derivative'] = err(cycle['period_p'],np.asarray(cycle['T_p'])+cycle['T_q']*np.asarray(cycle['q_p']))
    for i,row in enumerate(d['local_finite_differences']+d['continued_finite_differences']):
        key = 'returned_q' if i<2 else 'q'
        fd=(np.array([row['plus'][key],row['plus']['period']])-np.array([row['minus'][key],row['minus']['period']]))/(2*row['step'])
        errors[f'finite_difference_{i}'] = err(fd,row['fd'])
    for i,row in enumerate(d['finite_k_kicks']):
        plus,minus=arrays[f'kick_{i}_plus'],arrays[f'kick_{i}_minus']
        errors[f'kick_{i}_finite_difference']=err((plus-minus)/(2*row['delta']),row['fd'])
        errors[f'kick_{i}_plus_journal']=err(plus,kicks[2*i]['times'])
        errors[f'kick_{i}_minus_journal']=err(minus,kicks[2*i+1]['times'])
    phase=d['phase'];solved=np.r_[phase['Z0'],phase['lagrange']]
    errors['border_residual_recomputed']=abs(err(np.asarray(phase['border'])@solved,[0.,0.,1.])-phase['border_residual'])
    errors['phase_integral_saved']=err(arrays['adjoint_path'][-1,4:7],phase['integral_period_p'])
    checks['all_saved_numeric_relations_match']=max(errors.values())<1e-12
    result={'schema':'hepta.hcsn.oscillation-execution-review.v1','passed':all(checks.values()),
        'scope':'independent static execution review and saved JSON/NPZ recomputation only',
        'new_ode_integrations':0,'new_model_calls':0,'checks':checks,'saved_relation_errors':errors,
        'source_identities':sources,'qualification_sha256':sha(SOURCE/'QUALIFICATION.json'),
        'trajectory_sha256':sha(SOURCE/'TRAJECTORIES.npz'),'reviewer_source_sha256':sha(Path(__file__)),
        'observed_work':w,'private_scipy_event_root_iterations':'not measured or inferred',
        'failure_retention_review':'Completed intermediate results and partial arrays are retained on Python exceptions; source identities are rechecked; a failed qualification exits nonzero.'}
    with DEST.open('x') as stream:json.dump(result,stream,indent=2,allow_nan=False)
    print(json.dumps({'passed':result['passed'],'checks':len(checks),'maximum_saved_relation_error':max(errors.values())}))
    if not result['passed']:raise SystemExit(1)


if __name__=='__main__':main()
