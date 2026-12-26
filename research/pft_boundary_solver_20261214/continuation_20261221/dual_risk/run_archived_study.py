"""New endpoint calculations on archived, already-exposed LLM features."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import numpy as np
from dual_risk import DualRiskProblem
from study_metrics import evaluate_panel, installation_update


def read_inputs(directory, manifest_path):
    manifest = json.loads(Path(manifest_path).read_text())
    arrays = {}
    for name, expected in manifest['files'].items():
        raw = (directory / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected['sha256'] or len(raw) != expected['bytes']:
            raise ValueError('input identity mismatch: ' + name)
        with np.load(directory / name, allow_pickle=False) as archive:
            arrays[name] = {key: archive[key].copy() for key in archive.files}
    return arrays, manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input-dir', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    arrays, manifest = read_inputs(args.input_dir, args.manifest)
    cache = arrays['INPUTS.npz']
    for prefix in ['teacher', 'protection', 'calibration', 'transfer']:
        for old, new in [('writable_logits', 'selected_logits'), ('frozen_logsumexp', 'frozen_logmass'),
                         ('label_logit', 'label_logits')]:
            cache[prefix + '_' + new] = cache[prefix + '_' + old]
    old0 = cache['archived_kappa0_update']
    old10 = cache['archived_kappa10_update']
    parent_rows = cache['parent_rows']
    h, p = cache['teacher_hidden'].astype(float), cache['protection_hidden'].astype(float)
    a = np.vstack((h, p))
    b = np.vstack((h @ old0, np.zeros((len(p), old0.shape[1]))))
    record = {'schema': 'hepta.pft.dual-risk.archive-results.v1', 'input_manifest': manifest,
        'panels_are_exposed_development': True, 'model_calls': 0, 'backprop_calls': 0,
        'backbone_parameters': 14067712, 'edited_coordinates': int(old0.size),
        'endpoint_rows': len(a), 'target_rows': len(h), 'protection_rows': len(p),
        'input_verification_seconds': time.perf_counter() - start, 'comparators': {}, 'panels': {}}
    retained = {}
    prefixes = ['teacher', 'protection', 'calibration', 'transfer']
    for name, update in [('archived_kappa0', old0), ('archived_kappa10', old10)]:
        record['comparators'][name] = {key: evaluate_panel(cache, key, update) for key in prefixes}
        record['comparators'][name]['original_energy'] = float(.5 * np.sum(update**2))
    for panel, r in [('calibration64', cache['calibration_hidden']),
        ('development96', np.vstack((cache['calibration_hidden'], cache['transfer_hidden'])))]:
        tick = time.perf_counter()
        problem = DualRiskProblem(a, b, np.eye(h.shape[1]), r.astype(float) / np.sqrt(len(r)))
        entry = {'risk_rows': len(r), 'geometry_seconds': time.perf_counter() - tick,
            'minimum_risk': problem.risk_floor, 'unconstrained_risk': problem.risk0,
            'unconstrained_energy': problem.energy(problem.U0), 'cases': {}}
        budgets = [(f'fraction_{fraction:g}', problem.risk_floor + fraction *
            (problem.risk0 - problem.risk_floor)) for fraction in [1., .5, .1, .01]]
        budgets += [('absolute_nll_bound_0.01', .000025)]
        for label, budget in budgets:
            tick = time.perf_counter()
            solved = problem.solve(budget)
            row = {'solve_and_diagnostics_seconds': time.perf_counter() - tick,
                   'diagnostics': solved.diagnostics}
            if solved.update is not None:
                update = solved.update
                row['metrics'] = {key: evaluate_panel(cache, key, update) for key in prefixes}
                stored = installation_update(parent_rows, update)
                row['f32_storage_simulation'] = {'energy': problem.energy(stored),
                    'risk': problem.risk(stored), 'weight_rounding_norm': float(np.linalg.norm(stored-update)),
                    'endpoint_residual_norm': float(np.linalg.norm(a @ stored - b)),
                    'model_forward_performed': False}
                row['independent_endpoint_absolute_max'] = float(np.max(np.abs(a @ update - b)))
                row['independent_target_relative_residual'] = float(np.linalg.norm(h @ update - h @ old0) /
                    max(1., np.linalg.norm(h @ old0)))
                retained[panel + '__' + label] = update
            entry['cases'][label] = row
        retained[panel + '__risk_floor'] = problem.Ufloor
        entry['risk_floor_metrics'] = {key: evaluate_panel(cache, key, problem.Ufloor) for key in prefixes}
        entry['risk_floor_energy'] = problem.energy(problem.Ufloor)
        record['panels'][panel] = entry
    record['runner_wall_after_imports_seconds'] = time.perf_counter() - start
    record['all_regular_frontier_cases_accepted'] = all(
        case['diagnostics']['accepted'] for panel in record['panels'].values()
        for label, case in panel['cases'].items() if label.startswith('fraction_'))
    np.savez_compressed(args.output / 'CANDIDATES.npz', **retained)
    (args.output / 'RESULTS.json').write_text(json.dumps(record, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'complete': True, 'panels': {key: {'minimum_risk': val['minimum_risk'],
        'risk0': val['unconstrained_risk'], 'statuses': {label: case['diagnostics'].get('status')
        for label, case in val['cases'].items()}} for key, val in record['panels'].items()},
        'runner_seconds': record['runner_wall_after_imports_seconds']}, allow_nan=False))


if __name__ == '__main__':
    main()
