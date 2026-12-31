"""Finite official WSP-compiler audit after lost temporary evidence.

This is a new run, not a reconstruction of the missing original raw results.
Only control-policy compilation, pruning and splicing are executed.
"""
import ast
import hashlib
import importlib.util
import itertools
import json
import os
from pathlib import Path
import platform
import sys
import time

os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
os.environ.setdefault('OMP_NUM_THREADS', '1')
sys.dont_write_bytecode = True
import numpy as np
import torch
import torch.nn as nn

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'upstream'))
import wsp_compiler as wsp
torch.set_num_threads(1)
torch.set_grad_enabled(False)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    with path.open('x') as target:
        json.dump(value, target, sort_keys=True, indent=2)
        target.write('\n')


def strict_policy(x):
    if x[0] > 0.5:
        return {0: 10.0, 1: 0.0}
    return {0: 0.0, 1: 10.0}


def inclusive_policy(x):
    if x[0] >= 0.5:
        return {0: 10.0, 1: 0.0}
    return {0: 0.0, 1: 10.0}


def brake_policy(x):
    if x[0] < 0.2:
        if x[1] > 0.7:
            return {0: 40.0, 1: -40.0, 2: -40.0}
    return {}


def net(bias, activation=None, gain=1e9):
    model = nn.Sequential(nn.Linear(1, 1, dtype=torch.float64),
                          nn.ReLU() if activation is None else activation,
                          nn.Linear(1, 1, dtype=torch.float64))
    model[0].weight.zero_()
    model[0].bias.fill_(bias)
    model[2].weight.fill_(gain)
    model[2].bias.zero_()
    return model


def forward(weights, inputs):
    h1 = np.maximum(0.0, inputs @ weights['W1'].T + weights['b1'])
    h2 = np.maximum(0.0, h1 @ weights['W2'].T + weights['b2'])
    return h2 @ weights['W3'].T + weights['b3']


def base_weights(dead):
    rng = np.random.default_rng(123)
    w = {'W1': rng.normal(0, .35, (24, 6)).astype(np.float32),
         'b1': rng.normal(0, .15, 24).astype(np.float32),
         'W2': rng.normal(0, .35, (24, 24)).astype(np.float32),
         'b2': rng.normal(0, .15, 24).astype(np.float32),
         'W3': rng.normal(0, .35, (3, 24)).astype(np.float32),
         'b3': np.zeros(3, dtype=np.float32)}
    if dead:
        w['b1'][:6] = -12
        w['b2'][:6] = -12
    return w


def changed(a, b):
    return sum(int(np.count_nonzero(a[k] != b[k])) for k in a)


SELECTED = {
    'tests/test_use_cases.py': ['test_usecase_thermostat_hvac_controller',
                              'test_usecase_prune_then_zero_collateral_splice',
                              'test_usecase_ibp_prune_nn_sequential_and_continuous_domain'],
    'tests/test_wsp_compiler.py': ['test_plain_python_mlp_and_general_splice',
                                 'test_unified_framework_prune_dict_splice_and_fingerprint'],
}


def selected_official_tests(pruner):
    original = wsp.prune
    wsp.prune = pruner
    results = []
    try:
        for relative, names in SELECTED.items():
            path = ROOT / 'upstream' / relative
            tree = ast.parse(path.read_text(), filename=str(path))
            nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
            assert {node.name for node in nodes} == set(names)
            scope = {'np': np, 'torch': torch, 'nn': nn, 'wsp': wsp,
                     '__file__': str(path), '__name__': 'selected_official_tests'}
            exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), scope)
            for name in names:
                scope[name]()
                results.append({'file': relative, 'name': name, 'status': 'PASS'})
    finally:
        wsp.prune = original
    return results


def main():
    out = ROOT / 'recovery_r1'
    out.mkdir(exist_ok=False)
    upstream_hashes = json.loads((ROOT / 'SOURCE_HASH_VERIFICATION.json').read_text())['files']
    assert all(sha((ROOT / 'upstream' / row['path']).read_bytes()) == row['sha256'] for row in upstream_hashes)
    fixed_file = ROOT / 'fixed_upstream/wsp_compiler/static_analysis.py'
    spec = importlib.util.spec_from_file_location('fixed_prune_recovery_r1', fixed_file)
    fixed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fixed)
    original_prune = wsp.prune
    protocol = {'schema': 'hepta.wsp-compiler.finite-recovery.protocol.v1', 'run_id': 'recovery_r1',
                'upstream_commit': '90f9f4aa60c087e9e13657a148a26fc40fb9c918',
                'driver_sha256': sha(Path(__file__).read_bytes()),
                'original_static_sha256': sha((ROOT / 'upstream/wsp_compiler/static_analysis.py').read_bytes()),
                'fixed_static_sha256': sha(fixed_file.read_bytes()),
                'source_manifest_sha256': sha((ROOT / 'UPSTREAM_MANIFEST.json').read_bytes()),
                'selected_official_tests': SELECTED, 'full_pytest_suite': False,
                'positive_biases': [-1e-9, -1e-12, 0, 1e-12, 5e-10, 1e-9, 2e-9],
                'prune_uniform_samples': 512, 'prune_boolean_corners': 64,
                'off_trigger_samples': 512, 'on_trigger_samples': 128,
                'data_seed': 20261230, 'model_weight_seed': 123,
                'gradient_calls': 0, 'external_model_calls': 0,
                'real_checkpoint': False, 'historical_raw_receipts_restored': False}
    save(out / 'PROTOCOL.json', protocol)
    result = {'status': 'STARTED', 'protocol_sha256': sha((out / 'PROTOCOL.json').read_bytes()),
              'gradient_calls': 0, 'external_model_calls': 0, 'real_checkpoint': False}
    started = time.monotonic()
    try:
        x = torch.tensor([[-1.0], [0.0], [1.0]], dtype=torch.float64)
        positive = net(5e-10)
        old, old_report = original_prune(positive)
        repaired, repaired_report = fixed.prune(positive)
        before, after, corrected = positive(x), old(x), repaired(x)
        assert float((before - after).abs().max()) == .5
        assert torch.equal(before, corrected) and repaired_report['total_dead'] == 0
        result['positive_tolerance_counterexample'] = {
            'before': before.tolist(), 'upstream_after': after.tolist(), 'fixed_after': corrected.tolist(),
            'upstream_max_output_delta': .5, 'upstream_dead': old_report['total_dead'],
            'fixed_dead': repaired_report['total_dead']}

        tanh = net(-1.0, nn.Tanh(), gain=1)
        old, old_report = original_prune(tanh)
        tanh_before, tanh_after = tanh(x), old(x)
        assert float((tanh_before - tanh_after).abs().max()) > .7
        try:
            fixed.prune(tanh)
            raise AssertionError('fixed pruner unexpectedly accepted Tanh')
        except ValueError as error:
            tanh_rejection = str(error)
        result['tanh_counterexample'] = {'before': tanh_before.tolist(), 'upstream_after': tanh_after.tolist(),
                                         'upstream_max_output_delta': float((tanh_before - tanh_after).abs().max()),
                                         'fixed_rejection': tanh_rejection}

        result['bias_boundary_regression'] = []
        for bias in protocol['positive_biases']:
            model = net(bias)
            after, report = fixed.prune(model)
            delta = float((model(x) - after(x)).abs().max())
            assert delta == 0 and report['total_dead'] == int(bias <= 0)
            result['bias_boundary_regression'].append({'bias': bias, 'max_output_delta': delta,
                                                        'dead': report['total_dead']})
        result['unsupported_activation_regression'] = []
        for factory in [nn.Tanh, nn.Sigmoid, nn.LeakyReLU, nn.Identity, nn.Dropout, nn.ReLU6]:
            model = net(-1.0, factory(), gain=1)
            snapshot = {k: v.clone() for k, v in model.state_dict().items()}
            try:
                fixed.prune(model)
                raise AssertionError('unsupported architecture accepted')
            except ValueError as error:
                message = str(error)
            assert all(torch.equal(snapshot[k], v) for k, v in model.state_dict().items())
            result['unsupported_activation_regression'].append({'activation': factory.__name__,
                                                                 'rejected': True, 'source_unchanged': True,
                                                                 'message': message})

        result['official_selected_upstream'] = selected_official_tests(original_prune)
        result['official_selected_fixed'] = selected_official_tests(fixed.prune)
        strict = wsp.compile(strict_policy, d_in=1, d_out=2)
        inclusive = wsp.compile(inclusive_policy, d_in=1, d_out=2)
        inputs = np.array([[.49], [.499], [.5], [.501], [.51]], dtype=np.float32)
        strict_logits = strict(torch.from_numpy(inputs)).numpy()
        inclusive_logits = inclusive(torch.from_numpy(inputs)).numpy()
        expected_strict = np.array([max(strict_policy(row), key=strict_policy(row).get) for row in inputs])
        expected_inclusive = np.array([max(inclusive_policy(row), key=inclusive_policy(row).get) for row in inputs])
        same = all(torch.equal(v, inclusive.state_dict()[k]) for k, v in strict.state_dict().items())
        strict_mismatch = int(np.count_nonzero(strict_logits.argmax(1) != expected_strict))
        inclusive_mismatch = int(np.count_nonzero(inclusive_logits.argmax(1) != expected_inclusive))
        assert same and strict_mismatch == 1 and inclusive_mismatch == 0
        result['strict_inclusive_boundary_not_fixed'] = {'same_weight_tensors': same,
            'inputs': inputs[:, 0].tolist(), 'strict_logits': strict_logits.tolist(),
            'strict_expected_actions': expected_strict.tolist(), 'strict_mismatches': strict_mismatch,
            'inclusive_mismatches': inclusive_mismatch}

        rng = np.random.default_rng(protocol['data_seed'])
        base = base_weights(True)
        pruned, prune_report = fixed.prune(base)
        patch = wsp.compile(brake_policy, d_in=6, d_out=3)
        spliced, splice_report = wsp.splice(pruned, patch, select='min_norm')
        domain = np.concatenate([np.array(list(itertools.product([0., 1.], repeat=6)), dtype=np.float32),
                                 rng.uniform(0, 1, (512, 6)).astype(np.float32)])
        safe = rng.uniform(.3, 1., (512, 6)).astype(np.float32)
        trigger = rng.uniform(0, 1, (128, 6)).astype(np.float32)
        trigger[:, 0] = rng.uniform(0, .15, 128)
        trigger[:, 1] = rng.uniform(.8, 1, 128)
        prune_delta = float(np.max(np.abs(forward(base, domain) - forward(pruned, domain))))
        safe_delta = float(np.max(np.abs(forward(base, safe) - forward(spliced, safe))))
        trigger_success = int(np.count_nonzero(forward(spliced, trigger).argmax(1) == 0))
        assert prune_delta == safe_delta == 0 and trigger_success == 128
        total = sum(v.size for v in base.values())
        result['finite_dead_slot_splice'] = {'prune_report': prune_report, 'samples': len(domain),
            'max_prune_output_delta': prune_delta, 'safe_samples': len(safe), 'max_safe_output_delta': safe_delta,
            'trigger_samples': len(trigger), 'trigger_success': trigger_success,
            'parameters_total': total, 'original_to_pruned_changed': changed(base, pruned),
            'pruned_to_spliced_changed': changed(pruned, spliced), 'original_to_final_changed': changed(base, spliced)}
        live = base_weights(False)
        live_spliced, _ = wsp.splice(live, patch, select='min_norm')
        before, after = forward(live, safe), forward(live_spliced, safe)
        live_delta = float(np.max(np.abs(before - after)))
        assert live_delta > 1e-8
        result['live_slot_negative_control'] = {'safe_samples': len(safe), 'max_output_delta': live_delta,
            'changed_actions': int(np.count_nonzero(before.argmax(1) != after.argmax(1))),
            'changed_parameters': changed(live, live_spliced)}
        for name, weights in [('base', base), ('pruned', pruned), ('spliced', spliced)]:
            np.savez(out / (name + '.npz'), **weights)
        np.savez(out / 'finite_inputs_and_outputs.npz', domain=domain, safe=safe, trigger=trigger,
                 safe_base=forward(base, safe), safe_spliced=forward(spliced, safe),
                 live_before=before, live_after=after, strict_inputs=inputs, strict_logits=strict_logits)
        assert all(sha((ROOT / 'upstream' / row['path']).read_bytes()) == row['sha256'] for row in upstream_hashes)
        result.update(status='PASS_AUDIT_WITH_EXPECTED_UPSTREAM_COUNTEREXAMPLES', upstream_27_files_unchanged=True,
                      rigorous_outward_rounding=False, universal_method_claim=False)
    except BaseException as error:
        result.update(status='FAILED_RETAINED', error={'type': type(error).__name__, 'message': str(error)})
        raise
    finally:
        result['wall_seconds'] = time.monotonic() - started
        result['environment'] = {'python': sys.version, 'executable': sys.executable, 'numpy': np.__version__,
                                 'torch': torch.__version__, 'threads': torch.get_num_threads(),
                                 'grad_enabled': torch.is_grad_enabled(), 'platform': platform.platform()}
        save(out / 'RESULT.json', result)
        print(json.dumps({k: v for k, v in result.items() if k not in ['official_selected_upstream',
              'official_selected_fixed', 'unsupported_activation_regression', 'bias_boundary_regression']}, sort_keys=True))


if __name__ == '__main__':
    main()
