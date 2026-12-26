"""Preregistered offline comparison; root publishes before invoking this file.

No model loader, torch, transformers, backbone, or physical owner is invoked.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import time
import numpy as np
from threadpoolctl import threadpool_limits
from target_gram_margin import solve_target_gram_margin


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for part in iter(lambda: stream.read(1048576), b''):
            digest.update(part)
    return digest.hexdigest()


def write_json(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def head_bytes(path):
    with path.open('rb') as stream:
        size = struct.unpack('<Q', stream.read(8))[0]
        item = json.loads(stream.read(size))['embed_out.weight']
        if item['dtype'] != 'F16' or item['shape'] != [50304, 128]:
            raise ValueError('unexpected pinned head format')
        start, stop = item['data_offsets']
        if stop-start != 50304*128*2:
            raise ValueError('unexpected head byte range')
        stream.seek(8+size+start)
        data = stream.read(stop-start)
    return np.frombuffer(data, dtype='<f2').reshape(50304, 128).astype(np.float32)


def original_margins(z, h, update, writable, targets):
    candidate = z.copy()
    candidate[:, writable] += h @ update
    return [float(row[target] - np.max(np.delete(row, target)))
            for row, target in zip(candidate, targets)]


def finalize_integrity(results, source, model, freeze, freeze_sha):
    """Retain every integrity failure without masking the original run error."""
    errors = results.setdefault('integrity_errors', [])
    try:
        results['source_freeze_unchanged'] = (freeze_sha is not None and
                                             sha(source / 'SOURCE_FREEZE.json') == freeze_sha)
        if not results['source_freeze_unchanged']:
            errors.append('source freeze bytes changed or were unavailable at startup')
    except BaseException as error:
        results['source_freeze_unchanged'] = False
        errors.append(f'source freeze recheck: {error!r}')
    for section, flag, base in [('files', 'sources_unchanged', source),
                                ('input_files', 'inputs_unchanged', source),
                                ('model', 'model_files_unchanged', model)]:
        results[flag] = True
        entries = freeze.get(section) if isinstance(freeze, dict) else None
        if not isinstance(entries, dict) or not entries:
            results[flag] = False
            errors.append(f'{section}: no complete startup manifest')
            continue
        for name, expected in entries.items():
            try:
                if sha(base / name) != expected:
                    results[flag] = False
                    errors.append(f'{section}: bytes changed: {name}')
            except BaseException as error:
                results[flag] = False
                errors.append(f'{section}: cannot recheck {name}: {error!r}')
    if errors:
        results['complete'] = False
    return not errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source-commit', required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parent
    args.output.mkdir(exist_ok=False, parents=True)
    started = time.monotonic()
    freeze, freeze_sha, limits, original_error = None, None, None, None
    results = {'schema': 'pft.target-gram-comparison.v1', 'complete': False, 'cases': [],
               'source_commit': args.source_commit, 'source_freeze_sha256': None,
               'protocol': None, 'new_model_loads': 0, 'new_model_forwards': 0,
               'physical_owner_jobs': 0, 'physical_network_bytes_observed': 0,
               'parent_f64_full_head_products': 0,
               'checkpoint_head_read_attempts': 0, 'checkpoint_head_reads_completed': 0,
               'saved_candidate_npz_load_attempts': 0, 'saved_candidate_npz_loads_completed': 0,
               'new_actual_greedy_or_quality_evaluation': False,
               'timing_is_not_an_isolated_or_distributed_speed_benchmark': True}
    try:
        if len(args.source_commit) != 40 or any(c not in '0123456789abcdef' for c in args.source_commit):
            raise ValueError('published source commit is required')
        freeze_bytes = (source / 'SOURCE_FREEZE.json').read_bytes()
        freeze_sha = hashlib.sha256(freeze_bytes).hexdigest()
        freeze = json.loads(freeze_bytes)
        results['source_freeze_sha256'] = freeze_sha
        protocol = json.loads((source / 'PROTOCOL.json').read_text())
        results['protocol'] = protocol['id']
        if '../output_margin/margin_qp.py' not in freeze['files']:
            raise ValueError('freeze files must include the required frozen margin_qp.py dependency')
        required_sources = {'compare_actual_matrices.py', 'target_gram_margin.py', 'PROTOCOL.json'}
        if not required_sources.issubset(freeze['files']):
            raise ValueError('freeze files must bind comparator, numerical core and protocol')
        dependency = '../output_margin/margin_qp.py'
        if (protocol['frozen_solver_path'] != dependency or
                freeze['files'][dependency] != protocol['frozen_solver_sha256']):
            raise ValueError('frozen solver identity differs from the registered protocol')
        if freeze['model'].get('model.safetensors') != protocol['model_safetensors_sha256']:
            raise ValueError('freeze model must bind the registered model.safetensors identity')
        required = {f"../output_margin/actual_run_v1/{case}_margin_qp_candidate.npz" for case in protocol['fixed_cases']}
        required |= {'../output_margin/actual_run_v1/RESULTS.json', '../output_margin/actual_run_v1/EXECUTION_RECEIPT.json'}
        if not required.issubset(freeze['input_files']):
            raise ValueError('freeze must bind every saved candidate and terminal receipt')
        for name, expected in freeze['files'].items():
            if sha(source / name) != expected:
                raise ValueError(f'frozen source differs: {name}')
        write_json(args.output / 'STARTED.json', {key: results[key] for key in ['source_commit', 'source_freeze_sha256', 'protocol']})
        limits = threadpool_limits(limits=4)
        for name, expected in freeze['model'].items():
            if sha(args.model / name) != expected:
                raise ValueError(f'model artifact differs: {name}')
        for name, expected in freeze['input_files'].items():
            if sha(source / name) != expected:
                raise ValueError(f'saved input differs: {name}')
        prior_path = source.parent / 'output_margin/actual_run_v1'
        prior = json.loads((prior_path / 'RESULTS.json').read_text())
        receipt = json.loads((prior_path / 'EXECUTION_RECEIPT.json').read_text())
        if (not prior['complete'] or not prior['final_parent_restored'] or not prior['sources_unchanged']
                or receipt['returncode'] != 0 or receipt['timed_out']
                or receipt['source_commit'] != protocol['parent_actual_source_commit']):
            raise ValueError('parent run is not the registered complete execution')
        results['checkpoint_head_read_attempts'] += 1
        head_started = time.monotonic()
        head32 = head_bytes(args.model / 'model.safetensors')
        results['checkpoint_head_reads_completed'] += 1
        results['checkpoint_head_read_seconds'] = time.monotonic() - head_started
        results['checkpoint_head_F32_values'] = int(head32.size)
        head64 = head32.astype(np.float64)
        prior_cases = {item['id']: item for item in prior['cases']}
        for name in protocol['fixed_cases']:
            record = {'case': name, 'new_numerical_accepted': False}
            results['cases'].append(record)
            arm = next(a for a in prior_cases[name]['arms'] if a['method'] == 'margin_qp')
            if not arm['solver']['accepted'] or not arm['evaluated']:
                raise ValueError('registered source QP proposal is unavailable')
            path = prior_path / f'{name}_margin_qp_candidate.npz'
            results['saved_candidate_npz_load_attempts'] += 1
            with np.load(path, allow_pickle=False) as archive:
                data = {key: archive[key].copy() for key in archive.files}
            results['saved_candidate_npz_loads_completed'] += 1
            h, p, old = data['hidden'], data['protection_hidden'].astype(np.float64), data['update']
            targets, writable = data['targets'], data['writable']
            if h.shape[1] != 128 or p.shape != (16, 128):
                raise ValueError('registered original feature dimensions differ')
            if not np.array_equal(data['parent_rows'].view(np.uint32), head32[writable].view(np.uint32)):
                raise ValueError('saved parent rows differ from pinned model bytes')
            z_started = time.monotonic()
            results['parent_f64_full_head_products'] += 1
            z = h @ head64.T
            record['parent_f64_full_head_seconds'] = time.monotonic() - z_started
            blocks, numerical = solve_target_gram_margin([h[:, :64], h[:, 64:]], [p[:, :64], p[:, 64:]],
                                                          z, targets, writable)
            record.update(source_candidate_sha256=sha(path), target_length=len(targets), writable_count=len(writable),
                          source_actual_target_passed=arm['target_passed'],
                          source_actual_joint_boundary_passed=arm['joint_boundary_passed'],
                          source_solver_variables=arm['solver']['variables'], numerical=numerical,
                          new_numerical_accepted=numerical['accepted'])
            if blocks is None:
                write_json(args.output / f'{name}.json', record)
                continue
            new = np.vstack(blocks)
            difference = float(np.linalg.norm(new-old))
            old_energy, new_energy = float(np.sum(old*old)/2), float(np.sum(new*new)/2)
            old_margins = original_margins(z, h, old, writable, targets)
            new_margins = original_margins(z, h, new, writable, targets)
            installed = (data['parent_rows'].astype(np.float64)+new.T).astype(np.float32)
            word_differences = int(np.count_nonzero(installed.view(np.uint32) != data['installed_rows'].view(np.uint32)))
            original_p_residual = float(np.max(np.abs(p @ new), initial=0.0))
            agreement = (difference <= 1e-6*max(1., float(np.linalg.norm(old)))
                         and abs(new_energy-old_energy) <= 1e-6*max(1., old_energy, new_energy))
            original_checks = min(new_margins) >= 1.-1e-7 and original_p_residual <= 1e-8
            record.update(proposal_frobenius_difference=difference,
                          proposal_relative_difference=difference/max(1., float(np.linalg.norm(old))),
                          source_energy=old_energy, new_energy=new_energy, energy_difference=new_energy-old_energy,
                          source_full_vocabulary_margins=old_margins, new_full_vocabulary_margins=new_margins,
                          original_P_U_max_abs=original_p_residual,
                          numerical_agreement_passed=bool(agreement), original_coordinate_checks_passed=bool(original_checks),
                          F32_installed_word_difference_count=word_differences,
                          F32_installed_word_count=int(installed.size),
                          complete_head_words_identical_to_source_candidate=word_differences == 0,
                          new_solver_variables=numerical['reduced_variables'],
                          variable_count_reduction=1.-numerical['reduced_variables']/arm['solver']['variables'])
            with (args.output / f'{name}_proposal.npz').open('xb') as stream:
                np.savez_compressed(stream, update=new, installed_rows=installed,
                                    owner_0_update=blocks[0], owner_1_update=blocks[1], writable=writable)
            write_json(args.output / f'{name}.json', record)
            print(json.dumps({'case': name, 'agreement': agreement, 'original_checks': original_checks,
                              'variables': record['new_solver_variables'], 'F32_word_differences': word_differences}), flush=True)
        results['complete'] = True
    except BaseException as error:
        original_error = error
        results['complete'] = False
        results['error'] = repr(error)
        raise
    finally:
        integrity_ok = finalize_integrity(results, source, args.model, freeze, freeze_sha)
        if limits is not None:
            try:
                limits.restore_original_limits()
            except BaseException as error:
                results['integrity_errors'].append(f'thread-limit restoration: {error!r}')
                results['complete'] = False
                integrity_ok = False
        results['wall_seconds'] = time.monotonic()-started
        write_error = None
        try:
            write_json(args.output / 'RESULTS.json', results)
        except BaseException as error:
            write_error = error
            results['complete'] = False
            results['result_write_error'] = repr(error)
            print(json.dumps({'final_report_write_failed': True, 'results': results}), flush=True)
        if original_error is None:
            if write_error is not None:
                raise write_error
            if not integrity_ok:
                raise RuntimeError('final source/model/input integrity verification failed')


if __name__ == '__main__':
    main()
