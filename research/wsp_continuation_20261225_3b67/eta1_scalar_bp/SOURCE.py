"""Frozen scalar CE/margin backprop comparison after the eta1 exact repair.

No encoder, LP, DP, new world, native call or production update. One already
published exact constructor is retimed with identical verification, and every
fixed BP checkpoint is kept, including failures.
"""
import os
for _key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[_key] = '1'
import argparse
from fractions import Fraction as F
import hashlib
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import platform
import resource
import signal
import struct
import sys
import time
import traceback


def need(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path, expected):
    raw = Path(path).read_bytes()
    need(pin(raw) == expected, 'input pin: ' + str(path))
    return raw


def module(path, name):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def clock():
    return time.process_time(), time.monotonic()


def elapsed(start):
    return {'CPU_seconds': time.process_time()-start[0], 'wall_seconds': time.monotonic()-start[1]}


def save(root, name, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
    need(len(raw) < 8*1024**2, 'single artifact limit')
    with (root/name).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    (root/name).chmod(0o600)
    return {'file': name, **pin(raw)}


def main(options):
    total = clock()
    protocol_raw = Path(options.protocol).read_bytes()
    p = json.loads(protocol_raw)
    root = Path(options.output)
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    result = {'schema': 'hepta.eta1-scalar-bp-result.v1', 'completed': False,
        'status': 'running', 'protocol': pin(protocol_raw), 'source': pin(Path(__file__).read_bytes()),
        'new_encoder_calls': 0, 'new_LP_calls': 0, 'new_DP_calls': 0, 'new_native_calls': 0,
        'new_worlds': 0, 'model_backward_calls': 0, 'training_loss_forwards': 0,
        'production_adoption': False, 'old_analytic_parameters_changed': False,
        'optimizer_arms': [], 'checkpoint_checks': []}
    save(root, 'PROTOCOL.json', p)
    limits = p['limits']
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (limits['CPU_soft_seconds'], limits['CPU_hard_seconds']))
    resource.setrlimit(resource.RLIMIT_AS, (limits['memory_max_bytes'],)*2)
    def deadline(_signal, _frame):
        raise TimeoutError('fixed wall time limit')
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(limits['wall_seconds'])
    try:
        imports = clock()
        import numpy as np
        import torch
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.use_deterministic_algorithms(True)
        result['cold_dependency_import_and_thread_setup'] = elapsed(imports)
        result['environment'] = {'Python': platform.python_version(), 'executable': sys.executable,
            'NumPy': np.__version__, 'Torch': torch.__version__, 'device': 'cpu',
            'dtype': 'float64', 'torch_threads': torch.get_num_threads(),
            'interop_threads': torch.get_num_interop_threads(), 'platform': platform.platform()}
        setup = clock()
        files = {name: read(Path(options.input)/name, expected) for name, expected in p['inputs'].items()}
        reference = json.loads(files['eta1_science_result'])
        fixture = json.loads(files['fixture_manifest'])
        terminal = {entry['node']: entry for entry in json.loads(files['terminal_check'])}
        need(reference['selected']['parameters'] == pin(files['fixed_analytic_parameters']), 'fixed analytic identity')
        exact = module(Path(options.input)/'eta1_source', 'bp_frozen_eta1')
        support = module(Path(options.input)/'support_source', 'bp_frozen_support')
        policy = module(Path(options.input)/'policy_source', 'bp_frozen_policy')
        codec = module(Path(options.input)/'codec_source', 'bp_frozen_codec')
        entries = [entry for entry in fixture['rows'] if entry['arm'] == 'eta1_selected_bias']
        need([entry['node'] for entry in entries] == [2, 9, 23, 66, 149, 389, 391, 392], 'fixed ordered support')
        rows = []
        for entry in entries:
            phi = np.frombuffer(bytes.fromhex(entry['phi_f64le_hex']), dtype='<f8').copy()
            base = np.frombuffer(bytes.fromhex(entry['base_f64le_hex']), dtype='<f8').copy()
            mask = [bool(entry['mask_u8'] & (1 << action)) for action in range(6)]
            need(phi.shape == (53,) and base.shape == (6,) and phi[48] == 1 and mask[entry['target_action']], 'row shape/label')
            posterior = F(terminal[entry['node']]['posterior'])
            g = float(2*posterior-1)
            need(base[0] == 0 and base[4] == -g-float(phi[51]) and base[5] == g-float(phi[51]), 'actual decoder binding')
            rows.append({'node': entry['node'], 'state': entry['physical_state'], 'tick': entry['tick'],
                'target': entry['target_action'], 'posterior': posterior, 'phi': phi, 'base': base, 'mask': mask})
        radius, reserve = F(p['radius']), F(1, 2**32)
        fixed_checks, variable_pairs = [], []
        for index, row in enumerate(rows):
            target = row['target']
            for other, legal in enumerate(row['mask']):
                if not legal or other == target:
                    continue
                coefficient = int(target == 2)-int(other == 2)
                if coefficient:
                    variable_pairs.append((index, target, other))
                else:
                    margin = F(float(row['base'][target]))-F(float(row['base'][other]))
                    strict = other < target
                    need(margin > 0 if strict else margin >= 0, 'fixed comparison infeasible')
                    fixed_checks.append({'node': row['node'], 'other': other, 'strict': strict, 'margin': str(margin)})
        need(len(variable_pairs) > 0, 'empty scalar training problem')
        result['comparison_scope'] = {'fixed_comparisons': len(fixed_checks), 'adjustable_comparisons': len(variable_pairs), 'rows': len(rows)}
        result['fixed_comparisons'] = save(root, 'FIXED_COMPARISONS.json', fixed_checks)
        result['input_binding_and_setup'] = elapsed(setup)

        def qualify(label, value):
            parameters = np.zeros((3, 53), dtype='<f8')
            parameters[1, 48] = float(value)
            started = clock()
            check, scores, raw = support.candidate_check(np, policy, codec, parameters, rows, radius)
            check['verification_timing'] = elapsed(started)
            check['label'] = label
            check['bias'] = str(F(float(parameters[1, 48])))
            check['parameters_file'] = save(root, label+'.f64le', raw)
            check['scores_file'] = save(root, label+'_SCORES.private.json', scores)
            check['source_PMF_identity_by_action_induction'] = bool(check['accepted'])
            check['PMF_scope'] = 'Only with original K, both frozen laws, same positive support, transitions and fees; no off-support or physical cost claim'
            return check, raw

        construction = clock()
        direct_value, certificate = exact.scalar_read(rows, radius, reserve)
        direct_time = elapsed(construction)
        need(direct_value is not None, 'fixed exact constructor unexpectedly empty')
        direct_check, raw = qualify('direct_reference', direct_value)
        need(raw == files['fixed_analytic_parameters'] and direct_check['accepted'], 'direct reference differs from published candidate')
        result['direct_reference'] = {'construction_timing': direct_time, 'qualification': direct_check,
            'certificate': save(root, 'DIRECT_INTERVAL.json', certificate), 'same_published_parameter_bytes': True}

        base = torch.tensor(np.stack([row['base'] for row in rows]), dtype=torch.float64, device='cpu')
        mask = torch.tensor([row['mask'] for row in rows], dtype=torch.bool, device='cpu')
        targets = torch.tensor([row['target'] for row in rows], dtype=torch.long, device='cpu')
        read_column = torch.zeros_like(base)
        read_column[:, 2] = 1
        pair_rows, pair_target, pair_other = [torch.tensor(values, dtype=torch.long) for values in zip(*variable_pairs)]
        optimizer_config = p['optimizer']
        for arm in p['arms']:
            label = arm['label']
            initialized = clock()
            bias = torch.nn.Parameter(torch.tensor(0., dtype=torch.float64, device='cpu'))
            optimizer = torch.optim.Adam([bias], lr=float(F(optimizer_config['learning_rate'])),
                betas=tuple(float(F(v)) for v in optimizer_config['betas']), eps=float(F(optimizer_config['eps'])),
                weight_decay=0., amsgrad=False, foreach=False, fused=False)
            arm_report = {'label': label, 'setup_timing': elapsed(initialized), 'initial_bias': '0',
                'trace': [], 'checkpoint_labels': [], 'training_timing': {'CPU_seconds': 0., 'wall_seconds': 0.}}
            result['optimizer_arms'].append(arm_report)
            for step in range(1, p['max_steps_each']+1):
                training = clock()
                optimizer.zero_grad(set_to_none=True)
                scores = base + bias*read_column
                if label == 'adam_ce':
                    loss = torch.nn.functional.cross_entropy(scores.masked_fill(~mask, -torch.inf), targets, reduction='mean')
                else:
                    need(label == 'adam_margin', 'unregistered loss')
                    margins = scores[pair_rows, pair_target]-scores[pair_rows, pair_other]
                    loss = torch.relu(float(reserve)-margins).square().mean()
                result['training_loss_forwards'] += 1
                need(bool(torch.isfinite(loss).item()), 'nonfinite training loss')
                before, loss_value = float(bias.detach().item()), float(loss.detach().item())
                loss.backward()
                result['model_backward_calls'] += 1
                gradient = float(bias.grad.detach().item())
                need(bool(torch.isfinite(bias.grad).item()), 'nonfinite scalar gradient')
                optimizer.step()
                with torch.no_grad():
                    bias.clamp_(min=-float(radius), max=float(radius))
                value = float(bias.detach().item())
                measured = elapsed(training)
                for metric in measured:
                    arm_report['training_timing'][metric] += measured[metric]
                arm_report['trace'].append({'step': step, 'loss_before_update': loss_value,
                    'gradient': gradient, 'bias_before': str(F(before)), 'bias_after': str(F(value))})
                if step in p['checkpoint_steps']:
                    checkpoint = {'step': step, 'cumulative_training_timing': dict(arm_report['training_timing'])}
                    for representation, number in (('f64', F(value)), ('q48', F(round(F(value)*2**48), 2**48))):
                        key = label+'_step%02d_' % step + representation
                        check, _ = qualify(key, number)
                        check['arm'], check['step'], check['representation'] = label, step, representation
                        check['cumulative_training_timing'] = dict(arm_report['training_timing'])
                        result['checkpoint_checks'].append(check)
                        checkpoint[representation] = key
                    arm_report['checkpoint_labels'].append(checkpoint)
        result['counts'] = dict(support.COUNTS)
        need(result['model_backward_calls'] == 128 and result['training_loss_forwards'] == 128, 'fixed update budget')
        need(len(result['checkpoint_checks']) == 16, 'all fixed checkpoint representations kept')
        need(result['counts']['new_original_risk159_action_calls'] == 136, 'identical complete qualification count')
        result['accepted_checkpoint_representations'] = sum(check['accepted'] for check in result['checkpoint_checks'])
        result['completed'], result['status'] = True, 'fixed_scalar_comparison_completed'
        result['universal_optimizer_superiority_claim'] = False
        result['failed_checkpoint_PMFs_or_J'] = 'not evaluated or inherited'
    except Exception as error:
        result['status'] = 'failed'
        result['error'] = {'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()}
    finally:
        signal.alarm(0)
        result['total_before_final_serialization'] = elapsed(total)
        result['max_RSS_KiB'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        save(root, 'RESULT.json', result)
        summary = {key: result.get(key) for key in ('completed', 'status', 'model_backward_calls',
            'accepted_checkpoint_representations', 'counts', 'total_before_final_serialization', 'error')}
        save(root, 'SUMMARY.json', summary)
        print(json.dumps(summary, sort_keys=True), flush=True)
    if not result['completed']:
        raise SystemExit(1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for argument in ('protocol', 'input', 'output'):
        parser.add_argument('--'+argument, required=True)
    main(parser.parse_args())
