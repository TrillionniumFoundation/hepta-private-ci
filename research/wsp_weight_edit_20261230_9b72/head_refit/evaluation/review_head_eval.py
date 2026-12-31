"""Independent standard-library audit; no Torch, helper import, model or training."""
import csv
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import time
import wave

HERE = Path(__file__).resolve().parent
FIT = HERE.parent
ROOT = Path('/workspace/scratch/9b72e7570ca3')
E = Path('/tmp/hepta-wsp-9b72/neuron_audit_e')
D = ROOT / 'speech_stage_d'
UPSTREAM = Path('/workspace/scratch/c072924da547/research/speech_constant_decoder_feasibility/upstream_results')
FSDD = Path('/workspace/scratch/4ee13ef21c5c/fsdd')
ARMS = ('original_mean', 'original_ndu', 'context_mean', 'context_ndu')
SPLITS = ('train', 'validation', 'test', 'lineage_unseen', 'external')
METHODS = ('unchanged', 'zero', 'constant', 'direct', 'GD128', 'GD512', 'permuted')
EDIT_NAMES = ('speech.decoder.2.weight', 'speech.decoder.2.bias')
RESULT_PIN = (1074787, 'fe9c362d7ce9aac42d822ff25aeaf1be4a2c4de0a11f07a964c87c853e4fd75a')
PROTOCOL_PIN = (39660, '544abdda0f587ea01fb2497756b472e36d6cf5155ed4b8c234d08cfae929faaa')
SOLVE_PIN = (111592, '1e25fc9cc84bbb20cbbf05f16cbfa22c8ac60737bf69013e1038377b61661377')
BETA, SCALE = Fraction.from_float(.1), 1 << 128


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_pin(path, pin):
    if isinstance(pin, dict):
        pin = pin['bytes'], pin['sha256']
    raw = Path(path).read_bytes()
    assert (len(raw), sha(raw)) == pin, str(path)
    return raw


def q(x):
    return Fraction(int(x['numerator']), int(x['denominator']))


def f64(xs):
    return struct.pack('<' + 'd' * len(xs), *xs)


def interval(x):
    return tuple(q(v) for v in x['interval'])


def serial(x):
    if isinstance(x, Fraction):
        return {'numerator': str(x.numerator), 'denominator': str(x.denominator)}
    if isinstance(x, dict):
        return {k: serial(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [serial(v) for v in x]
    return x


def encode_generation(x):
    return (json.dumps(x, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(',', ':')) + '\n').encode()


def close(a, b):
    assert math.isfinite(a) and math.isfinite(b)
    assert abs(a - b) <= 64 * max(math.ulp(a), math.ulp(b), math.ulp(1e-300)), (a, b)


def objective(image, speech):
    words = tuple(image) + tuple(speech)
    assert len(words) == 128 and all(-2.25 <= x <= -.25 for x in words)
    vals = tuple(map(Fraction.from_float, words))
    mu = sum(vals) / 128
    var = sum((x - mu) ** 2 for x in vals) / 128
    z = 1 + var
    word = math.isqrt(z.numerator * SCALE * SCALE // z.denominator)
    low = Fraction(word, SCALE)
    high = low if low * low == z else Fraction(word + 1, SCALE)
    assert low * low <= z <= high * high
    return {'mean': mu, 'variance': var,
            'interval': (mu - BETA * (high - 1), mu - BETA * (low - 1)),
            'terminal_bytes_sha256': sha(f64(words))}


def verify_objective(actual, derived):
    assert q(actual['mean']) == derived['mean']
    assert q(actual['variance']) == derived['variance']
    assert interval(actual) == derived['interval']
    assert actual['terminal_bytes_sha256'] == derived['terminal_bytes_sha256']


def difference(a, b):
    if a['terminal_bytes_sha256'] == b['terminal_bytes_sha256']:
        return {'interval': (Fraction(0), Fraction(0)), 'decision': 'UNCHANGED'}
    bounds = a['interval'][0] - b['interval'][1], a['interval'][1] - b['interval'][0]
    status = 'NONDEGRADING' if bounds[0] >= 0 else 'DEGRADING' if bounds[1] < 0 else 'UNRESOLVED'
    return {'interval': bounds, 'decision': status}


def check_difference(actual, derived):
    assert interval(actual) == derived['interval'] and actual['decision'] == derived['decision']


def mid(x):
    return float(sum(x['interval']) / 2)


def rebuild_targets(protocol, a_inputs):
    manifest_pin = next(x for x in a_inputs['original_files'] if x['relative_path'] == 'private_inputs/INPUT_MANIFEST.json')
    development = json.loads(read_pin(D / 'DEVELOPMENT_INPUT_MANIFEST.private.json', manifest_pin))
    lineage = json.loads(read_pin(D / 'lineage_private/MANIFEST.private.json', protocol['lineage_manifest']))
    external = json.loads(read_pin(E / 'prepared_private/INPUT_MANIFEST.private.json', protocol['external_manifest']))
    assert development['validation_test_previously_exposed'] and not development['pristine_confirmation']
    assert lineage['cross_project_exposed_count'] == 3000 and lineage['cross_project_unexposed_count'] == 0
    assert external['speaker_ids'] == [1272] and external['global_historical_nonexposure_proven'] is False
    result = {}
    for split in SPLITS:
        records = (external['records'] if split == 'external' else lineage['records'] if split == 'lineage_unseen'
                   else development['speech']['split_records'][split]['selected_records'])
        assert len(records) == 64
        ext_pcm = read_pin(E / 'prepared_private/speech.external.s16le', protocol['datasets'][split]['pcm']) if split == 'external' else None
        pcms, lengths, zero_mse, all_values = [], [], [], []
        square_sum_all = 0
        for i, row in enumerate(records):
            n = row['valid_samples']
            assert isinstance(n, int) and 0 < n <= 4096
            if split == 'external':
                block = ext_pcm[8192 * i:8192 * (i + 1)]
                assert sha(block) == row['padded_4096_PCM16_8k_sha256']
            else:
                name = row['filename']; assert Path(name).name == name and name.endswith('.wav')
                path = FSDD / 'recordings' / name
                if not path.exists():
                    path = FSDD / name
                with wave.open(str(path), 'rb') as w:
                    assert (w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getcomptype()) == (1, 2, 8000, 'NONE')
                    assert min(w.getnframes(), 4096) == n
                    raw = w.readframes(n)
                block = raw + bytes(8192 - len(raw))
                assert sha(block) == row['pcm_prefix_sha256']
            assert block[2 * n:] == bytes(8192 - 2 * n)
            valid = struct.unpack('<' + 'h' * n, block[:2 * n])
            squares = sum(v * v for v in valid)
            square_sum_all += squares
            zero_mse.append(float(Fraction(squares, n * (1 << 30))))
            pcms.append(block); lengths.append(n)
            all_values.extend(v / 32768 for v in struct.unpack('<4096h', block))
        assert sha(b''.join(pcms)) == protocol['datasets'][split]['pcm']['sha256']
        assert sha(struct.pack('<64I', *lengths)) == protocol['datasets'][split]['lengths']['sha256']
        result[split] = {'lengths': lengths, 'zero_mse': zero_mse,
                         'normalized_sha256': sha(f64(all_values)),
                         'normalized_lengths_sha256': sha(struct.pack('<64q', *lengths)),
                         'target_power': float(Fraction(square_sum_all, sum(lengths) * (1 << 30))),
                         'pcm_sha256': sha(b''.join(pcms))}
    return result


def inspect_solver(solve, candidates, targets):
    assert solve['status'] == 'COMPLETED_ALL_TRAIN_ONLY_HEAD_CANDIDATES_FROZEN'
    assert all(solve[k] is True for k in ('execution_completed', 'matrix_completed', 'all_before_after_identities_pass', 'global_Torch_RNG_unchanged'))
    assert solve['identities_before'] == solve['identities_after'] and len(solve['identities_before']) == 66
    assert all(solve[k] == 0 for k in ('Predictor_calls', 'backbone_backwards', 'original_checkpoint_files_written', 'original_parameter_writes'))
    assert all(solve[k] is False for k in ('validation_test_or_external_used_for_selection', 'native_numeric_solver_claimed', 'full_BP_replacement_or_equal_total_budget_claimed', 'production_eligible'))
    assert candidates['frozen_before_any_new_train_validation_test_lineage_external_full_Predictor_evaluation'] is True
    assert candidates['selection_uses_only_existing_TRAIN_cache'] is True
    gamma_grid = [Fraction(1, 1 << e) for e in (20, 16, 12, 8, 4, 0)]
    gamma_selected, checked_groups, max_residual, min_loo = [], 0, 0., 1.
    arm_summary = []
    for arm, manifest in zip(solve['arms'], candidates['arms']):
        assert arm['arm'] == manifest['arm'] and arm['methods'] == manifest['methods']
        assert arm['all_originals_unchanged'] is True
        diag = json.loads(read_pin(FIT / 'diagnostics' / arm['diagnostics']['file'], arm['diagnostics']))
        assert diag['head_LOO_population_generalization_claimed'] is False and diag['real_tanh_NDU_global_optimum_claimed'] is False
        grid = diag['grid']['grid']
        assert len(grid) == 6 and [q(x['gamma']) for x in grid] == gamma_grid
        scores = [x['LOO_masked_PCM_MSE'] for x in grid]
        best = min(scores)
        chosen = max(i for i, value in enumerate(scores) if value <= best + 2 ** -44)
        assert chosen == diag['grid']['selected_index'] and q(diag['grid']['selected_gamma']) == q(arm['selected_gamma']) == gamma_grid[chosen]
        assert arm['grid_scores'] == [{k: x[k] for k in ('LOO_masked_PCM_MSE', 'delta_Frobenius', 'delta_max_abs', 'gamma_hex', 'surrogate_J')} for x in grid]
        assert diag['preparation'] == arm['preparation']
        assert diag['preparation']['mask_groups'] == 45 and diag['preparation']['valid_clip_count'] == 0
        lengths = targets['train']['lengths']
        assert [q(x) for x in diag['preparation']['exact_original_weights']] == [Fraction(1, 64 * n) for n in lengths]
        assert [q(x) for x in diag['preparation']['exact_frozen_dyadic_weights']] == [Fraction.from_float(float(Fraction(1, 64 * n))) for n in lengths]
        permutation = sorted(range(64), key=lambda i: hashlib.sha256(('hepta-head-ridge-permutation-v1:20261230:row:' + str(i)).encode()).hexdigest())
        assert diag['permuted']['row_indices'] == permutation
        assert diag['permuted']['lambda_recomputed_from_permuted_design_trace'] is True
        assert diag['permuted']['targets_and_lengths_permuted'] is False and diag['permuted']['gamma_reselected'] is False
        for item in grid + [diag['permuted']['solve']]:
            gamma = q(item['gamma'])
            assert len(item['groups']) == 45
            columns = 0
            for group in item['groups']:
                start, end = group['columns']
                assert start == columns and start < end <= 4096
                assert group['active_rows'] == [i for i, n in enumerate(lengths) if start < n]
                assert all((j < n) == (start < n) for j in (start, end - 1) for n in lengths)
                columns = end
                tau = q(group['tau_dyadic_exact'])
                tau_up = Fraction.from_float(float.fromhex(group['tau_up_hex']))
                lam = Fraction.from_float(float.fromhex(group['lambda_hex']))
                step = Fraction.from_float(float.fromhex(group['step_down_hex']))
                assert tau_up >= tau and Fraction.from_float(math.nextafter(float(tau_up), -math.inf)) < tau
                assert lam >= gamma * tau and Fraction.from_float(math.nextafter(float(lam), -math.inf)) < gamma * tau
                ideal_step = 1 / (2 * (tau_up + lam))
                assert step <= ideal_step and Fraction.from_float(math.nextafter(float(step), math.inf)) > ideal_step
                assert q(group['condition_upper_bound']) == 1 + tau / lam <= 1 + 1 / gamma
                assert group['scaled_backward_error'] <= 2 ** -36
                max_residual = max(max_residual, group['scaled_backward_error'])
                if 'LOO_denominator_min' in group:
                    assert group['LOO_denominator_min'] > 2 ** -22
                    assert group['LOO_denominator_min'] + 2 ** -30 >= float(gamma / (1 + gamma))
                    min_loo = min(min_loo, group['LOO_denominator_min'])
                checked_groups += 1
            assert columns == 4096
        gamma_selected.append(q(arm['selected_gamma']))
        arm_summary.append({'arm': arm['arm'], 'selected_gamma': q(arm['selected_gamma']), 'selected_LOO_MSE': scores[chosen],
            'selected_increment_Frobenius': grid[chosen]['delta_Frobenius'],
            'GD128_distance_to_direct': arm['GD']['snapshots']['128']['delta_distance_to_direct_Frobenius'],
            'GD512_distance_to_direct': arm['GD']['snapshots']['512']['delta_distance_to_direct_Frobenius'],
            'GD512_numeric_J_minus_direct': arm['GD']['snapshots']['512']['numeric_J_minus_direct'],
            'direct_grid_and_preparation_CPU_seconds': arm['direct_grid_and_preparation_CPU_seconds'],
            'direct_grid_and_preparation_wall_seconds': arm['direct_grid_and_preparation_wall_seconds'],
            'GD_CPU_seconds': arm['GD_CPU_seconds'], 'GD_wall_seconds': arm['GD_wall_seconds']})
    assert gamma_selected == [Fraction(1, 16)] * 4 and checked_groups == 1260
    assert solve['counts']['math']['full_batch_autograd_steps'] == 2048
    return {'checked_reported_group_diagnostics': checked_groups, 'max_reported_scaled_backward_error': max_residual,
            'min_reported_LOO_denominator': min_loo, 'arm_summary': arm_summary,
            'direct_grid_and_preparation_CPU_seconds': sum(a['direct_grid_and_preparation_CPU_seconds'] for a in solve['arms']),
            'direct_grid_and_preparation_wall_seconds': sum(a['direct_grid_and_preparation_wall_seconds'] for a in solve['arms']),
            'additional_GD_CPU_seconds': sum(a['GD_CPU_seconds'] for a in solve['arms']),
            'additional_GD_wall_seconds': sum(a['GD_wall_seconds'] for a in solve['arms']),
            'scope': 'Exact checks of reported dyadic trace/rounding/condition arithmetic and freeze/selection consistency; no reconstruction of BLAS residuals from private checkpoint/capture bytes.'}


def write_csv(path, rows):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader(); writer.writerows(rows)
    with path.open('x', newline='') as file:
        file.write(stream.getvalue())


def main():
    started, cpu = time.monotonic(), time.process_time()
    result = json.loads(read_pin(HERE / 'RESULT.original.json', RESULT_PIN))
    protocol = json.loads(read_pin(HERE / 'EVAL_PROTOCOL.declared.public.json', PROTOCOL_PIN))
    solve = json.loads(read_pin(FIT / 'SOLVE_RESULT.original.json', SOLVE_PIN))
    candidates = json.loads(read_pin(FIT / 'CANDIDATES.original.json', protocol['candidate_manifest']))
    solve_protocol = json.loads(read_pin(FIT / 'SOLVE_PROTOCOL.declared.public.json', protocol['solve_protocol']))
    a_inputs = json.loads(read_pin(HERE / 'STAGE_A_INPUTS.json', protocol['stage_A_inputs_copy']))
    for directory, pins in ((HERE, protocol['sources']), (FIT, solve_protocol['sources'])):
        for name, pin in pins.items():
            read_pin(directory / name, pin)
    read_pin(HERE / 'EVAL_RULES.declared.public.json', protocol['rules'])
    qual = json.loads(read_pin(HERE / 'QUALIFICATION.original.json', protocol['qualification_copy']))
    assert qual['status'] == 'PASS' and qual['tests_run'] == 5 and qual['real_Predictor_calls'] == qual['real_checkpoint_loads'] == 0
    for row in qual['sources']:
        read_pin(HERE / row['file'], row)
    qual2 = json.loads(read_pin(FIT / 'QUALIFICATION_V2.original.json', solve_protocol['qualification_copy']))
    assert qual2['status'] == 'PASS' and qual2['tests_run'] == 9 and qual2['real_model_calls'] == qual2['checkpoint_loads'] == 0
    for key in ('source', 'test_source'):
        read_pin(FIT / qual2[key]['file'], qual2[key])
    expected_counts = {'checkpoint_load_attempts': 4, 'checkpoint_loads_completed': 4, 'speech_model_constructions': 4,
        'predictor_attempts': 2080, 'predictor_completed': 2080, 'parameter_edit_attempts': 24, 'parameter_edits_completed': 24,
        'restore_attempts': 24, 'restores_completed': 24, 'restore_replay_batches': 960}
    assert result['counts'] == expected_counts
    assert result['schema'] == 'hepta.head-refit.evaluation-result.v1'
    assert result['status'] == 'COMPLETED_ALL_FROZEN_HEAD_CANDIDATE_REPLAYS_AND_RESTORES'
    assert result['protocol_sha256'] == PROTOCOL_PIN[1] and solve['protocol_sha256'] == protocol['solve_protocol']['sha256']
    assert all(result[k] is True for k in ('execution_completed', 'matrix_completed', 'all_before_after_identities_pass', 'external_single_speaker'))
    assert all(result[k] == 0 for k in ('gradient_calls', 'image_forward_calls', 'original_checkpoint_files_written', 'private_output_bytes'))
    assert all(result[k] is False for k in ('gamma_or_parameter_reselected', 'editable_model_value_head_scores_used', 'full_BP_replacement_claimed', 'native_generation_claimed', 'production_eligible', 'pristine_global_unseen_holdout_claimed'))
    assert result['original_identities_before'] == result['original_identities_after'] and len(result['original_identities_before']) == 50
    assert result['additional_identities_before'] == result['additional_identities_after'] and len(result['additional_identities_before']) == 51
    assert len(protocol['read_only_inputs']) == len({x['label'] for x in protocol['read_only_inputs']}) == len({x['path'] for x in protocol['read_only_inputs']}) == 51
    for row in protocol['read_only_inputs']:
        actual = result['additional_identities_before'][row['label']]
        assert all(actual[k] == row[k] for k in ('bytes', 'sha256'))
    for report in (solve, result):
        for which in ('cgroup_before', 'cgroup_terminal'):
            cap = report[which]
            assert cap['affinity'] == [0] and cap['nice'] == 15 and cap['memory.max'] == '2147483648' and cap['cpu.max'] == '100000 100000'
            assert 'oom 0\n' in cap['memory.events'] and 'oom_kill 0\n' in cap['memory.events']
    targets = rebuild_targets(protocol, a_inputs)
    solver_review = inspect_solver(solve, candidates, targets)
    table, direct_rows, exact_differences = [], [], []
    equal_y_groups, equal_mse_groups, equal_y_rows, equal_mse_rows = [], [], 0, 0
    assert [a['arm'] for a in result['arms']] == list(ARMS)
    for arm, declared, manifest in zip(result['arms'], a_inputs['arms'], candidates['arms']):
        assert arm['arm'] == declared['arm'] == manifest['arm']
        original = json.loads(read_pin(UPSTREAM / Path(declared['arm_record']['relative_path']).name, declared['arm_record']))
        assert arm['generation'] == manifest['original_generation'] == declared['generation']
        assert arm['selected_gamma'] == manifest['selected_gamma']
        assert arm['selected_storage_alias_check_pass'] is True and arm['all_original_CURRENT_tensors_unchanged'] is True
        assert [c['method'] for c in arm['candidates']] == list(METHODS[1:])
        for candidate, source in zip(arm['candidates'], manifest['methods']):
            assert candidate['method'] == source['method'] and candidate['artifact_parent_generation'] == arm['generation']
            assert all(candidate[k] is True for k in ('actual_full_payload_bytes_pass', 'all_original_parameter_bytes_restored', 'all_selected_and_unselected_parameter_ids_pass', 'original_parameter_ids_replaced_only_in_two_selected_tensors'))
            assert all(candidate['host_artifact'][k] == source['private_weights'][k] for k in ('bytes', 'sha256'))
            expected_ids = {**arm['original_parameter_ids'], EDIT_NAMES[0]: source['weight'], EDIT_NAMES[1]: source['bias']}
            identity = sha(encode_generation({'parent': arm['generation'], 'method': candidate['method'],
                'payload_sha256': source['private_weights']['sha256'], 'actual_parameters': expected_ids}))
            assert identity == candidate['runtime_generation'] and identity != arm['generation']
            assert set(candidate['restore_replays']) == set(SPLITS)
            assert all(v['all_output_bits_identical'] is True for v in candidate['restore_replays'].values())
        for split in SPLITS:
            group, target = arm['splits'][split], targets[split]
            assert group['exposure'] == protocol['datasets'][split]['exposure']
            assert [m['method'] for m in group['methods']] == list(METHODS) and group['image_forward_calls'] == 0
            anchor = 'test' if split in ('lineage_unseen', 'external') else split
            original_group = original['final_train'] if anchor == 'train' else original['final'][anchor]
            image_y = original_group['content']['continuation'][:64]
            assert group['image_anchor_split'] == anchor and sha(f64(image_y)) == group['image_anchor_identity']['sha256']
            did = result['data_identities'][split]['normalized']
            assert did['speech.source']['sha256'] == did['speech.target']['sha256'] == target['normalized_sha256']
            assert did['speech.lengths']['sha256'] == target['normalized_lengths_sha256']
            identity = objective(image_y, [-.25] * 64)
            bound = group['analytic_source_identity_upper_bound']
            assert bound['MSE'] == 0 and bound['speech_Y'] == -.25 and bound['source_equals_target'] is True and bound['is_weight_edit_or_model_ability'] is False
            verify_objective(bound['rounded_terminal_objective'], identity)
            by = {m['method']: m for m in group['methods']}; objs = {}
            for method in METHODS:
                row = by[method]
                assert len(row['MSE']) == len(row['Y']) == 64
                assert all(math.isfinite(x) and x >= 0 for x in row['MSE'])
                assert f64(row['Y']) == f64([-.25 - .5 * x for x in row['MSE']])
                assert sha(f64(row['Y'])) == row['identities']['y']['sha256'] and sha(f64(row['MSE'])) == row['identities']['mse']['sha256']
                assert row['identities']['h'] == by['unchanged']['identities']['h']
                if method != 'unchanged':
                    assert row['upstream_h_bits_equal_unchanged'] is True
                close(row['mean_MSE'], math.fsum(row['MSE']) / 64)
                weighted = math.fsum(m * n for m, n in zip(row['MSE'], target['lengths'])) / sum(target['lengths'])
                close(row['valid_sample_weighted_MSE'], weighted)
                close(row['target_signal_power'], target['target_power'])
                assert abs(row['global_SNR_db'] - 10 * math.log10(target['target_power'] / weighted)) < 2e-13
                objs[method] = objective(image_y, row['Y'])
                verify_objective(row['rounded_terminal_objective'], objs[method])
            assert f64(by['zero']['MSE']) == f64(target['zero_mse'])
            assert group['known_original_output_bits_pass'] == (split in ('train', 'validation', 'test'))
            if split in ('train', 'validation', 'test'):
                assert f64(by['unchanged']['Y']) == f64(original_group['content']['continuation'][64:])
                assert f64(by['unchanged']['MSE']) == f64(original_group['content']['speech']['per_example_mse'])
            for method in METHODS:
                row = by[method]
                diffs = {}
                for ref in ('unchanged', 'zero', 'constant', 'GD512', 'permuted'):
                    diffs[ref] = difference(objs[method], objs[ref])
                    check_difference(row['quality_vs_' + ref], diffs[ref])
                diffs['source_identity_upper_bound'] = difference(objs[method], identity)
                check_difference(row['quality_vs_source_identity_upper_bound'], diffs['source_identity_upper_bound'])
                assert diffs['source_identity_upper_bound']['interval'][1] < 0
                for ref in ('zero', 'constant', 'GD512', 'permuted'):
                    deltas = [a - b for a, b in zip(row['MSE'], by[ref]['MSE'])]
                    pair = row['paired_MSE_vs_' + ref]
                    assert pair['better'] == sum(x < 0 for x in deltas) and pair['worse'] == sum(x > 0 for x in deltas) and pair['equal'] == sum(x == 0 for x in deltas)
                    close(pair['mean_difference'], math.fsum(deltas) / 64)
                table.append({'arm': arm['arm'], 'split': split, 'method': method, 'exposure': group['exposure'],
                    'mean_MSE': row['mean_MSE'], 'valid_sample_weighted_MSE': row['valid_sample_weighted_MSE'],
                    'global_SNR_db': row['global_SNR_db'], 'F_mid': mid(objs[method]),
                    **{f'F_delta_vs_{ref}_mid': mid(diffs[ref]) for ref in diffs},
                    **{f'F_vs_{ref}_decision': diffs[ref]['decision'] for ref in diffs},
                    'paired_better_than_zero': row['paired_MSE_vs_zero']['better'],
                    'paired_worse_than_zero': row['paired_MSE_vs_zero']['worse'],
                    'paired_equal_zero': row['paired_MSE_vs_zero']['equal'],
                    'forward_CPU_seconds': row['CPU_seconds'], 'forward_wall_seconds': row['wall_seconds']})
                exact_differences.append({'arm': arm['arm'], 'split': split, 'method': method, 'objective': objs[method], 'differences': diffs})
            d = by['direct']; pg = by['GD512']
            y_equal = f64(d['Y']) == f64(pg['Y'])
            mse_equal = f64(d['MSE']) == f64(pg['MSE'])
            if y_equal:
                equal_y_groups.append([arm['arm'], split])
            if mse_equal:
                equal_mse_groups.append([arm['arm'], split])
            equal_y_rows += sum(f64([x]) == f64([y]) for x, y in zip(d['Y'], pg['Y']))
            equal_mse_rows += sum(f64([x]) == f64([y]) for x, y in zip(d['MSE'], pg['MSE']))
            direct_rows.append({'arm': arm['arm'], 'split': split,
                **{m + '_mean_MSE': by[m]['mean_MSE'] for m in METHODS},
                'direct_MSE_relative_to_zero': d['mean_MSE'] / by['zero']['mean_MSE'] - 1,
                **{f'direct_F_delta_vs_{ref}_mid': mid(difference(objs['direct'], objs[ref])) for ref in ('unchanged', 'zero', 'constant', 'GD512', 'permuted')},
                'direct_better_than_zero_rows': d['paired_MSE_vs_zero']['better'],
                'direct_worse_than_zero_rows': d['paired_MSE_vs_zero']['worse'],
                'direct_better_than_constant_rows': d['paired_MSE_vs_constant']['better'],
                'direct_worse_than_constant_rows': d['paired_MSE_vs_constant']['worse'],
                'direct_global_SNR_db': d['global_SNR_db'],
                'direct_GD512_all_64_Y_bits_equal': y_equal, 'direct_GD512_all_64_MSE_bits_equal': mse_equal})
    assert len(table) == 140 and len(direct_rows) == 20
    assert all(x['direct_F_delta_vs_unchanged_mid'] > 0 for x in direct_rows)
    assert sum(x['direct_F_delta_vs_zero_mid'] < 0 for x in direct_rows) == 18
    assert sum(x['direct_F_delta_vs_constant_mid'] < 0 for x in direct_rows) == 18
    assert all(x['direct_F_delta_vs_zero_mid'] < 0 and x['direct_F_delta_vs_constant_mid'] < 0 for x in direct_rows if x['split'] != 'train')
    assert all(x['direct_worse_than_zero_rows'] == 64 for x in direct_rows if x['split'] == 'external')
    review = {'schema': 'hepta.head-refit.independent-result-review.v1', 'status': 'PASS_NEGATIVE_SCIENTIFIC_RESULT_RETAINED',
        'result': {'bytes': RESULT_PIN[0], 'sha256': RESULT_PIN[1]}, 'protocol': {'bytes': PROTOCOL_PIN[0], 'sha256': PROTOCOL_PIN[1]},
        'source_sha256': sha(Path(__file__).read_bytes()), 'objective_intervals_rederived_exactly': 140,
        'analytic_source_identity_bounds_rederived_exactly': 20, 'exact_F_comparisons_rederived': 840,
        'FSDD_rows_rebuilt_from_pinned_WAV_prefixes': 256, 'external_prepared_PCM_rows_checked': 64,
        'unique_zero_MSE_rows_rederived_exactly': 320, 'zero_MSE_rows_compared_across_four_arms': 1280,
        'reported_original_identities_before_after_equal': 50, 'reported_additional_identities_before_after_equal': 51,
        'content_bound_candidate_runtime_generations_checked': 24, 'complete_restored_split_outputs_checked': 120,
        'source_qualification_and_result_pins_pass': True, 'all_originals_and_restores_pass': True,
        'counts': expected_counts, 'solver_review': solver_review,
        'direct_better_than_unchanged_groups': 20, 'direct_worse_than_zero_groups': 18, 'direct_worse_than_constant_groups': 18,
        'non_TRAIN_direct_worse_than_zero_and_constant_groups': 16, 'external_direct_worse_than_zero_arm_rows': 256,
        'direct_GD512_all_Y_bits_equal_groups': equal_y_groups, 'direct_GD512_all_Y_bits_equal_groups_count': len(equal_y_groups),
        'direct_GD512_equal_Y_words': equal_y_rows, 'direct_GD512_total_Y_words': 1280,
        'direct_GD512_all_MSE_bits_equal_groups': equal_mse_groups, 'direct_GD512_all_MSE_bits_equal_groups_count': len(equal_mse_groups),
        'direct_GD512_equal_MSE_words': equal_mse_rows,
        'max_direct_GD512_mean_MSE_absolute_difference': max(abs(x['direct_mean_MSE'] - x['GD512_mean_MSE']) for x in direct_rows),
        'selected_gamma_in_all_arms': {'numerator': '1', 'denominator': '16'},
        'full_table': table, 'direct_comparison_table': direct_rows, 'exact_F_differences': exact_differences,
        'additional_checkpoint_loads': 0, 'additional_model_forward_calls': 0, 'additional_gradient_calls': 0,
        'solve_wall_seconds': solve['wall_seconds'], 'solve_CPU_seconds': solve['CPU_seconds'],
        'evaluation_wall_seconds': result['wall_seconds'], 'evaluation_CPU_seconds': result['CPU_seconds'],
        'solve_peak_memory_bytes': int(solve['cgroup_terminal']['memory.peak']),
        'evaluation_peak_memory_bytes': int(result['cgroup_terminal']['memory.peak']),
        'review_wall_seconds': time.monotonic() - started, 'review_CPU_seconds': time.process_time() - cpu,
        'review_limitations': ['Actual nonzero reconstruction bytes are hashed, not re-serialized here; this audit independently verifies their saved MSE/Y arithmetic and source-bound execution evidence, without re-running Predictor.',
            'Reported solve residuals are checked against declared thresholds; no new private checkpoint/capture tensor linear algebra is performed.',
            'The 24 payloads remain private remotely; local audit checks their frozen manifest and independently recorded remote byte/hash custody, not a new local payload deserialization.',
            'Source-copy identity is an analytic upper bound for this self-reconstruction task, not a learned model ability.',
            'Exposed development, project-exposed lineage-only FSDD and single-speaker cross-corpus with incomplete historical audit remain distinct.'],
        'production_eligible': False}
    raw = (json.dumps(serial(review), ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with (HERE / 'INDEPENDENT_RESULT_REVIEW.public.json').open('xb') as f:
        f.write(raw)
    write_csv(HERE / 'G_QUALITY_140_ROWS.csv', table)
    write_csv(HERE / 'G_DIRECT_COMPARISON_20_ROWS.csv', direct_rows)
    print(json.dumps({'status': review['status'], 'review_bytes': len(raw), 'review_sha256': sha(raw),
        'groups': 140, 'comparisons': 840, 'direct_worse_zero': 18, 'non_TRAIN_negative': 16,
        'direct_GD512_all_Y_bits_equal_groups_count': len(equal_y_groups), 'direct_GD512_equal_Y_words': equal_y_rows,
        'direct_GD512_all_MSE_bits_equal_groups_count': len(equal_mse_groups), 'direct_GD512_equal_MSE_words': equal_mse_rows,
        'max_direct_GD512_mean_MSE_difference': review['max_direct_GD512_mean_MSE_absolute_difference'],
        'review_wall_seconds': review['review_wall_seconds'], 'review_CPU_seconds': review['review_CPU_seconds']}))


if __name__ == '__main__':
    main()
