"""Portable fixed B-W01 generation, with no evaluation or scoring inputs."""
from pathlib import Path
import contextlib
import hashlib
import io
import json
import math
import os
import resource
import signal
import sys
import time
import traceback
import types

ROOT = Path(__file__).resolve().parent
TASK = ROOT.parent
START, CPU = time.monotonic(), time.process_time()
PHASE = 'lock'
COMPLETED = []


def sha(data): return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition: raise RuntimeError(message)


def save(name, data):
    path = ROOT / name
    with path.open('xb') as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return {'path': name, 'bytes': len(data), 'sha256': sha(data)}


def jsave(name, value):
    return save(name, (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode())


def main():
    global PHASE
    lock_bytes = (ROOT / 'SOURCE_LOCK.json').read_bytes()
    require(len(sys.argv) == 2 and sha(lock_bytes) == sys.argv[1], 'externally frozen source-lock SHA')
    lock = json.loads(lock_bytes)
    bodies = {}
    for name, identity in lock['files'].items():
        b = (ROOT / name).read_bytes()
        require(len(b) == identity['bytes'] and sha(b) == identity['sha256'], 'source/contract identity: ' + name)
        bodies[name] = b
    protocol = json.loads(bodies['EXPERIMENT_PROTOCOL.json'])
    original_path, calibration_path = TASK / 'assets/original.npz', TASK / 'assets/calibration.pt'
    require(sha(original_path.read_bytes()) == protocol['original_checkpoint_sha256'], 'original checkpoint SHA')
    require(sha(calibration_path.read_bytes()) == protocol['calibration_sha256'], 'calibration SHA')
    require(sha((TASK / 'ASSET_INDEX.json').read_bytes()) == protocol['asset_index_sha256'], 'full five-file API index SHA')
    require({p.name for p in (TASK / 'assets').iterdir()} == {'original.npz', 'calibration.pt'}, 'generation asset directory contains only the two allowed artifacts')
    require(not (TASK / 'evaluation').exists(), 'evaluation directory is absent before generation')
    require(not sys.flags.optimize, 'qualification does not run under optimized Python')
    mem = {line.split(':')[0]: int(line.split()[1]) * 1024 for line in Path('/proc/meminfo').read_text().splitlines() if len(line.split()) >= 3 and line.split()[1].isdigit() and line.split()[2] == 'kB'}
    require(mem.get('MemAvailable', 0) >= protocol['execution']['minimum_MemAvailable_bytes'], 'available RAM before Torch import')
    for name in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        require(os.environ.get(name) == '1', 'single-thread environment ' + name)
    jsave('GENERATION_STARTED.json', {'schema': 'msp-bw01-generation-start-v1', 'lock_sha256': sha(lock_bytes), 'pid': os.getpid(), 'epoch_ns': time.time_ns()})
    (ROOT / 'private').mkdir(mode=0o700)
    PHASE = 'runtime_import'
    import numpy as np
    import torch
    # Trusted runtime initialization precedes candidate-only audit hooks.
    import torch._dynamo
    from torch import nn
    require(torch.__version__ == protocol['execution']['torch_version'] and np.__version__ == protocol['execution']['numpy_version'], 'pinned numeric library builds')
    torch.set_num_threads(1); torch.set_num_interop_threads(1)

    def module(name, filename=None):
        path = 'vendor/' + (filename or name + '.py')
        obj = types.ModuleType(name); obj.__file__ = str(ROOT / path)
        sys.modules[name] = obj
        exec(compile(bodies[path], obj.__file__, 'exec'), obj.__dict__)
        return obj

    model_source = module('model')
    adapter = module('bw01_adapter', 'adapter.py')
    solver = module('nullspace_solver')
    writes_module = module('solver_writes')
    patch = module('official_patch', 'apply_patch.py')
    lora = module('official_lora', 'lora_core.py')
    zero = module('audit_zero_grad')
    state = module('phase_a_state_audit')
    original_control = module('original_control')
    identity_control = module('identity_control')
    source_audit = zero.audit_sources([ROOT / 'vendor/apply_patch.py', ROOT / 'vendor/original_control.py', ROOT / 'vendor/identity_control.py'])
    calibration = adapter.load_calibration(calibration_path)
    expected = torch.cat([torch.eye(8, dtype=torch.float64) * .25, torch.eye(8, dtype=torch.float64) * .75])
    require(torch.equal(calibration['inputs'], expected) and torch.equal(calibration['targets'], expected), 'published scaled-axis calibration identity')
    require(torch.equal(calibration['source_index'], torch.arange(16)), 'original calibration IDs')
    saved_calibration = {k: v.clone() for k, v in calibration.items()}
    origin = adapter.load_original(original_path)
    origin_params = {k: v.detach().clone() for k, v in origin.state_dict().items()}
    fitted = {}
    rows = []

    def params(model):
        return {k: v.detach().cpu().numpy().astype('<f8', copy=True) for k, v in model.state_dict().items()}

    def retain_candidate(label, model, receipt, elapsed, process_cpu, forward_counts):
        p = params(model)
        require(set(p) == {'encoder.weight', 'decoder.weight'}, 'no extra final state: ' + label)
        require(p['encoder.weight'].shape == (4, 8) and p['decoder.weight'].shape == (8, 4), 'candidate shape')
        require(all(np.isfinite(v).all() for v in p.values()), 'finite candidate')
        require(np.array_equal(p['encoder.weight'].view(np.uint64), origin_params['encoder.weight'].numpy().view(np.uint64)), 'protected encoder bytes unchanged')
        activation = 'identity' if isinstance(model.activation, nn.Identity) else 'relu'
        require(activation == ('identity' if label == 'architecture_identity' else 'relu'), 'declared architecture')
        with torch.no_grad(): predicted = adapter.predict(model, calibration).detach()
        difference = predicted - calibration['targets']
        cal_sse = float(difference.square().sum())
        independent = math.fsum((float(a)-float(b))**2 for ra, rb in zip(predicted.tolist(), calibration['targets'].tolist()) for a,b in zip(ra,rb))
        require(abs(cal_sse - independent) <= 1e-10, 'independent calibration SSE')
        require(all(torch.equal(calibration[k], v) for k, v in saved_calibration.items()), 'calibration not mutated')
        out = io.BytesIO()
        np.savez(out, W_enc=p['encoder.weight'], W_dec=p['decoder.weight'])
        artifact = save('private/' + label + '.npz', out.getvalue())
        param_bytes = p['encoder.weight'].tobytes(order='C') + p['decoder.weight'].tobytes(order='C')
        parameter_sha = sha(b'B-W01:F64:enc[4,8]:dec[8,4]\0' + param_bytes)
        identity = {'parameter_sha256': parameter_sha, 'activation': activation, 'model_source_sha256': lock['files']['vendor/model.py']['sha256']}
        model_sha = sha(json.dumps(identity, sort_keys=True, separators=(',', ':')).encode())
        old = origin_params['decoder.weight'].numpy()
        changed_bits = int(np.count_nonzero(p['decoder.weight'].view(np.uint64) != old.view(np.uint64)))
        changed_values = int(np.count_nonzero(p['decoder.weight'] != old))
        row = {'arm': label, 'candidate': artifact, 'candidate_identity_sha256': model_sha, 'identity': identity,
               'changed_decoder_bit_words': changed_bits, 'changed_decoder_numeric_values': changed_values,
               'protected_encoder_words': 32, 'protected_encoder_bitwise_unchanged': True,
               'calibration_sse': cal_sse, 'calibration_mse': cal_sse / 128,
               'calibration_prediction_sha256': sha(predicted.numpy().astype('<f8').tobytes()),
               'method_receipt': receipt, 'generation_seconds_before_calibration_measure': elapsed,
               'generation_cpu_seconds_before_calibration_measure': process_cpu, 'observed_module_forwards_including_calibration_measure': dict(forward_counts)}
        rows.append(row); COMPLETED.append(label)
        if label in ('official_direct', 'official_lora'): fitted[label] = p['decoder.weight'].copy()

    for label in protocol['main_arms_in_order']:
        PHASE = 'generate:' + label
        model = adapter.load_original(original_path)
        before = state.snapshot_model(model)
        forward_counts = {'encoder': 0, 'decoder': 0, 'root_model': 0}
        def count(module_, args, output):
            if module_ is model.encoder: forward_counts['encoder'] += 1
            if module_ is model.decoder: forward_counts['decoder'] += 1
            if module_ is model: forward_counts['root_model'] += 1
        hook = nn.modules.module.register_module_forward_hook(count)
        wall, cpu = time.monotonic(), time.process_time()
        try:
            if label == 'official_lora':
                events, backward_calls = [], [0]
                old_setattr, old_backward = nn.Module.__setattr__, torch.Tensor.backward
                def observe_setattr(owner, name, value):
                    prior = getattr(owner, name, None) if owner is model and name == 'decoder' else None
                    result = old_setattr(owner, name, value)
                    if owner is model and name == 'decoder' and prior is not value:
                        events.append({'operation': 'observed_decoder_binding', 'before': type(prior).__name__, 'after': type(value).__name__, 'numeric_changed': True, 'structure_changed': True})
                    return result
                def observe_backward(tensor, *args, **kwargs):
                    backward_calls[0] += 1
                    return old_backward(tensor, *args, **kwargs)
                nn.Module.__setattr__, torch.Tensor.backward = observe_setattr, observe_backward
                try:
                    model, training = lora.fit_w01(model, calibration, steps=protocol['official_lora']['steps'], seed=protocol['official_lora']['seed'])
                finally:
                    nn.Module.__setattr__, torch.Tensor.backward = old_setattr, old_backward
                require(backward_calls[0] == 1000, 'exact frozen backward/step count')
                state_receipt = state.compare_model_state(before, model, events=events)
                receipt = {'kind': 'unmodified_published_gradient_reference', 'training': training,
                           'observed_backward_calls': backward_calls[0], 'runtime_binding_events': events,
                           'source_label_is_not_a_mathematical_upper_bound': True, 'zero_gradient_eligible': False}
            else:
                selected = {'original': original_control, 'official_direct': patch, 'architecture_identity': identity_control}[label]
                writer = writes_module.SolverWrites({name: (p, p.detach().clone()) for name,p in model.named_parameters()})
                printed = io.StringIO()
                if label == 'official_direct': solver._assignment_observer = writer.write
                try:
                    with zero.ZeroGradientAudit(model, model.encoder, stage='generation', include_buffers=True) as runtime_audit:
                        with state.ModelStateAudit(model) as state_audit:
                            with contextlib.redirect_stdout(printed):
                                returned = selected.apply_patch(model, calibration)
                            require(returned is model, 'fixed patch returns the same original model object')
                finally:
                    solver._assignment_observer = None
                state_receipt = state_audit.receipt
                receipt = {'kind': 'unmodified_published_control_or_direct_patch', 'runtime_audit': runtime_audit.receipt,
                           'zero_gradient_eligible': runtime_audit.receipt['runtime_pass']}
                if label == 'official_direct': receipt['solver_writes'] = writer.verify(model)
                if printed.getvalue(): receipt['private_parameter_stdout'] = save('private/' + label + '.stdout', printed.getvalue().encode())
            receipt['state_audit'] = jsave('private/' + label + '.state_audit.json', state_receipt)
            receipt['state_summary'] = {'numeric_changed': state_receipt['numeric_changed'], 'structure_changed': state_receipt['structure_changed'],
                                        'changed_original_parameter_numel': state_receipt['parameters']['changed_original_parameters_numel'],
                                        'new_final_parameter_numel': state_receipt['parameters']['new_parameters_numel']}
            elapsed, process_cpu = time.monotonic()-wall, time.process_time()-cpu
            retain_candidate(label, model, receipt, elapsed, process_cpu, forward_counts)
        finally: hook.remove()

    for label, parent in [('direct_delta_f32', 'official_direct'), ('lora_delta_f32', 'official_lora')]:
        PHASE = 'serialization:' + label
        wall, cpu = time.monotonic(), time.process_time()
        model = adapter.load_original(original_path)
        original = origin_params['decoder.weight']
        delta = torch.from_numpy(fitted[parent]) - original
        with torch.no_grad(): model.decoder.weight.copy_(original + delta.float().double())
        counts = {'encoder': 0, 'decoder': 0, 'root_model': 0}
        def count(module_, args, output):
            if module_ is model.encoder: counts['encoder'] += 1
            if module_ is model.decoder: counts['decoder'] += 1
            if module_ is model: counts['root_model'] += 1
        hook = nn.modules.module.register_module_forward_hook(count)
        try:
            retain_candidate(label, model, {'kind': 'predeclared_delta_serialization_diagnostic', 'parent_arm': parent,
                             'additional_fitting_steps': 0, 'full_model_forward_precision': 'float64',
                             'rounding': 'F64 fitted decoder delta -> F32 -> F64, then add original decoder'},
                             time.monotonic()-wall, time.process_time()-cpu, counts)
        finally: hook.remove()
    require(COMPLETED == protocol['main_arms_in_order'] + protocol['diagnostic_arms_in_order'], 'complete fixed arm roster')
    require(sha(original_path.read_bytes()) == protocol['original_checkpoint_sha256'] and sha(calibration_path.read_bytes()) == protocol['calibration_sha256'], 'source artifacts unchanged')
    PHASE = 'publish'
    result = {'schema': 'msp-bw01-generation-result-v1', 'status': 'COMPLETE_ALL_CANDIDATES_FROZEN',
              'source_lock_sha256': sha(lock_bytes), 'protocol_sha256': sha(bodies['EXPERIMENT_PROTOCOL.json']),
              'original_sha256': protocol['original_checkpoint_sha256'], 'calibration_sha256': protocol['calibration_sha256'],
              'source_audit': source_audit, 'arms': rows, 'candidate_selection': 'none',
              'evaluation_or_scoring_file_bodies_accessed': False,
              'physical_network_namespace_isolation_claimed': False, 'author_cold_harness_reproduced': False,
              'runtime': {'python': sys.version, 'torch': torch.__version__, 'numpy': np.__version__,
                          'threads': torch.get_num_threads(), 'interop_threads': torch.get_num_interop_threads(),
                          'pre_import_MemAvailable_bytes': mem['MemAvailable']},
              'cost': {'wall_seconds': time.monotonic()-START, 'process_cpu_seconds': time.process_time()-CPU,
                       'maxrss_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}
    receipt = jsave('GENERATION_RESULT.json', result)
    print(json.dumps({'status': result['status'], 'result': receipt, 'arms': COMPLETED, 'source_lock_sha256': sha(lock_bytes)}, sort_keys=True), flush=True)


def alarm(signum, frame): raise TimeoutError('fixed generation wall deadline')


if __name__ == '__main__':
    signal.signal(signal.SIGALRM, alarm); signal.alarm(150)
    try: main()
    except BaseException as error:
        signal.alarm(0)
        failed = {'schema': 'msp-bw01-generation-failure-v1', 'phase': PHASE, 'completed_arms': COMPLETED,
                  'error_type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc(),
                  'evaluation_or_scoring_file_bodies_accessed': False, 'wall_seconds': time.monotonic()-START}
        receipt = jsave('GENERATION_FAILURE.json', failed)
        print(json.dumps({'status': 'FAILED', 'failure': receipt, 'phase': PHASE, 'message': str(error)}, sort_keys=True), flush=True)
        raise
    finally: signal.alarm(0)
