"""Complete read-only fixed/trainable initial-law discrepancy diagnosis."""
import argparse
import ast
from collections import Counter
from fractions import Fraction as F
import json
import math
from pathlib import Path
import sys
import time

from diagnostic_helpers import Original, canonical, changes, file_identity, load_readers
from diagnostic_helpers import need, parse, sha, words, write

HERE = Path(__file__).resolve().parent
INITIAL = 'a20597953b27e4a501612dcc1d159ef64d82b5b0d37b9b352a14ff3d73bc134d'
MODES = ('text', 'image', 'audio', 'video')


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def fresh_totals():
    return dict(trees=0, differing_tree_original_bytes=0, policy_nodes=0,
        state_words=0, changed_state_words=0, max_state_abs=0.0,
        policy_words=0, changed_policy_words=0, max_policy_abs=0.0,
        integer_count_words=0, changed_integer_count_words=0,
        normalized_probability_words=0, changed_normalized_probability_words=0,
        public_history_ids=0, changed_public_history_ids=0,
        initial_public_ids_changed=0, branch_public_ids_changed=0,
        leaves=0, changed_leaf_counts=0, changed_leaf_rewards=0,
        changed_leaf_q32=0, max_leaf_q32_abs=0, changed_leaf_quality=0,
        actual_payload_law_changed_trees=0, q32_reward_law_changed_trees=0,
        modalities={mode:dict(payload_events=0, changed_recorded_head_hashes=0,
            changed_payload_descriptors=0, changed_actual_payload_bytes=0,
            changed_payload_qualities=0, changed_feedback_words=0, max_feedback_abs=0.0,
            compared_decoded_samples=0, changed_decoded_samples=0,
            changed_decoded_events=0, max_sample_abs=0) for mode in MODES})


def record_source_evidence(archives, output):
    cores, environments, initialization, layouts = {}, {}, {}, {}
    sources = {}
    for arm, archive in archives.items():
        manifest = archive.json('evidence/source/core/SOURCE_MANIFEST.json')
        need(len(manifest['files']) == 21, 'Original complete 21-core source manifest')
        cores[arm] = {}
        for name, expected in manifest['files'].items():
            raw = archive.read('evidence/source/core/'+name)
            observed = dict(bytes=len(raw), sha256=sha(raw))
            need(observed == expected, 'Original executed core source identity')
            cores[arm][name] = observed
        environments[arm] = archive.json('environment.json')
        initialization[arm] = dict(bytes=len(archive.read('initialization.json')),
                                  sha256=sha(archive.read('initialization.json')))
        layouts[arm] = archive.json('checkpoints/initial.layout.json')
        raw = archive.read('checkpoints/initial.f32le')
        need(len(raw) == 827147*4 and sha(raw) == INITIAL, 'Sealed full initial checkpoint')
        write(output/'original_metadata'/arm/'environment.json', archive.read('environment.json'))
        write(output/'original_metadata'/arm/'initialization.json', archive.read('initialization.json'))
        write(output/'original_metadata'/arm/'initial.layout.json', archive.read('checkpoints/initial.layout.json'))
    need(cores['phase_fixed'] == cores['phase_trainable'], 'Different executed core source closure')
    for name in ('phase/phase_initial.py', 'model_bridge.py', 'run_worker.py',
                 'upstream/neural_media_model.py'):
        raw = archives['phase_fixed'].read('evidence/source/core/'+name)
        write(output/'executed_sources'/name, raw)
        sources[name] = dict(bytes=len(raw), sha256=sha(raw))
    phase = archives['phase_fixed'].read('evidence/source/core/phase/phase_initial.py').decode()
    syntax = ast.parse(phase)
    constructor = next(node for node in syntax.body if isinstance(node, ast.ClassDef)
                       and node.name == 'PhaseInitial')
    forward = next(node for node in constructor.body if isinstance(node, ast.FunctionDef)
                   and node.name == 'forward')
    physical = next(node for node in syntax.body if isinstance(node, ast.ClassDef)
                    and node.name == 'InitialPhaseFunction')
    physical_forward = next(node for node in physical.body if isinstance(node, ast.FunctionDef)
                            and node.name == 'forward')
    mentions = lambda node: any(isinstance(n, ast.Name) and n.id == 'train_body' for n in ast.walk(node))
    evidence = dict(full_initial_parameter_bytes_equal=True, full_initial_word_count=827147,
        full_initial_sha256=INITIAL, complete_executed_core_files_equal=21,
        initialization_originals_equal=initialization['phase_fixed'] == initialization['phase_trainable'],
        environment_originals_equal=environments['phase_fixed'] == environments['phase_trainable'],
        environment_differences=changes(environments['phase_fixed'], environments['phase_trainable']),
        layout_differences=changes(layouts['phase_fixed'], layouts['phase_trainable']),
        static_phase_forward_mentions_train_body=mentions(forward),
        static_custom_forward_mentions_train_body=mentions(physical_forward),
        train_body_source_lines=[dict(line=i+1, text=text) for i, text in enumerate(phase.splitlines())
                                 if 'train_body' in text],
        source_interpretation='train_body initializes three requires_grad flags; both forward bodies use a common source path',
        causal_explanation_established=False,
        unrecorded_full_native_dependency_or_CPU_identity_not_reconstructed=True,
        sources=sources, original_core=cores['phase_fixed'])
    write(output/'SOURCE_ENVIRONMENT.private.json', evidence)
    return evidence


def compare_payloads(left, right, archives, codec, totals):
    need(len(left) == len(right) == 76, 'All 76 initial payload events')
    records, raw_lists = [], [[], []]
    for index, (a, b) in enumerate(zip(left, right)):
        need(a['mode'] == b['mode'] and a['mode'] in MODES, 'Paired payload modality schedule')
        mode = MODES.index(a['mode']); stat = totals['modalities'][a['mode']]
        raws = []
        for arm, item in (('phase_fixed', a), ('phase_trainable', b)):
            descriptor = item['original_file']; raw = archives[arm].read(descriptor['name'])
            need(len(raw) == descriptor['bytes'] == item['bytes']
                 and sha(raw) == descriptor['sha256'] == item['sha256'], 'Complete original payload bytes')
            raws.append(raw)
        for j in range(2):
            raw_lists[j].append(raws[j])
        stat['payload_events'] += 1
        head_changed = a['head_f32_sha256'] != b['head_f32_sha256']
        stat['changed_recorded_head_hashes'] += head_changed
        stat['changed_payload_descriptors'] += a['original_file'] != b['original_file']
        stat['changed_actual_payload_bytes'] += raws[0] != raws[1]
        stat['changed_payload_qualities'] += a['quality'] != b['quality']
        feedback = words(a['feedback_f64_hex'], b['feedback_f64_hex'], 8)
        stat['changed_feedback_words'] += feedback['changed_word_count']
        stat['max_feedback_abs'] = max(stat['max_feedback_abs'], feedback['max_abs_difference'])
        decoded = None
        if raws[0] != raws[1]:
            da, db = codec.decode(mode, raws[0]), codec.decode(mode, raws[1])
            need(da[0] is a['decoded_valid'] and db[0] is b['decoded_valid']
                 and da[2] == a['decode_status'] and db[2] == b['decode_status'], 'Pinned independent codec status')
            need(len(da[1]) == len(db[1]), 'Paired decoded integer sample lengths')
            differences = [dict(index=k, fixed=x, trainable=y, absolute_difference=abs(y-x))
                           for k, (x, y) in enumerate(zip(da[1], db[1])) if x != y]
            maximum = max((v['absolute_difference'] for v in differences), default=0)
            stat['compared_decoded_samples'] += len(da[1]); stat['changed_decoded_samples'] += len(differences)
            stat['changed_decoded_events'] += bool(differences)
            stat['max_sample_abs'] = max(stat['max_sample_abs'], maximum)
            decoded = dict(total_samples=len(da[1]), changed_samples=len(differences),
                           max_absolute_integer_difference=maximum, differences=differences)
        records.append(dict(payload_index=index, modality=a['mode'], descriptor_fixed=a['original_file'],
            descriptor_trainable=b['original_file'], recorded_head_hash_fixed=a['head_f32_sha256'],
            recorded_head_hash_trainable=b['head_f32_sha256'], recorded_head_hash_changed=head_changed,
            actual_head_arrays_available=False, actual_bytes_equal=raws[0] == raws[1],
            quality_fixed=a['quality'], quality_trainable=b['quality'], feedback=feedback,
            complete_record_differences=changes(a, b), decoded_sample_differences=decoded))
    return records, raw_lists


def compare_tree(name, archives, codec, totals, output):
    raw = [archives[a].read(name) for a in ('phase_fixed', 'phase_trainable')]
    a, b = map(parse, raw)
    need(a['context_index'] == b['context_index'] and a['target_sha256'] == b['target_sha256'],
         'Same original input/target cohort identity')
    need(len(a['policy_nodes']) == len(b['policy_nodes']) == 9, 'Complete nine policy states')
    need(len(a['first_branches']) == len(b['first_branches']) == 8, 'Complete eight first-action branches')
    totals['trees'] += 1; totals['differing_tree_original_bytes'] += raw[0] != raw[1]
    totals['initial_public_ids_changed'] += a['initial_public_sha256'] != b['initial_public_sha256']
    nodes = []
    for i, (x, y) in enumerate(zip(a['policy_nodes'], b['policy_nodes'])):
        need(x['remaining_refines'] == y['remaining_refines'], 'Same ordinal policy depth')
        totals['policy_nodes'] += 1
        state = words(x['state_f32_hex'], y['state_f32_hex']); policy = words(x['policy_f32_hex'], y['policy_f32_hex'])
        for key, item in (('state', state), ('policy', policy)):
            totals[key+'_words'] += item['total_words']; totals['changed_'+key+'_words'] += item['changed_word_count']
            totals['max_'+key+'_abs'] = max(totals['max_'+key+'_abs'], item['max_abs_difference'])
        need(len(x['integer_counts']) == len(y['integer_counts']) == 5, 'Complete integer policy count vector')
        totals['integer_count_words'] += 5
        totals['changed_integer_count_words'] += sum(v != w for v, w in zip(x['integer_counts'], y['integer_counts']))
        totals['normalized_probability_words'] += 5
        totals['changed_normalized_probability_words'] += sum(v != w for v, w in
            zip(x['normalized_represented_probabilities'], y['normalized_represented_probabilities']))
        totals['public_history_ids'] += 1
        totals['changed_public_history_ids'] += x['public_history_sha256'] != y['public_history_sha256']
        nodes.append(dict(node_index=i, state=state, policy=policy, complete_differences=changes(x, y)))
    for x, y in zip(a['first_branches'], b['first_branches']):
        need({k:v for k,v in x.items() if k != 'public_key'} == {k:v for k,v in y.items() if k != 'public_key'},
             'Complete branch action/ordinal structure must match')
        totals['branch_public_ids_changed'] += x['public_key'] != y['public_key']
    payload_records, raw_payloads = compare_payloads(a['payloads'], b['payloads'], archives, codec, totals)
    need(len(a['leaves']) == len(b['leaves']) == 73, 'All 73 original leaves')
    leaves, media_laws, q32_laws = [], [Counter(), Counter()], [Counter(), Counter()]
    for i, (x, y) in enumerate(zip(a['leaves'], b['leaves'])):
        need(x['path'] == y['path'] and x['depth'] == y['depth'], 'Same complete ordinal leaf/action path')
        totals['leaves'] += 1
        for field, total_key in (('count', 'changed_leaf_counts'), ('reward', 'changed_leaf_rewards'),
                                 ('reward_q32_raw', 'changed_leaf_q32'), ('quality', 'changed_leaf_quality')):
            totals[total_key] += x[field] != y[field]
        totals['max_leaf_q32_abs'] = max(totals['max_leaf_q32_abs'], abs(x['reward_q32_raw']-y['reward_q32_raw']))
        for j, leaf in enumerate((x, y)):
            need(type(leaf['count']) is int and leaf['count'] > 0, 'Positive exact saved leaf mass')
            output_bytes = tuple(sha(raw_payloads[j][k]) for k in leaf['payload_ids'])
            media_laws[j][output_bytes] += leaf['count']; q32_laws[j][leaf['reward_q32_raw']] += leaf['count']
        leaves.append(dict(leaf_index=i, fixed=x, trainable=y, differences=changes(x, y)))
    need(sum(media_laws[0].values()) == sum(media_laws[1].values()) == 1024, 'Complete per-context mass')
    totals['actual_payload_law_changed_trees'] += media_laws[0] != media_laws[1]
    totals['q32_reward_law_changed_trees'] += q32_laws[0] != q32_laws[1]
    report = dict(schema='natural-initial-law-complete-paired-context-difference-v1',
        name=name, context_index=a['context_index'], original_tree_sha256=[sha(v) for v in raw],
        all_tree_record_differences=changes(a, b), policy_nodes=nodes, payloads=payload_records,
        leaves=leaves, actual_payload_law_equal=media_laws[0] == media_laws[1],
        reward_q32_law_equal=q32_laws[0] == q32_laws[1],
        leaf_counts_fixed=sum(media_laws[0].values()), leaf_counts_trainable=sum(media_laws[1].values()))
    write(output/'contexts'/name, report)
    return a, b


def main(fixed_path, trainable_path, reader_root, output):
    started = time.monotonic(); output = Path(output); output.mkdir(mode=0o700, parents=True, exist_ok=False)
    protocol_raw = (HERE/'PROTOCOL.json').read_bytes(); protocol = parse(protocol_raw)
    sources = {p.name:dict(bytes=len(p.read_bytes()), sha256=sha(p.read_bytes()))
               for p in (HERE/'PROTOCOL.json', HERE/'diagnostic_helpers.py', HERE/'diagnose_initial_laws.py')}
    for name in sources:
        write(output/'diagnostic_sources'/name, (HERE/name).read_bytes())
    archives = {}; complete = False
    try:
        codec, interval, reader_manifest = load_readers(reader_root, protocol['reader_manifest_sha256'])
        archives = {arm:Original(path, protocol['inputs'][arm]) for arm,path in
                    (('phase_fixed', fixed_path), ('phase_trainable', trainable_path))}
        source_evidence = record_source_evidence(archives, output)
        totals = fresh_totals(); groups = {}; ce = {}
        for cohort in ('train_initial', 'eval_initial'):
            local = fresh_totals(); atoms = [[], []]
            for i in range(8):
                trees = compare_tree(cohort+'/tree_%02d.json' % i, archives, codec, local, output)
                for j, tree in enumerate(trees):
                    atoms[j].extend(dict(count=row['count'], reward_q32_raw=row['reward_q32_raw'],
                        continuation_f64_bits='0000000000000000') for row in tree['leaves'])
            groups[cohort] = local
            enclosures = [interval.enclosure(rows) for rows in atoms]
            difference = (enclosures[1]['lower']-enclosures[0]['upper'],
                          enclosures[1]['upper']-enclosures[0]['lower'])
            ce[cohort] = dict(fixed={k:pair(enclosures[0][k]) for k in ('lower','upper')},
                trainable={k:pair(enclosures[1][k]) for k in ('lower','upper')},
                difference_trainable_minus_fixed=dict(lower=pair(difference[0]),upper=pair(difference[1]),
                    lower_float=float(difference[0]),upper_float=float(difference[1])),
                exact_atom_count_each=584,exact_integer_mass_each=8192,
                numerical_sampling_or_neural_replay=False)
            write(output/(cohort+'_full_q32_atoms.private.json'), dict(fixed=atoms[0],trainable=atoms[1]))
        for group in groups.values():
            for key in totals:
                if key == 'modalities':
                    for mode in MODES:
                        for field, value in group[key][mode].items():
                            totals[key][mode][field] = max(totals[key][mode][field],value) if field.startswith('max_') else totals[key][mode][field]+value
                else:
                    totals[key] = max(totals[key],group[key]) if key.startswith('max_') else totals[key]+group[key]
        observed_reads = {arm:archive.reads for arm,archive in archives.items()}
        for archive in archives.values(): archive.close()
        archives = {}
        need(not {'numpy','torch','scipy','mpmath'} & set(sys.modules), 'No ML/dependency import permitted')
        summary = dict(schema='natural-initial-law-readonly-aggregate-v1', completed=True,
            posthoc_readonly_diagnostic=True, original_archives=protocol['inputs'],
            protocol_sha256=sha(protocol_raw), diagnostic_sources=sources,
            independent_reader_manifest_sha256=protocol['reader_manifest_sha256'],
            used_independent_helpers={n:reader_manifest['files'][n] for n in ('audit_codec.py','audit_interval.py')},
            aggregate=totals, cohorts=groups, initial_CE=ce,
            full_initial_parameter_words_equal=True, initialization_sha256=INITIAL,
            identical_core_source_files=21, recorded_environment_equal=source_evidence['environment_originals_equal'],
            recorded_head_hashes_are_not_saved_head_arrays=True,
            quality_differences_are_recorded_exact_rationals_previously_audited_not_recomputed_from_targets_here=True,
            decoded_sample_counts_are_payload_event_counts_not_independent_samples=True,
            source_train_body_flags_do_not_establish_cause=True,
            controlled_initial_phase_law_qualification_restored=False,
            causal_source_of_difference_established=False, ML_imported=False, model_executed=False,
            random_sampling=False, parameters_updated=False, old_runs_modified=False,
            wall_seconds=time.monotonic()-started)
        write(output/'ORIGINAL_READ_IDENTITIES.private.json',observed_reads)
        write(output/'AGGREGATE_PUBLIC.json',summary)
        complete = True
        print(json.dumps({'completed':True,'aggregate':totals,'initial_CE_difference':{
            cohort:row['difference_trainable_minus_fixed'] for cohort,row in ce.items()},
            'environment_equal':summary['recorded_environment_equal'],'source_causal_attribution':False},sort_keys=True))
        return summary
    finally:
        for archive in archives.values(): archive.close()
        after = {name:dict(bytes=len((HERE/name).read_bytes()),sha256=sha((HERE/name).read_bytes())) for name in sources}
        write(output/'SOURCE_POSTCHECK.private.json',dict(completed=complete,before=sources,after=after,unchanged=sources==after))
        need(sources == after,'Diagnostic source changed during read-only pass')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    for flag in ('fixed','trainable','reader-root','output'): parser.add_argument('--'+flag,required=True)
    args = parser.parse_args()
    main(args.fixed,args.trainable,args.reader_root,args.output)
