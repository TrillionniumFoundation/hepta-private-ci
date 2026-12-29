"""Read-only review of fixed upstream inputs and retained results; no science rerun."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
P = 'experiments/multimodal_output_portfolio/general_ndu_sensitivity_20261228'
R = 'research/ndu_portfolio_audit_20261228'

def need(value, message):
    if not value:
        raise ValueError(message)

def read(path):
    return json.loads(path.read_bytes())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def differences(a, b, path=''):
    if isinstance(a, dict):
        need(isinstance(b, dict) and a.keys() == b.keys(), 'object shape ' + path)
        for key in a:
            yield from differences(a[key], b[key], path + '/' + key)
    elif isinstance(a, list):
        need(isinstance(b, list) and len(a) == len(b), 'array shape ' + path)
        for i, (x, y) in enumerate(zip(a, b)):
            yield from differences(x, y, path + '/' + str(i))
    elif a != b:
        yield path, a, b

def verify(root):
    started = time.perf_counter()
    spec_path = HERE / 'UPSTREAM_89D163D_D58520D_REVIEW_INPUTS.json'
    spec = read(spec_path)
    need(len(spec['entries']) == 23, '22 additions and one dependency')
    identities = []
    for item in spec['entries']:
        path = root / item['path']
        data = path.read_bytes()
        need(len(data) == item['size'], 'length ' + item['path'])
        need(hashlib.sha1(('blob ' + str(len(data)) + '\0').encode() + data).hexdigest()
             == item['sha'], 'Git identity ' + item['path'])
        need(item['mode'] == '100644' and item['type'] == 'blob', 'mode')
        identities.append(dict(path=item['path'], bytes=len(data), sha256=sha(path)))
    package = root / P
    manifest = read(package / 'ARTIFACTS_SHA256.json')
    for group, base in (('files', package), ('related_files', root)):
        for name, item in manifest[group].items():
            path = base / name
            need(path.stat().st_size == item['bytes'] and sha(path) == item['sha256'], name)
    local, cloud = [read(package / n) for n in ('qualification_local.json', 'qualification_colab.json')]
    for result in (local, cloud):
        need(result['passed'] is True and result['parameter_configurations'] == 54
             and result['input_parameter_cases'] == 108 and len(result['cases']) == 54, 'coverage')
        need(len(result['parameter_names']) == 7, 'coordinate dimension')
        for name, digest in result['source_sha256'].items():
            need(sha(package / name) == digest, 'source binding')
        for case in result['cases']:
            need(len(case['theta']) == 7, 'theta dimension')
            for key, limit in (('quadrature_errors_by_input', 2e-11),
                               ('finite_difference_errors_by_input', 2e-8)):
                need(len(case[key]) == 2 and all(math.isfinite(v) and 0 <= v <= limit
                     for v in case[key]), 'residual ' + key)
        ab = result['negative_ablation']
        error = max(abs(a-b) for a, b in zip(ab['true_gradient'], ab['incorrect_gradient']))
        need(error == ab['maximum_error'] and error >= .05 and ab['beta_zero_difference'] == 0,
             'negative ablation')
        need(result['alpha_zero_extension'] == 'passed' and result['invalid_times_rejected'] is True,
             'boundary checks')
    comparison = read(package / 'LOCAL_COLAB_COMPARISON.json')
    scientific, environment = [], []
    for path, a, b in differences(local, cloud):
        if path.startswith('/runtime/') or path == '/elapsed_seconds':
            environment.append(dict(path=path, local=a, colab=b, category='environment_or_elapsed'))
        else:
            need(type(a) in (int, float) and type(b) in (int, float), 'scientific type')
            scientific.append(dict(path=path, local=a, colab=b, absolute_difference=abs(a-b),
                within_tolerance=math.isclose(a, b, rel_tol=2e-12, abs_tol=2e-12)))
    need(scientific == comparison['scientific_differences'], 'all scientific differences')
    need(environment == comparison['environment_differences'], 'all environment differences')
    need(len(scientific) == 25 and all(v['within_tolerance'] for v in scientific), 'comparison')
    need(max(v['absolute_difference'] for v in scientific) ==
         comparison['max_scientific_absolute_difference'], 'maximum difference')
    receipt_path = root / R / 'GENERAL_NDU_PUBLIC_EXECUTION_RECEIPT.json'
    receipt = read(receipt_path)
    addendum = read(root / R / 'RUNTIME_COUNTERS_ADDENDUM.json')
    entry = next(x for x in addendum['records'] if x['request_id'] == receipt['request_id'])
    need(entry['original_public_receipt_sha256'] == sha(receipt_path), 'original receipt identity')
    need(receipt['kernel_submit_attempts'] == 0 and entry['original_field_snapshot_phase'] == 'allocate'
         and entry['final_kernel_submit_attempts'] == 1, 'counter phase interpretation')
    for phase, count in (('allocate', 0), ('bind', 1), ('release', 1)):
        need(entry['phase_counters'][phase]['kernel_submit_attempts'] == count, 'counter phase')
    need(receipt['outcome']['compute_succeeded'] is True and receipt['release_phase'] == 'released'
         and all(v == 0 for v in receipt['phase_exit_codes'].values()), 'public provider receipt')
    return dict(schema='hepta.cell-rsi.general-ndu-upstream-root-review.v1', ok=True,
        base=spec['base'], head=spec['head'], identities=identities,
        inputs_sha256=sha(spec_path), verifier_sha256=sha(Path(__file__)),
        upstream_additions=22, dependencies=1, coordinate_checks_per_environment=756,
        scientific_differences=scientific, environment_differences=environment,
        reported_provider_phase_seconds=receipt['phase_elapsed_seconds'],
        reported_provider_phase_total_seconds=sum(receipt['phase_elapsed_seconds'].values()),
        external_second_order_evidence=spec['external_evidence_lookup'],
        elapsed_seconds=time.perf_counter()-started,
        manual_review=['Triangular scalar BSDE assumptions, L8 to L4 parameter differentiability, feedback tangent and square-integrable adjoint cancellation reviewed.',
            'Affine seven-coordinate closed derivatives, zero-alpha series and f_Z quadrature reviewed.',
            'Second-order triangular pullback, saved input/output graph and cross-chunk continuation source reviewed; smooth-branch Hessian restriction retained.'],
        scope='Read-only input identities and saved public-result consistency. Provider archives and external 51-case HVP raw evidence not retrieved. No upstream qualification rerun.',
        new_model_calls=0, new_training_steps=0, new_native_calls=0, new_scientific_samples=0,
        learned_general_bsde_solver_established=False, general_rsi_established=False)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-root', type=Path, default=HERE.parents[2])
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = verify(args.input_root.resolve())
    with args.output.open('x') as stream:
        stream.write(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps({key: result[key] for key in ('ok', 'upstream_additions', 'dependencies',
        'coordinate_checks_per_environment', 'reported_provider_phase_total_seconds', 'elapsed_seconds')}))
