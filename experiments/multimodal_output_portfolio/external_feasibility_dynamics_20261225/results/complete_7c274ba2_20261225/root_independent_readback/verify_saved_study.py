"""Independent reductions of saved paths and histories; no model execution."""
from pathlib import Path
import ast
import hashlib
import json
import math
import struct
import zipfile

ROOT = Path('/tmp/hepta_theory_29c21622cfa1/external_feasibility_continuation_7c274ba2_20261225')
PIN = '3f7b3450a43544e44a2bde86a1a76c3eb901e816'


def read(path):
    return json.loads(path.read_bytes())


def npy(raw):
    assert raw[:6] == b'\x93NUMPY'
    major, minor = raw[6:8]
    assert major in (1, 2, 3) and minor == 0
    offset = 10 if major == 1 else 12
    length = struct.unpack('<H' if major == 1 else '<I', raw[8:offset])[0]
    head = ast.literal_eval(raw[offset:offset + length].decode('latin1' if major < 3 else 'utf8'))
    data = raw[offset + length:]
    assert head['descr'] == '<f8' and not head['fortran_order']
    assert len(data) == 8 * math.prod(head['shape'])
    return head, data


def vals(raw):
    head, data = npy(raw)
    result = struct.unpack('<' + 'd' * math.prod(head['shape']), data)
    assert all(math.isfinite(x) for x in result)
    return result


def close(a, b, tolerance=2e-14):
    assert math.isfinite(a) and math.isfinite(b)
    assert abs(a - b) <= tolerance * max(1., abs(a), abs(b)), (a, b)


def main():
    train_root = ROOT / 'assembly_attempt1/results'
    train = read(train_root / 'TRAINING_SEAL.json')
    operations = read(train_root / 'OPERATION_RECORDS.json')
    assert train['binding']['execution_source_commit'] == PIN
    assert train['completed_iterations'] == train['restoration_iterations'] == train['accepted_updates'] == 32
    assert train['ndu_iterations'] == 0 and train['feasibility_entry'] is None
    assert train['termination_reason'] == 'restoration_budget_exhausted_without_feasibility'
    assert train['fit_final']['external_root_ce'] < train['fit_absolute_threshold']
    assert len(operations) == train['actual_distinct_full_tree_assessments'] == 65
    assert [x['assessment_id'] for x in operations] == list(range(65))
    assert len(train['history']) == 32
    for i in range(1, 9):
        directory = ROOT / f'segment{i:02d}_attempt1/results'
        seal, state = read(directory / 'SEGMENT_SEAL.json'), read(directory / 'CONTINUATION_STATE.json')
        assert seal['completed_iterations'] == seal['accepted_updates'] == 4 * i
        assert seal['restoration_iterations'] == 4 * i and seal['ndu_iterations'] == 0
        assert seal['assessment_sequence'] == 1 + 8 * i
        assert seal['new_assessments_in_segment'] == (9 if i == 1 else 8)
        assert state['operations'] == operations[:1 + 8 * i]
        assert state['history'] == train['history'][:4 * i]
        assert state['pending_model_call'] is False
    for i, row in enumerate(train['history'], 1):
        assert row['iteration'] == i and row['learning_phase'] == 'restoration'
        assert row['status'] == 'accepted' and row['trial_count'] == 1
        assert row['after_external_root_ce'] > row['current_external_root_ce']
        assert row['before_assessment_id'] == 2 * i - 1 and row['after_assessment_id'] == 2 * i
        if i > 1:
            assert row['before_parameters_sha256'] == train['history'][i - 2]['after_parameters_sha256']
    summaries, rows_checked, frozen_words, frozen_parameter_words = [], 0, 0, 0
    boundary_totals = {}
    for phase, count, seed in [('selection', 32, 20261225042), ('evaluation', 64, 20261225043)]:
        directory = ROOT / (phase + '_attempt1/results')
        result = read(directory / ('SELECTION_SEAL.json' if phase == 'selection' else 'EVALUATION.json'))
        assert result['binding']['execution_source_commit'] == PIN
        assert result['split']['count'] == count and result['split']['seed'] == seed
        assert result['selected_candidate_id'] == 0
        if phase == 'evaluation':
            assert result['reselection_performed'] is False and result['optimizer_updates'] == 0
        assert [x['candidate_id'] for x in result['candidates']] == list(range(6))
        with zipfile.ZipFile(directory / 'emit3/originals.npz') as archive:
            initial = npy(archive.read('initial_state.npy'))
            output = npy(archive.read('outputs.npy'))
            terminal = vals(archive.read('terminal_ce.npy'))
            baseline = -math.log(math.fsum(math.exp(-4 * (x - .0015)) for x in terminal) / count) / 4
            close(baseline, result['candidates'][0]['metrics']['external_root_ce'])
        frozen, anchor_law = {}, None
        for candidate in result['candidates'][1:]:
            cid = candidate['candidate_id']
            saved = directory / f'candidate{cid}'
            law, metrics = read(saved / 'path_law.json'), read(saved / 'metrics.json')
            assert metrics == candidate['metrics'] and len(law) == count * 21
            ce = -math.log(math.fsum(r['mass'] * math.exp(-4 * r['external_net_terminal_ce']) for r in law) / count) / 4
            work = math.fsum(r['mass'] * r['work_units'] for r in law) / count
            close(ce, metrics['external_root_ce'])
            close(work, metrics['mean_physical_work'])
            assert metrics['fixed_emit_f64_words_equal'] is True
            with zipfile.ZipFile(saved / 'full_tree.npz') as archive:
                assert npy(archive.read('candidate_node_0_state.npy')) == initial
                assert npy(archive.read('candidate_node_0_outputs.npy')) == output
                frozen_words += math.prod(initial[0]['shape']) + math.prod(output[0]['shape'])
                for name in archive.namelist():
                    if not name.startswith('candidate_parameter_') or 'driver_raw' in name:
                        continue
                    head, data = npy(archive.read(name))
                    if name == 'candidate_parameter_body.npy':
                        assert head['shape'] == (76,)
                        data = data[68 * 8:]
                    if cid == 1:
                        frozen[name] = data
                    else:
                        assert data == frozen[name], name
                        frozen_parameter_words += len(data) // 8
                terms = [vals(archive.read(f'candidate_node_{j}_terminal_ce.npy')) for j in range(21)]
                reaches = [vals(archive.read(f'candidate_node_{j}_log_reach.npy')) for j in range(21)]
                policies = [vals(archive.read(f'candidate_node_{j}_policy.npy')) for j in range(21)]
                for context in range(count):
                    block = law[context * 21:(context + 1) * 21]
                    assert all(r['context'] == context for r in block)
                    assert len({str(r['path']) for r in block}) == 21
                    close(math.fsum(r['mass'] for r in block), 1.)
                    for j, row in enumerate(block):
                        assert row['work_units'] == 4 + 18 * row['depth']
                        assert len(row['path']) == row['depth']
                        assert row['cost'] == .0005 * row['work_units']
                        assert row['original_terminal_ce'] == terms[j][context]
                        close(row['log_mass'], reaches[j][context] + math.log(policies[j][3 * context]))
                        close(row['mass'], math.exp(row['log_mass']))
                        assert row['external_net_terminal_ce'] == row['original_terminal_ce'] - row['cost']
            if phase == 'selection':
                assert candidate['eligible'] is False and ce < baseline + 1e-10
            if cid == 1:
                anchor_law = law
            moment_output = math.fsum(a['mass'] * (math.exp(-4 * b['external_net_terminal_ce']) - math.exp(-4 * a['external_net_terminal_ce']))
                                     for a, b in zip(anchor_law, law, strict=True)) / count
            moment_mass = math.fsum((b['mass'] - a['mass']) * math.exp(-4 * b['external_net_terminal_ce'])
                                   for a, b in zip(anchor_law, law, strict=True)) / count
            decomposition = candidate['moment_decomposition']
            close(moment_output, decomposition['fixed_anchor_path_mass_output_term'])
            close(moment_mass, decomposition['path_mass_change_term'])
            close(moment_output + moment_mass, decomposition['moment_difference'])
            rows_checked += len(law)
            summaries.append({'phase': phase, 'candidate': candidate['name'], 'external_ce': ce,
                              'recursive_utility': metrics['root_recursive_utility'],
                              'gain_vs_emit3': ce - baseline, 'expected_work': work,
                              'moment_output_term': moment_output, 'moment_mass_term': moment_mass})
    for phase in ('assembly', 'selection', 'evaluation'):
        records = read(ROOT / (phase + '_attempt1/results/OPERATION_RECORDS.json'))
        total = {}
        for row in records:
            assert row['status'] == 'completed'
            for boundary, counts in row['counts'].items():
                target = total.setdefault(boundary, {key: 0 for key in counts})
                for key, value in counts.items():
                    target[key] += value
        boundary_totals[phase] = {'full_tree_assessments': len(records), 'counts': total}
    output = {'status': 'passed', 'source_commit': PIN, 'updates': 32,
              'restoration_iterations': 32, 'ndu_iterations': 0, 'assessments': 65,
              'segment_history_prefixes_verified': 8, 'selected_candidate_id': 0,
              'path_rows_reduced': rows_checked, 'fixed_root_f64_words_compared': frozen_words,
              'frozen_parameter_words_compared': frozen_parameter_words,
              'candidate_summaries': summaries, 'saved_boundary_totals': boundary_totals,
              'model_or_solver_imports': 0, 'forward_reverse_or_training_calls': 0,
              'floating_reduction_tolerance': 2e-14,
              'scope': 'saved arithmetic consistency; not a new experiment or an outward mathematical bound',
              'reader_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    Path(__file__).with_name('ROOT_STUDY_READBACK.json').write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps({key: output[key] for key in ('status', 'updates', 'ndu_iterations', 'assessments',
                                                 'path_rows_reduced', 'fixed_root_f64_words_compared',
                                                 'frozen_parameter_words_compared', 'selected_candidate_id')}))


if __name__ == '__main__':
    main()
