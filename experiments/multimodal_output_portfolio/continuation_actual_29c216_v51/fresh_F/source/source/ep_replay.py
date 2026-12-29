"""Separate, explicitly counted projection replay at a saved fresh encoder point.

No foundation model/tower is loaded here. The exact original final linear
weight and fixed tower outputs come from complete typed forward evidence.
All four replayed raw/unit outputs must match the original words before VJP.
This is a new numerical execution, never autograd-graph deserialization.
"""
from hashlib import sha256
import importlib.metadata
import os
from pathlib import Path
import platform
import sys

from ep_bootstrap import checked_file, make_store, parse, source_after
from ep_boundary import PARAMETER, PROFILE, canonical, decode_seed, identity, need
from ep_recording import Calls, ImmediateStore


class ReplayCalls(Calls):
    MAX_CALLS = 9
    CAPS = {'projection_replay': 4 << 20, 'pooling_replay': 65536, 'projection_vjp': 8 << 20}


def environment(root, store, check):
    dependency = root / 'dependencies' / 'encoder'
    requirement = parse(checked_file(dependency / 'ENVIRONMENT_REQUIREMENT.json'))
    lock_raw = checked_file(dependency / 'RUNTIME_LOCK.original.json')
    lock = parse(lock_raw)
    actual = {d.metadata['Name'].lower().replace('_', '-').replace('.', '-'): d.version
              for d in importlib.metadata.distributions() if d.metadata.get('Name')}
    need(platform.python_version() == lock['python'] and platform.system() == 'Linux'
         and actual == lock['packages'] and len(os.sched_getaffinity(0)) == 1,
         'Exact declared packages in the separately prepared portable CPU environment')
    from ep_environment import preparation_record
    observed_preparation = preparation_record(root, check)
    tfroot = Path(importlib.metadata.distribution('transformers').locate_file('transformers'))
    originals = {}
    for name, pin in requirement['transformers_sources'].items():
        check()
        originals[name] = checked_file(tfroot / name, pin, cap=262144)
    store.capture('projection_replay_actual_environment', {
        'lock_original': lock_raw, 'actual_packages': actual,
        'python_alias': sys.executable, 'python_resolved': str(Path(sys.executable).resolve()),
        'portable_preparation': observed_preparation, 'transformers_source_originals': originals})
    for key in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'NUMEXPR_NUM_THREADS',
                'VECLIB_MAXIMUM_THREADS', 'BLIS_NUM_THREADS', 'RAYON_NUM_THREADS'):
        os.environ[key] = '1'
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1',
                      TOKENIZERS_PARALLELISM='false')
    import numpy as np
    import torch
    need(sys.byteorder == 'little' and torch.__version__ == '2.14.1+cpu'
         and torch.version.cuda is None and not torch.is_inference_mode_enabled(),
         'Fresh pinned non-inference CPU Torch process')
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    return torch, np, tfroot, originals, observed_preparation


def restore(value, torch, np):
    from erp_words import restore_fixed_tensor
    expected = {k: value[k] for k in ('dtype', 'shape', 'stride', 'nbytes', 'sha256')}
    expected['numpy_dtype'] = '<f4'
    return restore_fixed_tensor(value['contiguous_value_bytes'], expected, torch, np)


def run_saved_projection_vjp(package_root, source_manifest_sha256, forward_root,
        forward_report, expected_forward_journal, cotangent_ticket, evidence_root, *, deadline_check):
    """One replay unit; caller separately admits both actual normals and archives."""
    need(callable(deadline_check), 'Enclosing absolute process deadline required')
    check = deadline_check
    check()
    root, modules, source, base = make_store(package_root, source_manifest_sha256, evidence_root)
    from ep_readback import complete_readback, same
    store = ImmediateStore(base)
    closed = False
    try:
        forward_report = parse(canonical(forward_report))
        need(forward_report.get('passed') is True and forward_report.get('profile') == PROFILE
             and forward_report.get('stage') == 'forward'
             and forward_report.get('foundation_forwards') == 4
             and forward_report.get('shared_projection_vjps') == 0,
             'Original successful forward-only report')
        origin, tape = complete_readback(forward_root, forward_report, check=check,
                                        stage='forward', export_tape=True)
        need(type(expected_forward_journal) is dict
             and set(expected_forward_journal) == {'bytes', 'sha256'}
             and origin['whole_journal'] == expected_forward_journal
             and tape['value_ticket']['source_manifest_sha256'] == source_manifest_sha256,
             'Full prior journal and source identities, no old unit-only substitution')
        seed = parse(canonical(cotangent_ticket))
        raw64 = decode_seed(tape['value_ticket'], seed)
        store.capture('projection_replay_admission', {
            'source': source, 'original_forward_report': forward_report,
            'forward_journal': expected_forward_journal, 'origin_readback': origin,
            'new_foundation_model_loads': 0, 'new_tower_forwards': 0,
            'autograd_graph_restored': False, 'outer_normal_independently_admitted_here': False})
        torch, np, tfroot, tfbefore, portable_before = environment(root, store, check)
        calls = ReplayCalls(store, check, modules['fresh_tensor_words'], torch, np)
        tape_ref = calls.keep('replay_complete_original_tape', tape)
        parameter = torch.nn.Parameter(restore(tape['parameter'], torch, np), requires_grad=True)
        before = tape['parameter']['contiguous_value_bytes']
        shape = tuple(parameter.shape)
        units = []
        for mode, row in enumerate(tape['modes']):
            check()
            need(row['mode'] == mode, 'Exact four-mode replay order')
            h = restore(row['preprojection'], torch, np)
            mask = restore(row['pool']['mask'], torch, np)
            def project():
                with torch.enable_grad():
                    # Linear.forward in the original module dispatches to F.linear.
                    return torch.nn.functional.linear(h, parameter, bias=None)
            hidden = calls.call('projection_replay', {
                'mode': mode, 'original_tape': tape_ref, 'preprojection': h,
                'existing_parameter_name': PARAMETER, 'parameter_words': identity(before)}, project)
            need(same(modules['fresh_tensor_words'].tensor_words(hidden, torch, np), row['hidden']),
                 'Every replayed projected hidden word equals the original model return')
            def pool():
                with torch.enable_grad():
                    count = mask.sum(1)
                    pooled = (hidden.float() * mask).sum(1) / count
                    norm = torch.linalg.vector_norm(pooled, ord=2, dim=-1, keepdim=True)
                    unit = torch.nn.functional.normalize(pooled, p=2, dim=-1, eps=1e-12)
                    return {'mask': mask, 'count': count, 'pooled': pooled, 'norm': norm, 'unit': unit}
            pooled = calls.call('pooling_replay', {'mode': mode, 'projection_call_id': 2 * mode + 1}, pool)
            actual_words = modules['fresh_tensor_words'].tensor_words(pooled, torch, np)
            matched = same(actual_words, row['pool'])
            calls.keep('replay_output_match_%d' % mode, {
                'mode': mode, 'all_five_pool_fields_exact': matched,
                'value_ticket_sha256': tape['value_ticket']['ticket_sha256']})
            need(matched, 'Every actual replay mask/count/raw/norm/unit word equals the original fresh forward')
            need(pooled['unit'].requires_grad and parameter.grad is None,
                 'New live graph with no accumulated optimizer gradient')
            units.append(pooled['unit'])
        seed64_ref = calls.keep('replay_original_f64_seed', {'ticket': seed, 'words': raw64})
        seed64 = np.frombuffer(raw64, dtype='<f8').reshape(4, 1, 768).copy()
        seed32 = torch.from_numpy(seed64).to(dtype=torch.float32)
        seed32_ref = calls.keep('replay_actual_f32_seed', {
            'original_f64': seed64_ref, 'seed': seed32,
            'IEEE_cast_derivative_claimed': False})
        need(bool(torch.isfinite(seed32).all()), 'Explicit F32 numerical seed cast must be finite')
        def pullback():
            with torch.enable_grad():
                return torch.autograd.grad(tuple(units), (parameter,),
                    grad_outputs=tuple(seed32[m] for m in range(4)),
                    retain_graph=False, create_graph=False, allow_unused=False)
        gradient = calls.call('projection_vjp', {
            'value_ticket_sha256': tape['value_ticket']['ticket_sha256'],
            'cotangent_ticket_sha256': seed['cotangent_ticket_sha256'],
            'parameter_words': identity(before), 'seed64': seed64_ref, 'seed32': seed32_ref,
            'new_replayed_forward_graphs': 4}, pullback)
        need(type(gradient) is tuple and len(gradient) == 1 and tuple(gradient[0].shape) == shape
             and gradient[0].dtype == torch.float32 and gradient[0].device.type == 'cpu'
             and bool(torch.isfinite(gradient[0]).all()) and parameter.grad is None,
             'Full finite shared projection replay VJP')
        after = parameter.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes(order='C')
        need(after == before, 'No parameter update during replay')
        g = gradient[0].detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes(order='C')
        result = {'schema': 'ndu.encoder-projection-replay-vjp-return.v1', 'parameter': PARAMETER,
            'shape': list(shape), 'gradient_f32le': g, 'gradient_words': identity(g),
            'value_ticket_sha256': tape['value_ticket']['ticket_sha256'],
            'cotangent_ticket_sha256': seed['cotangent_ticket_sha256'],
            'original_forward_journal': expected_forward_journal,
            'new_foundation_forwards': 0, 'new_projection_forwards': 4, 'new_pooling_calls': 4,
            'new_shared_vjps': 1, 'optimizer_steps': 0, 'foundation_backbone_gradient': None,
            'hard_codec_gradient': None, 'IEEE_whole_program_derivative_claimed': False}
        calls.keep('replay_gradient_complete', result)
        tfafter = {}
        for name, old in tfbefore.items():
            check()
            body = checked_file(tfroot / name, cap=262144)
            need(body == old, 'All original Transformer sources remain unchanged')
            tfafter[name] = identity(body)
        from ep_environment import preparation_record
        portable_after = preparation_record(root, check)
        need(portable_before == portable_after, 'Portable replay environment unchanged')
        sources = source_after(root, source_manifest_sha256)
        calls.keep('replay_complete_finish', {'calls': calls.report(), 'parameter_after': parameter,
            'source_after': sources, 'transformer_sources_after': tfafter,
            'portable_preparation_after': portable_after, 'optimizer_steps': 0})
        need(calls.number == 9 and all(r['attempted'] and r['returned'] and r['durable'] for r in calls.rows),
             'Actual fixed nine-call replay unit complete')
        units.clear()
        checkpoint = base.readback_checkpoint()
        final = base.close()
        closed = True
        need(checkpoint['status'] == final['status'] == 'ACKNOWLEDGED_COMPLETE',
             'Full acknowledged replay journal')
        from ep_replay_readback import readback_replay
        typed = readback_replay(base.root, result, check=check)
        need(source_after(root, source_manifest_sha256) == sources, 'Source unchanged through full readback')
        return {'result': result, 'calls': calls.report(), 'checkpoint': checkpoint, 'close': final,
                'complete_typed_readback': typed, 'outer_normal_and_archive_admission_included': False}
    except BaseException as error:
        if not closed:
            try:
                store.capture('projection_replay_failure', {'type': type(error).__name__, 'message': str(error)})
                base.close()
            except BaseException as secondary:
                if hasattr(error, 'add_note'):
                    error.add_note('Replay prefix finalization also failed: ' + repr(secondary))
        elif hasattr(error, 'add_note'):
            error.add_note('Closed replay journal retained; outer controller must retain the terminal readback failure.')
        raise
