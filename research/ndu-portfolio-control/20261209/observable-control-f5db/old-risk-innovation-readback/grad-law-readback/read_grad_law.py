"""Read retained traces and source bindings; never construct or run a model."""
from pathlib import Path
from collections import Counter
import argparse
import gzip
import hashlib
import io
import json
import sys
import time

TASKS = Path('/home/qq/HeptaRuntimeTasks')
STUDY = TASKS / 'ndu-rr-constrained-training-b388-ai395-v2'
MAIN = TASKS / 'ndu-joint-gate-main-f5db-ai395-v1'
PARENT = TASKS / 'ndu-media-cv-b388-ai395-cross-profile-v1/admitted/v5/source'
TRAIN = TASKS / 'ndu-actor-information-qualification-b388-ai395-v1/training-v5'
PREFIX = 'experiments/multimodal_output_portfolio/joint_hepta_20261029/'
PROFILE = 'hepta.output-portfolio.sampled-interval-end-core.log-complement.v5'
MODELS = ('ancestor', 'cv_fixed_risk-seed202612091801')
HEADS = ('actor.', 'critic.', 'delivery_critic.')

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write(path, value):
    with path.open('x') as handle:
        json.dump(value, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write('\n')

def main():
    need(__debug__, 'Python optimization is not permitted')
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir()
    sources = args.output / 'source-evidence'
    sources.mkdir()
    records = {}

    def original(path, expected=None):
        need(path.is_file() and not path.is_symlink(), 'Missing or aliased original file')
        data = path.read_bytes()
        digest = sha(data)
        need(expected is None or digest == expected, 'Original source/evidence hash changed: ' + str(path))
        records[str(path)] = {'bytes': len(data), 'sha256': digest}
        return data

    source_rows = []
    source_sets = [
        ('study', STUDY / 'candidate', 'SOURCE_MANIFEST.json',
         'a5a917d63b7584baa67efe8678b8316f2bdf4d7da1496201220f9d80fdaeae5f',
         ['rr_training_case.py', 'study_runner.py', 'train_state.py', 'study_admission.py']),
        ('training', TRAIN, 'SOURCE_MANIFEST.json',
         'cb5cefaf269814ce595b644c35b9da1a3272965960ed5bb040b2a013309f130d', ['experiment.py']),
        ('numerical', PARENT, 'NUMERICAL_SOURCE_MANIFEST.json',
         'a48728f2f56c1599d4b5f312a7cc62d1809a296a7d39e1fd96bd3bf50093799e',
         [PREFIX + x for x in ['sampled_hepta_core_v3.py', 'sampled_hepta_torch_logmass_v5.py',
          'proper_fitting_worker_v4.py', 'sampled_execution_contract_v3.py', 'sampled_model_v3.py']]),
        ('main', MAIN / 'candidate', 'SOURCE_MANIFEST.json',
         'c8824ff7e835d29f862ab7f482ce562467866b98081dcae7182cb7029d06bbbe',
         ['main_gate.py', 'main_lifecycle.py', 'qualified_source/frozen_gate/gate_callback.py',
          'qualified_source/frozen_gate/split_stream/rr_tree.py',
          'qualified_source/frozen_gate/split_stream/live_tree.py'])]
    for label, root, name, digest, members in source_sets:
        manifest_data = original(root / name, digest)
        declared = json.loads(manifest_data)['files']
        if isinstance(declared, list):
            declared = {row['path']: row['sha256'] for row in declared}
        dest = sources / label
        dest.mkdir()
        (dest / name).write_bytes(manifest_data)
        for member in members:
            record = declared[member]
            expected = record if isinstance(record, str) else record['sha256']
            data = original(root / member, expected)
            target = dest / member
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            source_rows.append({'group': label, 'member': member, 'sha256': sha(data)})

    import torch
    torch.set_num_threads(1)
    rng_before = torch.get_rng_state().clone()
    started, cpu = time.perf_counter(), time.process_time()
    aggregates, admissions, main_execution = {}, [], []

    def bytes_from(root, inventory, name):
        spec = inventory['files'][name]
        data = original(root / name, spec['sha256'])
        need(len(data) == spec['bytes'], 'Original inventory size changed')
        return data

    def scan(root, inventory, names, label, expected_count):
        need(len(names) == expected_count, 'Original CORE population changed: ' + label)
        counts = Counter()
        profiles, methods = Counter(), Counter()
        for name in names:
            need(name.endswith('/CORE.pt') and ('case-' in name or 'block-' in name),
                 'Only retained forward packets are admissible')
            payload = torch.load(io.BytesIO(bytes_from(root, inventory, name)), map_location='cpu', weights_only=True)
            auxiliary = payload['auxiliary']
            need(auxiliary['profile'] == PROFILE, 'Core profile differs')
            need(torch.is_tensor(auxiliary['kernel_log_mass'])
                 and bool(torch.isfinite(auxiliary['kernel_log_mass']).all()), 'Missing finite retained H mass')
            profiles[auxiliary['profile']] += 1
            counts['core_packets'] += 1
            for trace in auxiliary['trace']:
                counts['layer_traces'] += 1
                need(trace['training_gradient_representation_available'] is True,
                     'A retained trace used the no-grad law')
                counts['training_gradient_representation_available_true'] += 1
                mass = trace['observed_global_hit_log_mass']
                need(torch.is_tensor(mass) and bool(torch.isfinite(mass).all()), 'Retained full log mass missing')
                active = trace['active']
                method = trace['transport_method']
                need(active.dtype == torch.bool and method.dtype == torch.int64, 'Trace dtype differs')
                for code, count in zip(*torch.unique(method[active], return_counts=True), strict=True):
                    value = int(code)
                    need(value in (0, 1, 2), 'An active coordinate used inference/ordinary transport')
                    methods[str(value)] += int(count)
                need(bool((method[~active] == -2).all()), 'Inactive method marker changed')
                counts['active_coordinates'] += int(active.sum())
                counts['inactive_coordinates'] += int((~active).sum())
                need(bool(torch.isfinite(trace['transport_analytic_error']).all()), 'Nonfinite stored analytic error')
                counts['roundoff_certified_false'] += int(trace['roundoff_certified'] is False)
        aggregates[label] = {'counts': dict(counts), 'profiles': dict(profiles), 'active_transport_methods': dict(methods)}

    old_expected = 0
    for model in MODELS:
        for shard in (0, 1):
            root = STUDY / 'blocks' / 'CONFIRMATION' / model / str(shard)
            inventory = json.loads(original(root / 'ALL_FILES.json'))
            result = json.loads(bytes_from(root, inventory, 'RESULTS.json'))
            admission = json.loads(bytes_from(root, inventory, 'ADMISSION.json'))
            need(result['status'] == 'complete_registered_NDU_CONFIRMATION_block'
                 and result['actual_autograd_calls'] == result['actual_optimizer_updates'] == 0
                 and len(result['cases']) == 60, 'Original confirmation block incomplete')
            order = admission['parameter_order']
            need(len(order) == 55 and len(set(order)) == 55 and not any(x.startswith(HEADS) for x in order),
                 'Original requires-grad generator membership differs')
            admissions.append({'model': model, 'shard': shard, 'parameter_order': order,
                 'admission_sha256': records[str(root / 'ADMISSION.json')]['sha256'],
                 'result_sha256': records[str(root / 'RESULTS.json')]['sha256'],
                 'model_sha256': result['model_sha256'], 'source_pins': result['source_pins']})
            names = sorted(x for x in inventory['files'] if x.endswith('/CORE.pt'))
            expected = result['counts']['shared']
            old_expected += expected
            scan(root, inventory, names, model + '/' + str(shard), expected)

    root = MAIN / 'output'
    inventory = json.loads(original(root / 'ALL_FILES.json',
        '1185f007aefc7c0b17cbcbca1ecddb0317b41739dcae28323a3761930db8bbb7'))
    result = json.loads(bytes_from(root, inventory, 'RESULTS.json'))
    names = sorted(x for x in inventory['files'] if x.endswith('/CORE.pt'))
    scan(root, inventory, names, 'primary_joint_gate', 14672)
    block_names = sorted(x for x in inventory['files'] if x.endswith('/ACTUAL_BLOCK.json'))
    need(len(block_names) == 541, 'Original successful primary block population differs')
    parameter_signatures = {}
    for name in block_names:
        block = json.loads(bytes_from(root, inventory, name))
        for arm, execution in block['unchanged_execution'].items():
            metadata = execution['parameter_metadata']
            order = [n for n, row in metadata.items() if row['requires_grad']]
            need(len(order) == 55 and set(order) == set(admissions[0]['parameter_order'])
                 and all(row['requires_grad'] is (not n.startswith(HEADS)) for n, row in metadata.items()),
                 'Main execution requires-grad pattern differs from old confirmation')
            need(all(row['training'] is False for row in execution['modules'].values()),
                 'Main model eval mode differs')
            stable = {'config': execution['config'], 'parameter_metadata': metadata,
                      'module_training': {n: row['training'] for n, row in execution['modules'].items()}}
            signature = sha(json.dumps(stable, sort_keys=True, separators=(',', ':')).encode())
            if arm not in parameter_signatures:
                parameter_signatures[arm] = {'sha256': signature, 'snapshot': stable}
            need(signature == parameter_signatures[arm]['sha256'], 'Main execution config changed between blocks')
            main_execution.append({'block': name, 'arm': arm, 'signature_sha256': signature})
    need(torch.equal(torch.get_rng_state(), rng_before), 'Readback changed global RNG')
    with gzip.open(args.output / 'INPUT_FILES.json.gz', 'xt') as handle:
        json.dump(records, handle, sort_keys=True, allow_nan=False)
    receipt = {'schema': 'hepta.original-confirmation-and-primary-grad-law-readback.v1',
       'status': 'passed', 'source_files': source_rows, 'old_confirmation_admissions': admissions,
       'trace_population': aggregates, 'main_execution_snapshots': parameter_signatures,
       'main_execution_snapshots_checked': len(main_execution),
       'old_core_packets': old_expected, 'main_core_packets': len(names),
       'global_rng_unchanged': True, 'model_constructed': False, 'forward_calls': 0,
       'autograd_calls': 0, 'optimizer_updates': 0, 'checkpoint_payloads_loaded': 0,
       'interpretation': 'Both observed populations used the gradient-enabled frozen v5 forward law. Neither uses the new common-primal profile.',
       'compute_derivatives': 'The frozen v5 API has no optional compute_derivatives switch; _BridgeImplicit.forward computes and validates score and transport before returning even when no later autograd call is made.',
       'saved_tensor_requires_grad': 'save_tensors detaches clones; saved tensor flags are not treated as original live graph flags.',
       'unresolved': 'No causal explanation of sampled-minus-RB gap follows from this trace audit.',
       'wall_seconds': time.perf_counter()-started, 'cpu_seconds': time.process_time()-cpu,
       'input_inventory_sha256': sha((args.output / 'INPUT_FILES.json.gz').read_bytes())}
    write(args.output / 'RESULT.json', receipt)
    print(json.dumps({'status': 'passed', 'old_core_packets': old_expected, 'main_core_packets': len(names),
       'result_sha256': sha((args.output / 'RESULT.json').read_bytes())}, sort_keys=True))

if __name__ == '__main__':
    main()
