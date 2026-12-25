"""One preregistered IID support-risk experiment on a fixed finite corpus.

No sampling or model import occurs until main. All draws are retained, including
repeats and support hits. The field, model, corpus and arithmetic profile are fixed.
"""
import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import math
import os
from pathlib import Path
import platform
import resource
import secrets
import sys
import time

ENTRY_WALL = time.monotonic()
ENTRY_CPU = time.process_time()


def sha(path):
    with Path(path).open('rb') as stream:
        result = hashlib.sha256()
        for block in iter(lambda: stream.read(1048576), b''):
            result.update(block)
    return result.hexdigest()


def save_new(path, obj):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(obj, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--family', required=True, type=Path)
    parser.add_argument('--model', required=True, type=Path)
    parser.add_argument('--corpus', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--manifest-sha256', required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    family = args.family.resolve()
    study = family.parent
    if here != family/'population_iid_v1' or args.output.resolve() != here/'run_v1':
        raise ValueError('only the frozen source location and new run_v1 are accepted')
    manifest_path = here/'SOURCE_MANIFEST.json'
    if sha(manifest_path) != args.manifest_sha256:
        raise ValueError('external source manifest mismatch')
    manifest = json.loads(manifest_path.read_text())
    for name, expected in manifest['source_sha256'].items():
        if sha(here/name) != expected:
            raise ValueError('runner source mismatch: '+name)
    protocol = json.loads((here/'PROTOCOL.json').read_text())
    args.output.mkdir(parents=False, exist_ok=False)
    out = args.output
    bound_paths = {}
    runtime = snapshot = head = field = np = hidden_store = row_stream = None
    observations = []
    attempt = None
    observed_contexts = set()
    model_wall = model_cpu = apply_wall = apply_cpu = 0.0
    loop_wall = loop_cpu = None
    samples = None
    failure = None
    state = {
        'schema': 'pft.local-field.finite-corpus-iid.v1',
        'completed': False,
        'protocol_sha256': sha(here/'PROTOCOL.json'),
        'source_manifest_sha256': sha(manifest_path),
        'field_promotion_or_refit': False,
        'candidate_fits': 0,
        'model_parameter_writes': 0,
        'autograd_gradient_calls': 0,
        'planned_draws': protocol['sample_size'],
        'completed_draws': 0,
        'support_hits': 0,
        'field_apply_calls_started': 0,
        'field_apply_calls': 0,
        'finalization_errors': [],
        'distinct_contexts_evaluated': None,
        'failure': None,
        'scope': protocol['claim_scope'],
        'runtime_assumptions': protocol['runtime_assumptions'],
    }
    before_sources = {name: sha(here/name) for name in manifest['source_sha256']}
    before_sources['SOURCE_MANIFEST.json'] = sha(manifest_path)
    deadline = ENTRY_WALL + protocol['execution']['soft_stop_seconds']
    try:
        for scope, files in protocol['frozen_sha256'].items():
            if scope not in ('family', 'study'):
                raise ValueError('unrecognized frozen dependency scope')
            base = family if scope == 'family' else study
            for relative, expected in files.items():
                path = base/relative
                if sha(path) != expected:
                    raise ValueError('frozen dependency identity mismatch: '+scope+'/'+relative)
                bound_paths[scope+'/'+relative] = (path, expected)
        profile = json.loads((study/'fresh64/RUNTIME_PROFILE.json').read_text())
        if platform.python_version() != profile['python']:
            raise ValueError('Python version differs from frozen profile')
        package_versions = {name: importlib.metadata.version(name) for name in profile['packages']}
        if package_versions != profile['packages']:
            raise ValueError('package versions differ from frozen profile')
        for name, expected in profile['model_files'].items():
            path = args.model/name
            if sha(path) != expected:
                raise ValueError('pinned model file differs: '+name)
            bound_paths['model/'+name] = (path, expected)
        if args.corpus.stat().st_size != protocol['corpus']['bytes'] or sha(args.corpus) != protocol['corpus']['sha256']:
            raise ValueError('full corpus identity differs')
        bound_paths['corpus'] = (args.corpus, protocol['corpus']['sha256'])
        bound = json.loads((family/'theory/population_risk_v2/run_v1/RESULTS.json').read_text())
        if not (bound['schema'] == 'pft.local-field.population-risk-bound.v2'
                and bound['completed'] is True and bound['all_exact_checks_passed'] is True
                and bound['source_inputs_unchanged'] is True
                and bound['runtime_normalizer_equals_saved_qbar_required'] is False
                and bound['global_increment_upper'] == 17
                and bound['iid_zero_hit_design']['minimum_n'] == protocol['sample_size']):
            raise ValueError('reviewed v2 bound prerequisites fail')
        state['bound_result_sha256'] = sha(family/'theory/population_risk_v2/run_v1/RESULTS.json')
        for key, value in profile['environment_overrides'].items():
            os.environ[key] = value
        import_wall, import_cpu = time.monotonic(), time.process_time()
        import numpy as np
        from tokenizers import Tokenizer
        sys.path.insert(0, str(study/'fresh64'))
        frozen_runtime = load_module(study/'fresh64/runtime.py', 'iid_frozen_runtime')
        frozen_field = load_module(family/'field.py', 'iid_frozen_field')
        state['imports_wall_seconds'] = time.monotonic()-import_wall
        state['imports_cpu_seconds'] = time.process_time()-import_cpu
        state['software'] = {'python': platform.python_version(), 'packages': package_versions,
                             'machine': platform.machine(), 'profile': profile['runtime']}
        prep_wall, prep_cpu = time.monotonic(), time.process_time()
        text = args.corpus.read_bytes().decode('utf-8', errors='strict')
        tokens = np.asarray(Tokenizer.from_file(str(args.model/'tokenizer.json')).encode(
            text, add_special_tokens=False).ids, dtype=np.int64)
        if tokens.ndim != 1 or len(tokens) <= 128 or np.any(tokens < 0) or np.any(tokens >= 50304):
            raise ValueError('complete token sequence fails the fixed vocabulary/window contract')
        tokens.setflags(write=False)
        width = protocol['context_tokens']
        count = protocol['sample_size']
        eligible = len(tokens)-width
        # One ordered draw list, independent of all subsequently observed model outcomes.
        # SystemRandom/randbelow is assumed to provide independent uniform draws.
        starts = [width+secrets.randbelow(eligible) for _ in range(count)]
        indices = np.asarray(starts, dtype=np.int64)
        labels = tokens[indices].copy()
        samples = {
            'schema': 'pft.local-field.finite-corpus-iid-draws.v1',
            'distribution': protocol['distribution'],
            'corpus_sha256': protocol['corpus']['sha256'],
            'tokenizer_sha256': profile['model_files']['tokenizer.json'],
            'tokens_sha256': hashlib.sha256(tokens.tobytes(order='C')).hexdigest(),
            'total_token_count': len(tokens),
            'eligible_label_index_first': width,
            'eligible_label_index_last': len(tokens)-1,
            'population_size': eligible,
            'sample_size': count,
            'sampling_with_replacement': True,
            'labels_positions_in_draw_order': starts,
            'unique_label_positions': len(set(starts)),
            'duplicates_retained': count-len(set(starts)),
            'prior_panel_overlap_filter': False,
            'draws_written_before_model_loading': True,
            'source_manifest_sha256': sha(manifest_path),
        }
        save_new(out/'SAMPLES.json', samples)
        # Retain completed hidden rows even if a supervisor ends the run unexpectedly.
        hidden_store = np.lib.format.open_memmap(out/'HIDDEN.partial.npy', mode='w+',
                                                dtype=np.float32, shape=(count, 128))
        hidden_store[:] = np.nan
        hidden_store.flush()
        with np.load(family/'cloud_fit_v1/run_v1/FIELD.npz', allow_pickle=False) as pack:
            field = frozen_field.LocalParameterField(pack['centers'], pack['radii2'],
                                                     pack['labels'], pack['amplitudes'])
        for arr in (field.centers, field.radii2, field.labels, field.amplitudes, field.norms2):
            arr.setflags(write=False)
        state['runtime_norms2_sha256'] = hashlib.sha256(field.norms2.tobytes(order='C')).hexdigest()
        state['data_and_field_preparation_wall_seconds'] = time.monotonic()-prep_wall
        state['data_and_field_preparation_cpu_seconds'] = time.process_time()-prep_cpu
        load_wall, load_cpu = time.monotonic(), time.process_time()
        runtime, snapshot, head = frozen_runtime.load_model(args.model, profile, deadline)
        state['model_loading_wall_seconds'] = time.monotonic()-load_wall
        state['model_loading_cpu_seconds'] = time.process_time()-load_cpu
        state['parent_state_before'] = runtime.state_digest()
        state['tensors_bound'] = len(snapshot['tensors'])
        row_stream = (out/'ROWS.jsonl').open('x', encoding='utf-8')
        loop_wall, loop_cpu = time.monotonic(), time.process_time()
        for j, position in enumerate(starts):
            if time.monotonic() > deadline:
                raise TimeoutError('frozen soft deadline reached; retain this draw list and completed prefix')
            attempt = {'draw': j, 'label_position': position, 'target_label': int(labels[j]),
                       'stage': 'before_model_observation', 'completed': False, 'arrays': {}}
            context = tokens[position-width:position]
            observed_contexts.add(hashlib.sha256(context.tobytes(order='C')).digest())
            w, c = time.monotonic(), time.process_time()
            try:
                hidden, parent = runtime.observation(context)
            finally:
                model_wall += time.monotonic()-w
                model_cpu += time.process_time()-c
            attempt['arrays'].update(hidden=hidden, parent_logits=parent)
            attempt['stage'] = 'model_observation_returned'
            hidden_store[j] = hidden[0]
            w, c = time.monotonic(), time.process_time()
            state['field_apply_calls_started'] += 1
            try:
                candidate, info = field.apply(hidden, parent)
            finally:
                apply_wall += time.monotonic()-w
                apply_cpu += time.process_time()-c
            state['field_apply_calls'] += 1
            attempt['arrays']['candidate_logits'] = candidate
            for name in ('active', 'distances2', 'gates', 'ratios', 'correction'):
                if name in info:
                    attempt['arrays']['field_'+name] = info[name]
            attempt['stage'] = 'field_apply_returned_before_row_validation'
            cell_ids = np.flatnonzero(info['active'][0])
            if len(cell_ids) > 1:
                raise AssertionError('expanded supports should be disjoint')
            cell = int(cell_ids[0]) if len(cell_ids) else -1
            same_words = bool(np.array_equal(candidate.view(np.uint32), parent.view(np.uint32)))
            alias = candidate is parent
            if cell < 0 and (not alias or not same_words):
                raise AssertionError('inactive sample did not retain the exact parent logits alias')
            logit_increment = 0.0
            loss_change = 0.0
            changed_label = -1
            parent_changed = parent_target = parent_lse = None
            if cell >= 0:
                state['support_hits'] += 1
                changed_label = int(field.labels[cell])
                parent_changed = float(parent[0, changed_label])
                parent_target = float(parent[0, labels[j]])
                logit_increment = float(candidate[0, changed_label])-parent_changed
                if not (0.0 <= logit_increment <= 17.0):
                    raise AssertionError('observed logit increment violates the frozen conditional bound')
                base = parent[0].astype(np.float64)
                peak = float(base.max())
                parent_lse = peak+float(np.log(np.exp(base-peak).sum(dtype=np.float64)))
                p_changed = math.exp(parent_changed-parent_lse)
                loss_change = math.log1p(p_changed*math.expm1(logit_increment))
                if int(labels[j]) == changed_label:
                    loss_change -= logit_increment
                if not math.isfinite(loss_change):
                    raise FloatingPointError('descriptive NLL calculation was not finite')
            row = {
                'draw': j, 'label_position': position, 'target_label': int(labels[j]),
                'active_cell': cell, 'support_hit': cell >= 0,
                'minimum_distance2_over_radius2': float((info['distances2'][0]/field.radii2).min()),
                'parent_alias_returned': alias, 'all_logit_words_equal': same_words,
                'changed_label': changed_label, 'effective_f32_logit_increment': logit_increment,
                'nll_change_f64_descriptive': loss_change,
                'parent_changed_logit': parent_changed, 'parent_target_logit': parent_target,
                'parent_logsumexp_f64': parent_lse,
            }
            hidden_store[j] = hidden[0]
            row_stream.write(json.dumps(row, sort_keys=True, allow_nan=False)+'\n')
            row_stream.flush()
            observations.append(row)
            state['completed_draws'] = j+1
            attempt = None
            if (j+1) % 128 == 0:
                hidden_store.flush()
                os.fsync(row_stream.fileno())
                print(json.dumps({'completed_draws': j+1, 'support_hits': state['support_hits'],
                                  'elapsed_seconds': time.monotonic()-ENTRY_WALL}), flush=True)
        state['model_observation_wall_seconds'] = model_wall
        state['model_observation_cpu_seconds'] = model_cpu
        state['field_apply_wall_seconds'] = apply_wall
        state['field_apply_cpu_seconds'] = apply_cpu
        state['observation_loop_wall_seconds'] = time.monotonic()-loop_wall
        state['observation_loop_cpu_seconds'] = time.process_time()-loop_cpu
        state['distinct_contexts_evaluated'] = len(observed_contexts)
        state['completed'] = state['completed_draws'] == count
    except Exception as exc:
        message = str(exc)
        for value, replacement in [(str(family), '<FAMILY>'), (str(args.model), '<MODEL>'),
                                   (str(args.corpus), '<CORPUS>'), (str(out), '<OUTPUT>')]:
            message = message.replace(value, replacement)
        failure = {'type': type(exc).__name__, 'message': message}
        state['failure'] = failure
    finally:
        def retain_finalization_error(stage, exc):
            message = str(exc)
            for value, replacement in [(str(out), '<OUTPUT>'), (str(family), '<FAMILY>'),
                                       (str(args.model), '<MODEL>'), (str(args.corpus), '<CORPUS>')]:
                message = message.replace(value, replacement)
            state['finalization_errors'].append({'stage': stage, 'type': type(exc).__name__, 'message': message})

        state['model_observation_wall_seconds'] = model_wall
        state['model_observation_cpu_seconds'] = model_cpu
        state['field_apply_wall_seconds'] = apply_wall
        state['field_apply_cpu_seconds'] = apply_cpu
        state['distinct_contexts_attempted'] = len(observed_contexts)
        if loop_wall is not None:
            state['observation_loop_wall_seconds'] = time.monotonic()-loop_wall
            state['observation_loop_cpu_seconds'] = time.process_time()-loop_cpu
        if row_stream is not None:
            try:
                row_stream.flush()
                os.fsync(row_stream.fileno())
                row_stream.close()
            except Exception as exc:
                retain_finalization_error('rows_flush', exc)
        if attempt is not None:
            try:
                attempt_record = {k: v for k, v in attempt.items() if k != 'arrays'}
                attempt_record['arrays_returned_before_failure'] = sorted(attempt['arrays'])
                attempt_record['scope'] = 'Retains every array returned to this caller before the failing gate. Outputs never returned by a failing frozen model API are unavailable.'
                if attempt['arrays']:
                    np.savez_compressed(out/'FAILED_ATTEMPT.npz', **attempt['arrays'])
                    attempt_record['array_archive_sha256'] = sha(out/'FAILED_ATTEMPT.npz')
                save_new(out/'FAILED_ATTEMPT.json', attempt_record)
                state['failed_attempt_retained'] = True
            except Exception as exc:
                state['failed_attempt_retained'] = False
                retain_finalization_error('failed_attempt', exc)
        if hidden_store is not None:
            try:
                hidden_store.flush()
                k = state['completed_draws']
                if len(observations) != k:
                    raise AssertionError('retained observation count differs from completed prefix')
                np.savez_compressed(out/'OBSERVATIONS.npz',
                                    hidden=np.asarray(hidden_store[:k]),
                                    label_positions=np.asarray([r['label_position'] for r in observations], dtype=np.int64),
                                    target_labels=np.asarray([r['target_label'] for r in observations], dtype=np.int64),
                                    active_cells=np.asarray([r['active_cell'] for r in observations], dtype=np.int64),
                                    minimum_ratios=np.asarray([r['minimum_distance2_over_radius2'] for r in observations], dtype=np.float64),
                                    all_logit_words_equal=np.asarray([r['all_logit_words_equal'] for r in observations], dtype=np.bool_),
                                    parent_alias_returned=np.asarray([r['parent_alias_returned'] for r in observations], dtype=np.bool_),
                                    nll_changes=np.asarray([r['nll_change_f64_descriptive'] for r in observations], dtype=np.float64))
                # Only discard this run's redundant partial file after exact readback.
                with np.load(out/'OBSERVATIONS.npz', allow_pickle=False) as saved:
                    if not np.array_equal(saved['hidden'].view(np.uint32), np.asarray(hidden_store[:k]).view(np.uint32)):
                        raise AssertionError('compressed hidden readback differs; retain partial file')
                del hidden_store
                if attempt is None or state.get('failed_attempt_retained') is True:
                    (out/'HIDDEN.partial.npy').unlink()
                else:
                    state['partial_hidden_retained_for_failed_attempt'] = True
            except Exception as exc:
                retain_finalization_error('observations_archive', exc)
        if runtime is not None:
            try:
                state['model_counters'] = runtime.counter
                state['parent_state_after'] = runtime.state_digest()
                state['parent_state_unchanged'] = state['parent_state_after'] == state.get('parent_state_before')
                state['gradient_and_training_metadata_unchanged'] = (
                    all(p.grad is None and p.requires_grad == snapshot['requires_grad'][name]
                        for name, p in runtime.model.named_parameters())
                    and all(m.training == snapshot['training'][name]
                            for name, m in runtime.model.named_modules()))
                state['runtime_norms2_unchanged'] = hashlib.sha256(field.norms2.tobytes(order='C')).hexdigest() == state['runtime_norms2_sha256']
            except Exception as exc:
                retain_finalization_error('model_and_field_readback', exc)
        state['frozen_files_unchanged'] = {}
        state['runner_sources_unchanged'] = {}
        for label, collection, destination in (
                ('frozen', bound_paths, state['frozen_files_unchanged']),
                ('runner', {name: (here/name, expected) for name, expected in before_sources.items()}, state['runner_sources_unchanged'])):
            for name, (path, expected) in collection.items():
                try:
                    destination[name] = path.exists() and sha(path) == expected
                except Exception as exc:
                    destination[name] = False
                    retain_finalization_error(label+'/'+name, exc)
        n = protocol['sample_size']
        exact_tail = 20*pow(1699, n) <= pow(1700, n)
        immutable = (all(state['frozen_files_unchanged'].values())
                     and all(state['runner_sources_unchanged'].values())
                     and state.get('parent_state_unchanged', False)
                     and state.get('gradient_and_training_metadata_unchanged', False)
                     and state.get('runtime_norms2_unchanged', False))
        counters = state.get('model_counters', {})
        operational = bool(state['completed'] and failure is None and immutable
                           and not state['finalization_errors']
                           and all(counters.get(key) == n for key in
                                   ('backbone_calls_started', 'backbone_calls', 'head_calls_started',
                                    'head_calls', 'prompts_started', 'prompts'))
                           and counters.get('input_tokens') == n*protocol['context_tokens']
                           and counters.get('input_tokens_started') == n*protocol['context_tokens']
                           and state['field_apply_calls_started'] == n and state['field_apply_calls'] == n)
        state['all_operational_checks_passed'] = operational
        zero_hit_pass = operational and state['support_hits'] == 0 and exact_tail
        state['registered_zero_hit_risk_gate_passed'] = zero_hit_pass
        state['inference'] = {
            'confidence_level': 0.95,
            'tail_failure_probability': '1/20',
            'condition': 'Complete fixed-n experiment with zero native support hits and unchanged frozen inputs/profile; iid uniform sampling assumed.',
            'gate_passed': zero_hit_pass,
            'exact_integer_design_check': exact_tail,
            'support_probability_upper_approx': -math.expm1(math.log(1/20)/n) if zero_hit_pass else None,
            'positive_expected_nll_change_upper_budget': 0.01 if zero_hit_pass else None,
            'absolute_expected_nll_change_upper_budget': 0.01 if zero_hit_pass else None,
            'claim_distribution': protocol['distribution'],
            'interpretation': 'A frequentist one-sided fixed-n bound on this fixed finite-corpus distribution. No inference for general language, altered banks, online updates or arbitrary sampling laws.',
            'positive_hit_policy': 'Retain all 5092 draws and report the preregistered gate as failed. No sample replacement, filtering or new-bank fit.',
        }
        if observations:
            changes = [r['nll_change_f64_descriptive'] for r in observations]
            state['observed_summary'] = {
                'minimum_distance2_over_radius2': min(r['minimum_distance2_over_radius2'] for r in observations),
                'exact_unchanged_logit_rows': sum(r['all_logit_words_equal'] for r in observations),
                'alias_return_rows': sum(r['parent_alias_returned'] for r in observations),
                'mean_nll_change_f64_descriptive': sum(changes)/len(changes),
                'maximum_positive_nll_change_f64_descriptive': max(0.0, max(changes)),
                'all_nll_changes_exact_zero_by_alias': all(r['parent_alias_returned'] and r['all_logit_words_equal'] for r in observations),
            }
        state['entry_window_wall_seconds'] = time.monotonic()-ENTRY_WALL
        state['entry_window_cpu_seconds'] = time.process_time()-ENTRY_CPU
        state['peak_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        state['timing_scope'] = 'After stdlib imports, before argument parsing through verification; excludes final RESULTS save and interpreter startup.'
        state['artifacts'] = {}
        for path in out.iterdir():
            if path.is_file():
                try:
                    state['artifacts'][path.name] = {'bytes': path.stat().st_size, 'sha256': sha(path)}
                except Exception as exc:
                    retain_finalization_error('artifact_identity/'+path.name, exc)
        if state['finalization_errors']:
            state['all_operational_checks_passed'] = False
            state['registered_zero_hit_risk_gate_passed'] = False
            state['inference']['gate_passed'] = False
            for name in ('support_probability_upper_approx', 'positive_expected_nll_change_upper_budget',
                         'absolute_expected_nll_change_upper_budget'):
                state['inference'][name] = None
        save_new(out/'RESULTS.json', state)
    print(json.dumps({'completed': state['completed'], 'completed_draws': state['completed_draws'],
                      'support_hits': state['support_hits'],
                      'registered_zero_hit_risk_gate_passed': state['registered_zero_hit_risk_gate_passed'],
                      'results_sha256': sha(out/'RESULTS.json')}, sort_keys=True), flush=True)
    return 0 if state['registered_zero_hit_risk_gate_passed'] else 2


if __name__ == '__main__':
    sys.exit(main())
