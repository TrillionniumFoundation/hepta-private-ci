"""Complete new output gate; no solver, graph reconstruction, codec or ML replay."""
import argparse
from fractions import Fraction as F
import os
from pathlib import Path
import stat

from portfolio_driver_inputs import FILE_CAPS, POSTERIOR_FILES, validate_process
from portfolio_driver_sources import (ARMS, POSTERIOR_DRIVER_SHA, POSTERIOR_SHA, READER_SHA,
    SOLVER_SHA, TRAIN_PREFIXES, admit, bootstrap, digest, need, sha)


def fraction(value):
    need(type(value) is list and len(value) == 2
         and all(type(v) is str and 0 < len(v) <= 4096 for v in value), 'Exact bounded rational pair')
    result = F(int(value[0]), int(value[1]))
    need([str(result.numerator), str(result.denominator)] == value, 'Canonical reduced rational')
    return result


def interval(value):
    need(type(value) is list and len(value) == 2, 'Complete interval endpoints')
    low, high = map(fraction, value)
    need(low <= high, 'Ordered recorded interval')
    return low, high


def projection_metrics(projection, model):
    terminals = {row['key']: row for row in model['terminals']}
    rows = projection['terminal_mass']
    need(len(rows) == len(terminals) == 584 and len({key for key, _ in rows}) == 584
         and {key for key, _ in rows} == set(terminals), 'Complete unique physical terminal namespace')
    masses = {key: fraction(value) for key, value in rows}
    need(all(value > 0 for value in masses.values()) and sum(masses.values()) == 1,
         'Positive probability masses, never tilted weights or pseudo sample counts')
    modal = tuple(sum(masses[key] * fraction(terminals[key]['quality'][i]) for key in masses) for i in range(4))
    depths = tuple(sum((masses[key] for key in masses if terminals[key]['depth'] == i), F(0)) for i in range(3))
    expected = dict(modal_means=modal, depth_masses=depths,
        failure_mass=sum((masses[key] for key in masses if not terminals[key]['completed']), F(0)),
        joint_quality=sum(masses[key] * (fraction(terminals[key]['reward']) + fraction(terminals[key]['fee'])) for key in masses),
        fee=sum(masses[key] * fraction(terminals[key]['fee']) for key in masses),
        reward=sum(masses[key] * fraction(terminals[key]['reward']) for key in masses),
        explicit_stop_mass=depths[0] + depths[1])
    metrics = projection['metrics']
    need(set(metrics) == set(expected) | {'phase_compute_in_fee'}
         and metrics['phase_compute_in_fee'] is False, 'Original fee scope is explicit')
    for name, value in expected.items():
        actual = tuple(map(fraction, metrics[name])) if type(value) is tuple else fraction(metrics[name])
        need(actual == value, 'Exact saved terminal-law metric arithmetic: ' + name)
    return expected


def policy_rows(policy, model, identity):
    need(type(policy) is dict and set(policy) == {'model_identity', 'rows'}
         and policy['model_identity'] == identity, 'Policy binds only this fixed model')
    rows = policy['rows']
    nodes = {node['state_id'] for node in model['nodes']}
    need(len(rows) == len(nodes) and len({sid for sid, _ in rows}) == len(nodes)
         and {sid for sid, _ in rows} == nodes, 'Complete public-state policy table')
    for _sid, counts in rows:
        need(type(counts) is list and len(counts) == 5 and all(type(v) is int and 1 <= v <= 12 for v in counts)
             and sum(counts) == 16, 'Every action keeps its original positive support floor')
    return dict(rows)


def verify_graph(index, binding, checkpoints, original_batch, read, parse):
    prefix, stem = TRAIN_PREFIXES[index], 'graphs/graph_%02d' % index
    need(binding['prefix'] == prefix and binding['checkpoint_index'] == index
         and binding['checkpoint'] == checkpoints[index]
         and binding['original_posterior_descriptor'] == original_batch['posterior']
         and binding['reconstructed_posterior_identity'] ==
             {key: original_batch['posterior'][key] for key in ('bytes', 'sha256')}
         and binding['reconstructed_posterior_byte_equal'] is True,
         'Fixed index, exact original proposal checkpoint and complete posterior byte comparison')
    need(binding['original_model_identity'] == original_batch['model_identity']
         and binding['cohort_identity'] == original_batch['cohort_prior_identity']
         and binding['contracts'] == ['free_CE', 'hard_failure_zero']
         and binding['terminal_sources'] == 584 and binding['conditional_atoms'] == 648,
         'Original fixed cohort, complete source coverage and both fixed contracts')
    def descriptor(item, name, cap):
        need(type(item) is dict and set(item) == {'name', 'bytes', 'sha256'} and item['name'] == name,
             'Exact new graph member descriptor')
        raw = read(name, cap)
        need(type(item['bytes']) is int and item['bytes'] == len(raw) and item['sha256'] == sha(raw),
             'Whole new graph member identity')
        return raw
    trees = parse(descriptor(binding['original_trees'], stem + '/ORIGINAL_TREES.private.json', 3 * 1024**2), 3 * 1024**2)
    need(trees['prefix'] == prefix and trees['checkpoint_sha256'] == checkpoints[index]['descriptor']['sha256']
         and len(trees['trees']) == 8, 'Eight complete original training trees in one lossless container')
    for position, tree in enumerate(trees['trees']):
        raw = bytes.fromhex(tree['exact_original_bytes_hex'])
        original = original_batch['original_trees'][position]
        need(tree['position'] == position and tree['context_index'] == position + 8
             and tree['archive_member'] == prefix + '/tree_%02d.json' % position
             and tree['retained_member'] == original
             and tree['bytes'] == original['bytes'] == len(raw)
             and tree['sha256'] == original['sha256'] == sha(raw), 'No partial or substituted original tree words')
    model_raw = descriptor(binding['solver_model'], stem + '/SOLVER_MODEL.private.json', 4 * 1024**2)
    model = parse(model_raw, 4 * 1024**2)
    need(sha(model_raw) == binding['model_identity']
         and model['original_model_identity'] == binding['original_model_identity']
         and model['checkpoint_sha256'] == checkpoints[index]['descriptor']['sha256']
         and model['batch_prefix'] == prefix and len(model['terminals']) == 584
         and len(model['kernels']) == 5 * len(model['nodes'])
         and sum(len(row['atoms']) for row in model['kernels']) == 648,
         'Complete exact fixed solver model and kernel namespace')
    baseline = parse(descriptor(binding['baseline'], stem + '/BASELINE.private.json', 2 * 1024**2), 2 * 1024**2)
    need(baseline['policy']['model_identity'] == binding['model_identity']
         and dict(baseline['projection']['terminal_mass']) == dict(model['original_projection'])
         and baseline['ce_interval'] == binding['baseline_ce_interval'], 'Complete original actor baseline')
    masses = baseline['projection']['terminal_mass']
    need(len(masses) == 584 and len({key for key, _ in masses}) == 584
         and all(fraction(p) > 0 for _, p in masses) and sum(fraction(p) for _, p in masses) == 1,
         'Original physical model masses remain exact positive probabilities')
    old_low, old_high = interval(baseline['ce_interval'])
    old_metrics = projection_metrics(baseline['projection'], model)
    original_policy = policy_rows(baseline['policy'], model, binding['model_identity'])
    actions = ('text', 'image', 'audio', 'video', 'STOP')
    need(all(original_policy[node['state_id']] == [next(row['original_units'] for row in model['kernels']
         if row['state_id'] == node['state_id'] and row['action'] == action) for action in actions]
         for node in model['nodes']), 'Baseline retains the original actor counts')
    need(type(binding['elapsed_nanoseconds']) is int and binding['elapsed_nanoseconds'] >= 0
         and binding['all_five_actions_retained'] is True
         and all(binding[k] is False for k in ('natural_model_or_codec_executed', 'evaluation_graph_optimized',
             'outcome_based_checkpoint_selection', 'actor_table_deployed')), 'Bounded timing and unchanged scope')
    bad = any(row['completed'] is False for row in model['terminals'])
    need(binding['hard_zero_infeasible'] is bad and len(binding['candidates']) == 2,
         'Positive-support completion dichotomy is reported, never hidden')
    results = []
    for i, (label, name) in enumerate((('free_CE', 'FREE.private.json'), ('hard_failure_zero', 'HARD_ZERO.private.json'))):
        record = parse(descriptor(binding['candidates'][i], stem + '/' + name, 6 * 1024**2), 6 * 1024**2)
        result = record['result']; results.append(result)
        need(record['schema'] == 'fixed-generator-original-portfolio-candidate-v1'
             and record['contract'] == label and record['model_identity'] == binding['model_identity']
             and record['baseline_ce_interval'] == baseline['ce_interval']
             and result['model_identity'] == binding['model_identity']
             and result['required_ce_gap'] == ['1', str(1 << 32)]
             and result['constraints'] == {'failure_budget': None if i == 0 else ['0', '1'], 'modal_lower': [None] * 4}
             and all(record[key] is False for key in ('deployment_authorized', 'shared_neural_actor_realizability_proved',
                 'solver_same_source_reverification_called', 'independent_optimizer_implementation')),
             'Both exact prospective requests and claim boundaries')
        need(result['status'] == binding['statuses'][i]
             and record['candidate_minus_baseline_ce_interval'] == binding['candidate_minus_baseline_ce_intervals'][i],
             'Summary preserves both complete results without selecting one')
        if result['policy'] is None:
            need(i == 1 and bad and result['status'] == 'exact_constraint_infeasible'
                 and result['infeasible_for_both_floor_and_count16'] is True
                 and all(record[key] is None for key in ('actor_table', 'metric_differences',
                     'candidate_minus_baseline_ce_interval')), 'Only the exact hard0 impossibility omits a policy')
            continue
        need(result['status'] in ('feasible_certified_gap', 'fixed_precision_gap_unresolved')
             and result['constraint_check']['feasible'] is True, 'Every returned candidate is feasible for its request')
        counts = policy_rows(result['policy'], model, binding['model_identity'])
        current = projection_metrics(result['projection'], model)
        if i == 1:
            need(current['failure_mass'] == 0, 'Hard0 candidate has zero physical failure mass')
        low, high = interval(result['selected_ce_interval'])
        need(interval(record['candidate_minus_baseline_ce_interval']) == (low - old_high, high - old_low),
             'Independent exact subtraction of the two complete CE enclosures')
        delta = record['metric_differences']
        need(set(delta) == set(current), 'Complete metric difference namespace')
        for key, value in current.items():
            wanted = tuple(a - b for a, b in zip(value, old_metrics[key])) if type(value) is tuple else value - old_metrics[key]
            observed = tuple(map(fraction, delta[key])) if type(wanted) is tuple else fraction(delta[key])
            need(observed == wanted, 'Exact paired physical metric difference: ' + key)
        actor = record['actor_table']
        need(type(actor) is dict and set(actor) == {'compatible_model_identity', 'rows'}
             and actor['compatible_model_identity'] == binding['model_identity'], 'No private provenance fields in actor object')
        want_rows = sorted([[node['public_inputs'], counts[node['state_id']]] for node in model['nodes']],
                           key=lambda row: bytes.fromhex(row[0]['exact_bytes_hex']))
        need(actor['rows'] == want_rows, 'Actor keys are exactly complete original public inputs')
    need(results[0]['policy'] is not None and (bad or results[1]['policy'] == results[0]['policy']),
         'FREE always exists; when all source leaves complete, hard0 is the same optimization')


def verify_complete(root, source_sha, inputs_sha, process_exit_code):
    need(type(process_exit_code) is int and process_exit_code == 0, 'Actual successful new process exit is mandatory')
    need(digest(source_sha) and digest(inputs_sha), 'External source and full input-specification pins')
    root = Path(root).absolute()
    need(root.resolve() == root and root.is_dir(), 'Canonical complete private result directory')
    need(not (root / 'FINALIZATION_FAILURE.private.json').exists(), 'Failure override defeats every success marker')
    old, io, bootstrap_words = bootstrap()
    words, _identities, _paths, _old_words, _manifests = admit(source_sha, old)
    def read(name, cap=4 * 1024**2):
        need(type(name) is str and name.isascii() and not name.startswith('/') and '\\' not in name
             and all(part not in ('', '.', '..') for part in name.split('/')), 'Safe complete result member')
        return io.read_original(root / name, cap)[0]
    def value(name, cap=4 * 1024**2):
        return io.parse(read(name, cap), cap)
    def descriptor(item, name):
        need(type(item) is dict and set(item) == {'name', 'bytes', 'sha256'} and item['name'] == name,
             'Exact completion descriptor')
        body = read(name)
        need(type(item['bytes']) is int and item['bytes'] == len(body) and item['sha256'] == sha(body),
             'Full completion descriptor agrees with retained bytes')
        return io.parse(body)
    terminal = value('TERMINAL.private.json')
    need(terminal['schema'] == 'fixed-generator-original-portfolio-driver-terminal-v1'
         and terminal['passed'] is True and terminal['finalization_complete'] is True
         and terminal['failure_override_must_be_absent'] == 'FINALIZATION_FAILURE.private.json'
         and terminal['all_current_files_in_manifest_except_manifest_and_this_terminal'] is True
         and terminal['requires_actual_successful_process_exit'] is True
         and terminal['private_originals_and_outputs'] is True, 'Complete successful finalization')
    result = descriptor(terminal['content_record'], 'RESULT.private.json')
    manifest = descriptor(terminal['output_manifest'], 'OUTPUT_MANIFEST.json')
    need(result['schema'] == 'fixed-generator-original-portfolio-driver-v1'
         and result['passed'] is False and result['arithmetic_completed'] is True
         and result['finalization_pending'] is True and result['failures'] == [],
         'A pending content record is not itself a successful process receipt')
    need(manifest['schema'] == 'natural-model-law-driver-output-files-v2'
         and manifest['all_existing_directory_files_hashed'] is True
         and manifest['all_attempts_complete_and_unchanged'] is True
         and manifest['absent_write_attempts'] == [], 'Complete inherited create-only retention')
    actual = {}; directory_count = 0; total = 0
    def onerror(error):
        raise error
    for base, directories, files in os.walk(root, followlinks=False, onerror=onerror):
        directory_count += 1
        need(directory_count <= 192, 'Bounded complete directory enumeration')
        for child in directories:
            need(stat.S_ISDIR((Path(base) / child).lstat().st_mode), 'No output directory symlink')
        for child in files:
            path = Path(base) / child
            _body, item = io.read_original(path, 128 * 1024**2)
            actual[path.relative_to(root).as_posix()] = {k: item[k] for k in ('bytes', 'sha256')}
            total += item['bytes']
            need(len(actual) <= 192 and total <= 128 * 1024**2, 'All actual files fit the fixed retention cap')
    need(set(actual) == set(manifest['files']) | {'OUTPUT_MANIFEST.json', 'TERMINAL.private.json'},
         'Every present file is accounted for; no missing or untracked prefixes')
    for name, item in manifest['files'].items():
        need(item['write_status'] == 'complete' and item['write_attempt']['durability_confirmed'] is True
             and actual[name] == {k: item[k] for k in ('bytes', 'sha256')}
             and item['write_attempt']['intended'] == actual[name], 'Every original write completed unchanged')
    need(manifest['actual_files'] == len(manifest['files'])
         and manifest['actual_bytes'] == sum(actual[name]['bytes'] for name in manifest['files']),
         'Exact final manifest file and byte totals')
    fixed_names = {'INPUT_SPECIFICATION.private.json', 'INPUT_SPECIFICATION_IDENTITY_BEFORE.json',
        'INPUT_SPECIFICATION_IDENTITY_AFTER.json', 'REQUEST.json', 'SOURCE_IDENTITIES_BEFORE.json',
        'SOURCE_IDENTITIES_AFTER.json', 'ORIGINAL_PROCESS_BINDING.json', 'ORIGINAL_POSTERIOR_GATE_BEFORE.json',
        'ORIGINAL_POSTERIOR_GATE_AFTER.json', 'INPUT_IDENTITIES_BEFORE.json', 'INPUT_IDENTITIES_AFTER.json',
        'INPUT_ARCHIVE_IDENTITY_BEFORE.json', 'INPUT_ARCHIVE_IDENTITY_AFTER.json', 'CHECKPOINT_BINDING.json',
        'RESULT.private.json', 'OUTPUT_MANIFEST.json', 'TERMINAL.private.json'}
    fixed_names |= {'source/' + name for name in words} | {'bootstrap/' + name for name in bootstrap_words}
    fixed_names |= {'original/' + name + '.original' for name in FILE_CAPS}
    fixed_names |= {'original/' + name for name, _cap in POSTERIOR_FILES.values()}
    fixed_names |= {'graphs/graph_%02d/%s' % (i, name) for i in range(5) for name in (
        'ORIGINAL_TREES.private.json', 'SOLVER_MODEL.private.json', 'BASELINE.private.json',
        'FREE.private.json', 'HARD_ZERO.private.json', 'BINDING.private.json')}
    need(set(actual) == fixed_names, 'Exact successful namespace, including every fixed graph')
    before = value('SOURCE_IDENTITIES_BEFORE.json')
    need(before == value('SOURCE_IDENTITIES_AFTER.json') and set(before) == set(words),
         'Complete unchanged 63-source closure')
    for name, raw in words.items():
        need(read('source/' + name, 262144) == raw
             and {key: before[name][key] for key in ('bytes', 'sha256')} == dict(bytes=len(raw), sha256=sha(raw)),
             'Every retained source is the externally pinned full word sequence')
    for name, raw in bootstrap_words.items():
        need(read('bootstrap/' + name, 262144) == raw, 'Initial retainer and loader source identities')
    spec_raw = read('INPUT_SPECIFICATION.private.json', 65536)
    need(sha(spec_raw) == inputs_sha, 'Complete private input specification bound externally')
    spec = io.parse(spec_raw, 65536)
    need(spec['schema'] == 'fixed-generator-original-portfolio-inputs-v1' and spec['arm'] in ARMS,
         'Explicit single original arm')
    wanted = dict(driver_source_manifest_sha256=source_sha, solver_source_manifest_sha256=SOLVER_SHA,
        original_posterior_driver_source_manifest_sha256=POSTERIOR_DRIVER_SHA,
        posterior_source_manifest_sha256=POSTERIOR_SHA, inherited_reader_source_manifest_sha256=READER_SHA,
        input_specification_sha256=inputs_sha, original_archive_sha256=spec['archive']['sha256'],
        original_audit_sha256=spec['audit']['sha256'], arm=spec['arm'])
    need(all(result[key] == expected for key, expected in wanted.items()), 'External source and actual original bindings')
    need(result['mode'] == 'five-training-graphs-one-original-arm'
         and result['fixed_prefixes'] == list(TRAIN_PREFIXES)
         and result['fixed_contracts'] == ['free_CE', 'hard_failure_zero'], 'No unregistered graph or outcome selection')
    need(all(result[key] is True for key in ('private_originals_and_outputs', 'source_and_inputs_fully_rechecked',
        'original_archive_unchanged', 'input_specification_unchanged',
        'all_original_process_and_posterior_inputs_unchanged', 'all_source_identities_unchanged')),
        'All full input and source postchecks completed')
    need(all(result[key] is False for key in ('actual_natural_model_or_codec_executed', 'optimizer_or_training_executed',
        'outcome_based_model_selection', 'deployed_actor', 'shared_neural_actor_realizability_proved',
        'new_proposal_a16_schedule_admitted', 'complete_three_arm_fifteen_graph_run_claimed'))
        and type(result['evaluated_or_optimized_eval_graphs']) is int
        and result['evaluated_or_optimized_eval_graphs'] == 0, 'No expanded execution or deployment claims')
    progress = result['progress']
    need(progress == dict(stage='complete', pending=None, original_trees_preserved=40,
        posterior_graphs_reconstructed=5, solver_results_preserved=10, graphs_completed=5), 'Full one-arm work schedule')
    originals = {}
    identities = value('INPUT_IDENTITIES_BEFORE.json')
    need(identities == value('INPUT_IDENTITIES_AFTER.json')
         and set(identities) == set(FILE_CAPS) | set(POSTERIOR_FILES), 'All original input byte/stat identities unchanged')
    for key, cap in FILE_CAPS.items():
        originals[key] = read('original/' + key + '.original', cap)
    for key, (name, cap) in POSTERIOR_FILES.items():
        originals[key] = read('original/' + name, cap)
    for key, raw in originals.items():
        expected = {field: spec[key][field] for field in ('bytes', 'sha256')}
        need(expected == dict(bytes=len(raw), sha256=sha(raw))
             and {field: identities[key][field] for field in expected} == expected,
             'Every complete original copied byte is externally sealed')
    process = validate_process(spec, io.parse(originals['process'], 65536),
        io.parse(originals['stdout'], 1024**2), originals)
    need(process == value('ORIGINAL_PROCESS_BINDING.json'), 'Recorded original exit/log validation matches raw words')
    spec_before = value('INPUT_SPECIFICATION_IDENTITY_BEFORE.json')
    need(spec_before == value('INPUT_SPECIFICATION_IDENTITY_AFTER.json')
         and spec_before['bytes'] == len(spec_raw) and spec_before['sha256'] == inputs_sha,
         'Full input-specification identity remains unchanged')
    archive_before = value('INPUT_ARCHIVE_IDENTITY_BEFORE.json')
    archive_after = value('INPUT_ARCHIVE_IDENTITY_AFTER.json')
    need(archive_before == {key: archive_after[key] for key in ('bytes', 'sha256', 'stat')}
         and archive_after['whole_sha256_rechecked'] is True
         and archive_before['bytes'] == spec['archive']['bytes']
         and archive_before['sha256'] == spec['archive']['sha256'], 'Full original ZIP rehashed before and after')
    gate = value('ORIGINAL_POSTERIOR_GATE_BEFORE.json')
    need(gate == value('ORIGINAL_POSTERIOR_GATE_AFTER.json') and gate['passed'] is True
         and gate['mode'] == 'train' and gate['arm'] == spec['arm'] and gate['batches'] == 7
         and gate['original_trees'] == 56 and gate['original_terminal_projections'] == 4088
         and gate['external_identities']['driver_source_manifest_sha256'] == POSTERIOR_DRIVER_SHA
         and gate['external_identities']['original_archive_sha256'] == spec['archive']['sha256']
         and gate['external_identities']['original_audit_sha256'] == spec['audit']['sha256'],
         'Both complete seven-batch gates bind this exact original input')
    prior = io.parse(originals['posterior_result'], 1024**2)
    checkpoint = value('CHECKPOINT_BINDING.json')
    need(prior['mode'] == 'train' and prior['arm'] == spec['arm']
         and checkpoint['checkpoints'] == prior['checkpoints'] and len(checkpoint['checkpoints']) == 5
         and checkpoint['retained_checkpoint_index'] == prior['retained_checkpoint_index']
         and checkpoint['graph_checkpoint_indices'] == [0, 1, 2, 3, 4]
         and checkpoint['all_original_checkpoint_words_rebound'] is True,
         'All original proposals are retained; no substitution by the accepted checkpoint')
    need(len(result['graphs']) == 5 and len(prior['batches']) == 7, 'Five graphs from the complete seven-batch source')
    for index, graph in enumerate(result['graphs']):
        need(value('graphs/graph_%02d/BINDING.private.json' % index, 65536) == graph,
             'Every result summary equals its complete graph binding')
        verify_graph(index, graph, checkpoint['checkpoints'], prior['batches'][index], read, io.parse)
    return dict(passed=True, arm=spec['arm'], original_batches_admitted=7, training_graphs=5, fixed_results=10,
        files=len(actual), bytes=total, external_identities=wanted,
        actual_process_exit_code=process_exit_code, all_complete_original_files_accounted_for=True,
        codec_or_model_or_graph_or_solver_reexecuted=False, independent_optimizer_implementation=False,
        scope='Complete bytes/source/input binding and saved-law metric/interval subtraction; no independent optimizer proof')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source-manifest-sha256', required=True)
    parser.add_argument('--inputs-sha256', required=True)
    parser.add_argument('--actual-process-exit-code', type=int, required=True)
    args = parser.parse_args()
    print(__import__('json').dumps(verify_complete(args.output, args.source_manifest_sha256,
        args.inputs_sha256, args.actual_process_exit_code), sort_keys=True))


if __name__ == '__main__':
    main()
