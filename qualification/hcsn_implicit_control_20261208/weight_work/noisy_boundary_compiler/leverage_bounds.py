"""Post-fit prediction bounds for the already frozen experiment."""
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import robust_compiler as robust
from run import convert, systems
from qualify import fixture
from tight_bounds import TightLayer

HERE = Path(__file__).resolve().parent


def contexts(rows):
    return [{'inputs': np.asarray(x['inputs']), 'laws': tuple(np.asarray(v) for v in x['laws'])}
            for x in rows]


def main():
    main_path = HERE/'RESULTS.json'
    source_hash = hashlib.sha256(main_path.read_bytes()).hexdigest()
    result = json.loads(main_path.read_text())
    bundle = json.loads((HERE/'CONTEXTS.json').read_text())
    protocol = json.loads((HERE/'PROTOCOL.json').read_text())
    old_layer, _, _ = fixture()
    layer = TightLayer(old_layer.cells)
    weights = np.asarray(protocol['norm_weights'])
    original = np.asarray(bundle['original_program'])
    teacher = np.asarray(bundle['teacher_program'])
    retention = contexts(bundle['retention'])
    train = contexts(bundle['requested_contexts'])
    held = contexts(bundle['holdout_contexts'])
    clean_u = np.asarray(bundle['clean_requested_controls'])
    Dret, tret = systems(layer, retention, np.asarray(bundle['retention_controls']))
    Dhold, thold = systems(layer, held, np.asarray(bundle['holdout_reference_control']))
    bases, _ = robust.retention_bases(Dret)
    teacher_eq = np.einsum('nij,ij->ni', Dhold, teacher)-thold
    cached = {}
    rows = []
    boundary_factor = float(np.max(layer.boundary_control_bounds*weights))
    for record in result['records']:
        if not record['accepted']:
            continue
        case = record['case']
        m, eta = record['new_training_contexts'], record['eta']
        if case not in cached:
            if eta == 0:
                observed = clean_u[:m].copy()
            elif record['noise_kind'] == 'uniform':
                noise = np.random.default_rng(record['seed']).uniform(-1., 1., (32, 4))
                observed = clean_u[:m]+eta*noise[:m]
            else:
                observed = 2*eta*np.rint(clean_u[:m]/(2*eta))
            cached[case] = systems(layer, train[:m], observed)
        D, t = cached[case]
        candidate = np.asarray(record['program'])
        perturbation = candidate-teacher
        prediction_noise = np.zeros((len(held), 4))
        prediction_posterior = np.zeros_like(prediction_noise)
        leverages = np.zeros_like(prediction_noise)
        numerical_errors = []
        for i in range(4):
            data = record['parameter_perturbation_bounds'][i]
            noise_residual = data['noise_to_residual_bound']
            if record['method'] == 'exact_projection':
                A = np.concatenate([Dret[:, i, :], D[:, i, :]])
                rhs = np.r_[tret[:, i], t[:, i]]
                reference = teacher[i]
                N = np.eye(6)
            else:
                N = bases[i]
                A = D[:, i, :]@N
                rhs = t[:, i]-D[:, i, :]@original[i]
                reference = N.T@(teacher[i]-original[i])
            r = rhs-A@reference
            U, s, Vt = np.linalg.svd(A, full_matrices=False)
            features = Dhold[:, i, :]@N
            if record['method'] == 'retention_trust':
                inverse = (Vt.T/s)@U.T
                transfer = features@inverse
                ell = np.linalg.norm(transfer, axis=1)
                solver = record['solver_records'][i]
                gap = max(0., solver.get('objective_gap_upper_bound', 0.))
                fit_residual = solver['residual_norm']
                noise_bound = noise_residual+math.sqrt(noise_residual**2+2*m*gap)
                posterior_bound = robust.stable_norm(r)+fit_residual
                residual_parameter = perturbation[i]-N@(N.T@perturbation[i])
                arithmetic = abs(Dhold[:, i, :]@residual_parameter)
                prediction_noise[:, i] = ell*noise_bound+arithmetic
                prediction_posterior[:, i] = ell*posterior_bound+arithmetic
            else:
                lam = record['solver_records'][i]['regularization'] if record['method'] == 'retention_ridge' else 0.
                normalizer = s*s+m*lam
                inverse = (Vt.T*(s/normalizer))@U.T
                shrinkage = (Vt.T*(m*lam/normalizer))@Vt
                bias = -shrinkage@reference
                transfer = features@inverse
                ell = np.linalg.norm(transfer, axis=1)
                residual_parameter = perturbation[i]-N@(inverse@r+bias)
                arithmetic = abs(Dhold[:, i, :]@residual_parameter)
                prior_bias = np.linalg.norm(features@shrinkage, axis=1)*protocol['trust_radius_per_row']
                actual_bias = abs(features@bias)
                prediction_noise[:, i] = ell*noise_residual+prior_bias+arithmetic
                prediction_posterior[:, i] = ell*robust.stable_norm(r)+actual_bias+arithmetic
            leverages[:, i] = ell
            numerical_errors.append(float(np.max(arithmetic)))
        contraction = max(record['certificate']['weighted_row_bounds'])
        checks = []
        for j, saved in enumerate(record['holdout']['autonomous_records']):
            root_error = saved['candidate_weighted_residual']+float(np.max(abs(teacher_eq[j])/weights))
            from_noise = boundary_factor*(float(np.max(prediction_noise[j]/weights))+root_error)/(1-contraction)
            posterior = boundary_factor*(float(np.max(prediction_posterior[j]/weights))+root_error)/(1-contraction)
            actual = saved['boundary_max_error']
            checks.append({'holdout': j, 'actual_boundary_error': actual,
                           'noise_based_transfer_bound': from_noise,
                           'posterior_transfer_bound': posterior,
                           'row_transfer_norms': leverages[j]})
        rows.append({'case': case, 'new_training_contexts': m, 'eta': eta,
                     'noise_kind': record['noise_kind'], 'seed': record['seed'], 'method': record['method'],
                     'max_actual_boundary_error': record['holdout']['maximum_boundary_error'],
                     'max_noise_based_transfer_bound': max(x['noise_based_transfer_bound'] for x in checks),
                     'max_posterior_transfer_bound': max(x['posterior_transfer_bound'] for x in checks),
                     'max_prediction_arithmetic_correction': max(numerical_errors),
                     'checks': checks})
    noise_violation = max(max(0., c['actual_boundary_error']-c['noise_based_transfer_bound']) for x in rows for c in x['checks'])
    posterior_violation = max(max(0., c['actual_boundary_error']-c['posterior_transfer_bound']) for x in rows for c in x['checks'])
    unchanged = hashlib.sha256(main_path.read_bytes()).hexdigest() == source_hash
    output = {'status': 'PASS' if max(noise_violation, posterior_violation) < 5e-11 and unchanged else 'FAILED',
        'scope': 'Post-fit conditional prediction-transfer bounds; no fit or holdout choice changed.',
        'original_result_sha256': source_hash, 'original_result_unchanged': unchanged,
        'maximum_noise_bound_violation': noise_violation,
        'maximum_posterior_bound_violation': posterior_violation,
        'accepted_fit_count': len(rows), 'checks': rows,
        'source_sha256': {name: hashlib.sha256((HERE/name).read_bytes()).hexdigest()
                          for name in ('leverage_bounds.py', 'FOLLOWUP_ANALYSIS.md')}}
    destination = HERE/('LEVERAGE_RESULTS.json' if output['status'] == 'PASS' else 'LEVERAGE_RESULTS_INITIAL.json')
    if destination.exists():
        raise RuntimeError('Refusing to overwrite '+str(destination))
    destination.write_text(json.dumps(convert(output), indent=2, allow_nan=False)+'\n')
    print(json.dumps({k: v for k, v in output.items() if k not in ('checks', 'source_sha256')}, indent=2))
    if output['status'] != 'PASS':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
