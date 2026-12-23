"""Exact content-only pairing of already serialized outcomes; no generation."""
from fractions import Fraction as F
import sys
import traceback

from pairing_inputs import CHECKPOINTS, CONTEXTS, MODES, canonical, identity, need, parse

METRICS = MODES + ('joint',)
MODE_CAPS = (64, 3172, 32044, 12616)
EXTENSIONS = ('.txt', '.png', '.wav', '.avi')
KNOWN_MODES = [0, 1, 2, 3] + [m for branch in range(8)
                             for m in [branch // 2, 0, 0, 1, 1, 2, 2, 3, 3]]


def pair(value):
    need(isinstance(value, F), 'Exact Fraction output')
    return [str(value.numerator), str(value.denominator)]


def joint_content(scores):
    need(type(scores) in (tuple, list) and len(scores) == 4
         and all(isinstance(v, F) and 0 <= v <= 1 for v in scores),
         'Four bounded exact modal scores')
    return sum(scores, F(0)) / 8 + min(scores) / 2


def matrix_statistics(matrix):
    n = len(matrix)
    need(2 <= n <= 8 and all(len(row) == n for row in matrix)
         and all(isinstance(v, F) and 0 <= v <= 1 for row in matrix for v in row),
         'Bounded square exact content matrix')
    diagonal = sum((matrix[i][i] for i in range(n)), F(0)) / n
    off = sum((matrix[i][j] for i in range(n) for j in range(n) if i != j), F(0)) / (n * (n - 1))
    contribution = [matrix[i][i] - sum((matrix[i][j] for j in range(n) if j != i), F(0)) / (n - 1)
                    for i in range(n)]
    need(sum(contribution, F(0)) / n == diagonal - off, 'Exact full contribution identity')
    same_rows = all(row == matrix[0] for row in matrix)
    if same_rows:
        need(diagonal == off, 'Identical input rows must have exact zero pairing gap')
    return {
        'matrix': [[pair(v) for v in row] for row in matrix],
        'D': pair(diagonal), 'B': pair(off), 'Delta': pair(diagonal - off),
        'per_input_pairing_contributions': [pair(v) for v in contribution],
        'all_rows_identical_across_inputs': same_rows,
        'each_row_constant_across_targets': [all(v == row[0] for v in row) for row in matrix],
        'per_target_input_range': [pair(max(matrix[i][j] for i in range(n))
                                             - min(matrix[i][j] for i in range(n)))
                                   for j in range(n)],
        'independent_samples_or_population_test_claimed': False,
    }


def validate_leaves(leaves, modes, expected_count=73, total=1024):
    need(type(leaves) is list and len(leaves) == expected_count, 'All original terminal sources')
    for leaf in leaves:
        need(type(leaf) is dict and type(leaf['count']) is int and 0 < leaf['count'] <= total,
             'Positive integer source mass, never bool')
        ids = leaf['payload_ids']
        need(type(ids) is list and len(ids) == 4
             and all(type(index) is int and 0 <= index < len(modes) for index in ids),
             'Four bounded original payload indices')
        need([modes[index] for index in ids] == list(range(4)),
             'Each terminal tuple has its original four typed modalities')
    need(sum(leaf['count'] for leaf in leaves) == total, 'Exact complete original source mass')


def weighted_contents(counts, modal_vectors, total=1024):
    """One target, all original sources. Joint min is taken before weighting."""
    need(type(total) is int and total > 0 and len(counts) == len(modal_vectors)
         and all(type(c) is int and c > 0 for c in counts) and sum(counts) == total,
         'Complete positive integer law')
    result = [F(0)] * 5
    for count, scores in zip(counts, modal_vectors):
        content = joint_content(scores)
        for m, value in enumerate(tuple(scores) + (content,)):
            result[m] += F(count, total) * value
    return tuple(result)


class ScoreCache:
    def __init__(self, read_file, codec, targets, target_ids):
        need(len(targets) == len(target_ids) == 8
             and all(len(row) == 4 for row in targets)
             and all(len(row) == 4 for row in target_ids), 'Eight fixed four-modal training targets')
        self.read_file, self.codec = read_file, codec
        self.targets = tuple(tuple(row) for row in targets)
        self.target_ids = tuple(tuple(row) for row in target_ids)
        self.rows, self.values, self.partial_rows = {}, {}, {}
        self.attempts_started, self.occurrences = 0, 0
        self.decode_calls, self.decode_completed = 0, 0
        self.quality_calls, self.quality_completed = 0, 0
        self.incomplete_attempts = []

    def get(self, mode, record):
        self.attempts_started += 1
        attempt = {'ordinal': self.attempts_started, 'mode_index': mode,
                   'stage': 'descriptor', 'admitted_occurrence': False}
        self.incomplete_attempts.append(attempt)
        try:
            need(type(mode) is int and 0 <= mode < 4 and record['mode'] == MODES[mode],
                 'Original payload modality and position')
            descriptor = record['original_file']
            need(type(descriptor) is dict and set(descriptor) == {'name', 'bytes', 'sha256'}
                 and type(descriptor['bytes']) is int and 0 <= descriptor['bytes'] <= MODE_CAPS[mode]
                 and descriptor['bytes'] == record['bytes']
                 and descriptor['sha256'] == record['sha256'], 'Complete original media descriptor')
            digest = descriptor['sha256']
            need(type(digest) is str and len(digest) == 64
                 and all(c in '0123456789abcdef' for c in digest)
                 and descriptor['name'] == 'objects/%d/' % mode + digest + EXTENSIONS[mode],
                 'Frozen content-addressed typed media name')
            key = '%d:%s' % (mode, digest)
            self.occurrences += 1
            attempt.update(cache_key=key, original_file=dict(descriptor), admitted_occurrence=True)
            if key not in self.rows:
                partial = {'mode': MODES[mode], 'original_file': dict(descriptor),
                           'target_sha256': [self.target_ids[j][mode] for j in range(8)],
                           'exact_target_scores': [], 'completed_targets': 0,
                           'decode_completed': False, 'stage': 'original-byte-read'}
                self.partial_rows[key] = partial
                attempt['stage'] = 'original-byte-read'
                raw = self.read_file(descriptor['name'], MODE_CAPS[mode])
                partial['observed_original_bytes'] = identity(raw)
                need(identity(raw) == {k: descriptor[k] for k in ('bytes', 'sha256')},
                     'Full original media bytes, not recorded head hash')
                attempt['stage'] = partial['stage'] = 'decode'
                self.decode_calls += 1
                decoded = self.codec.decode(mode, raw)
                self.decode_completed += 1
                partial.update(decoded_valid=decoded[0], decode_status=decoded[2],
                               decode_completed=True)
                scores = []
                for j in range(8):
                    attempt['stage'] = partial['stage'] = 'target-quality'
                    attempt['target_index'] = partial['current_target_index'] = j
                    self.quality_calls += 1
                    value = self.codec.quality(mode, decoded, self.targets[j][mode])
                    self.quality_completed += 1
                    if not isinstance(value, F) or not 0 <= value <= 1:
                        partial['nonconforming_return_repr'] = repr(value)
                        raise ValueError('Exact bounded content scores')
                    scores.append(value)
                    partial['exact_target_scores'].append(pair(value))
                    partial['completed_targets'] += 1
                self.rows[key] = {
                    'mode': MODES[mode], 'original_file': dict(descriptor),
                    'decoded_valid': decoded[0], 'decode_status': decoded[2],
                    'target_sha256': list(partial['target_sha256']),
                    'exact_target_scores': list(partial['exact_target_scores']),
                    'observed_payload_occurrences': 0,
                }
                self.values[key] = tuple(scores)
                del self.partial_rows[key]
            attempt['stage'] = 'cached-record-consistency'
            row = self.rows[key]
            need(row['original_file'] == descriptor
                 and row['target_sha256'] == [self.target_ids[j][mode] for j in range(8)]
                 and record['decoded_valid'] is row['decoded_valid']
                 and record['decode_status'] == row['decode_status'],
                 'Stable cached exact object and target identities')
            row['observed_payload_occurrences'] += 1
            self.incomplete_attempts.remove(attempt)
            return key, self.values[key]
        except BaseException as error:
            attempt['error_type'] = type(error).__name__
            attempt['original_trace'] = traceback.format_exc()
            raise

    def record(self, require_complete=True):
        accounted = sum(row['observed_payload_occurrences'] for row in self.rows.values())
        complete = (accounted == self.occurrences == self.attempts_started
                    and not self.incomplete_attempts and not self.partial_rows
                    and self.decode_calls == self.decode_completed == len(self.rows)
                    and self.quality_calls == self.quality_completed == 8 * len(self.rows))
        if require_complete:
            need(complete, 'Every original occurrence and exact computation accounted for')
        return {
            'schema': 'saved-content-cross-target-score-cache-v1',
            'complete_accounting': complete, 'complete_accounting_required': require_complete,
            'context_order': list(CONTEXTS), 'rows': dict(sorted(self.rows.items())),
            'partial_rows': dict(sorted(self.partial_rows.items())),
            'incomplete_attempts': list(self.incomplete_attempts),
            'get_attempts_started': self.attempts_started,
            'payload_occurrences': self.occurrences, 'accounted_occurrences': accounted,
            'unique_complete_typed_objects': len(self.rows),
            'decode_attempts': self.decode_calls, 'completed_decodes': self.decode_completed,
            'quality_attempts': self.quality_calls, 'completed_quality_returns': self.quality_completed,
            'cache_target_identity_fixed_for_whole_run': True,
            'output_payload_decoder_received_target_as_conditioning': False,
            'target_decoding_for_offline_quality': True, 'generator_or_actor_called': False,
            'failure_snapshot_can_contain_partial_exact_scores': True,
        }


def score_checkpoint(inputs, slot, cache, store):
    live = {'schema': 'saved-content-checkpoint-computation-prefix-v1',
            'label': slot[0], 'prefix': slot[1], 'stage': 'admission',
            'complete': False, 'completed_tree_ledgers': [], 'current_tree': None,
            'partial_matrices': {name: [[None] * 8 for _ in range(8)] for name in METRICS},
            'no_complete_prefix_claim_if_snapshot_write_fails': True}
    try:
        result = _score_checkpoint(inputs, slot, cache, store, live)
        live['complete'] = True
        return result
    except BaseException as error:
        live['error_type'] = type(error).__name__
        live['original_trace'] = traceback.format_exc()
        try:
            store.json('failure_prefix/' + slot[0] + '.private.json', live, 4 * 1024**2)
        except BaseException:
            traceback.print_exc(file=sys.stderr)
        raise


def _score_checkpoint(inputs, slot, cache, store, live):
    label, prefix, stem = slot
    bundle, codec = inputs.bundle, inputs.codec
    checkpoint_name = 'checkpoints/' + stem + '.f32le'
    checkpoint = bundle.files[checkpoint_name]
    evaluation_name = 'evaluations/' + stem + '.json'
    evaluation_raw = bundle.read(evaluation_name, 65536)
    store.write('original_evaluations/' + label + '.json', evaluation_raw, 65536)
    evaluation = parse(evaluation_raw)
    need(evaluation['checkpoint_sha256'] == checkpoint['sha256']
         and evaluation['prefix'] == prefix and evaluation['context_indices'] == list(CONTEXTS),
         'Fixed checkpoint and eight-tree evaluation provenance')
    matrices = {name: [[F(0)] * 8 for _ in range(8)] for name in METRICS}
    ledger, checks, tree_ids = [], [], []
    for i, context in enumerate(CONTEXTS):
        name = prefix + '/tree_%02d.json' % i
        raw = bundle.read(name, 131072)
        store.write('original_trees/' + label + '/tree_%02d.json' % i, raw, 131072)
        current = {'context_index': context, 'original_name': name, 'tree': identity(raw),
                   'payload_diagonal_checks': [], 'leaves': [], 'complete': False}
        live.update(stage='tree-admission', current_tree=current)
        tree = parse(raw)
        need(tree['schema'] == 'natural-phase-complete-actual-tree-v1'
             and tree['original_schema'] == 'neural-media-actual-tree-v1'
             and tree['payloads_fully_saved'] is True and tree['context_index'] == context
             and tree['target_sha256'] == inputs.target_ids[i], 'Original tree and clean training target identity')
        for key, value in {'integer_total': 1024, 'actual_head_outputs': 76,
                           'actual_byte_decodes': 76, 'policy_calls': 9,
                           'leaf_scores': 73, 'rng_calls': 0}.items():
            need(type(tree[key]) is int and tree[key] == value, 'Complete original tree count: ' + key)
        need(len(tree['payloads']) == 76 and len(tree['policy_nodes']) == 9, 'All original payload/node occurrences')
        validate_leaves(tree['leaves'], KNOWN_MODES)
        keys, scores = [], []
        for payload_index, (mode, payload) in enumerate(zip(KNOWN_MODES, tree['payloads'])):
            live['stage'] = 'payload-quality'
            current['active_payload_index'] = payload_index
            key, row = cache.get(mode, payload)
            diagonal = {'payload_index': payload_index, 'mode': MODES[mode], 'cache_key': key,
                        'recorded_quality': payload['quality'], 'computed_diagonal': pair(row[i])}
            current['payload_diagonal_checks'].append(diagonal)
            diagonal['passed'] = codec.rational(payload['quality']) == row[i]
            need(diagonal['passed'], 'Every saved occurrence matches its exact original-target quality')
            keys.append(key)
            scores.append(row)
        source_rows = current['leaves']
        counts = [leaf['count'] for leaf in tree['leaves']]
        for leaf_index, leaf in enumerate(tree['leaves']):
            ids = leaf['payload_ids']
            qualities = [joint_content([scores[p][j] for p in ids]) for j in range(8)]
            live['stage'] = 'leaf-content'
            current['active_leaf_index'] = leaf_index
            source_rows.append({
                'source_index': leaf_index, 'count': leaf['count'], 'denominator': 1024,
                'original_payload_ids': list(ids), 'payload_cache_keys': [keys[p] for p in ids],
                'original_depth': leaf['depth'], 'original_path': leaf['path'],
                'cross_target_joint_content': [pair(q) for q in qualities],
                'recorded_joint_quality': leaf['quality'],
            })
            source_rows[-1]['diagonal_exact'] = codec.rational(leaf['quality']) == qualities[i]
            need(source_rows[-1]['diagonal_exact'],
                 'Every original leaf joint-content score matches exact diagonal reconstruction')
        for j in range(8):
            live['stage'] = 'source-weighted-matrix'
            vectors = [[scores[p][j] for p in leaf['payload_ids']] for leaf in tree['leaves']]
            result = weighted_contents(counts, vectors)
            for m, name_metric in enumerate(METRICS):
                matrices[name_metric][i][j] = result[m]
                live['partial_matrices'][name_metric][i][j] = pair(result[m])
        tid = identity(raw)
        need(tid['sha256'] == evaluation['tree_sha256'][i], 'Evaluation binds all original tree bytes in order')
        tree_ids.append(tid)
        current['complete'] = True
        ledger.append({'context_index': context, 'tree': tid, 'original_name': name,
                       'payload_occurrence_cache_keys': keys, 'payload_diagonal_checks': current['payload_diagonal_checks'],
                       'leaves': source_rows,
                       'source_count': 73, 'total_count': 1024})
        live['completed_tree_ledgers'].append(ledger[-1])
        live['current_tree'] = None
        checks.append({'context_index': context, 'payload_diagonals_checked': 76,
                       'leaf_joint_diagonals_checked': 73, 'all_exact': True})
    statistics = {name: matrix_statistics(matrices[name]) for name in METRICS}
    live['computed_matrix_statistics'] = statistics
    summary_name = prefix + '/summary.json'
    summary_raw = bundle.read(summary_name, 16384)
    store.write('original_summaries/' + label + '.json', summary_raw, 16384)
    live['stage'] = 'batch-diagonal-summary'
    summary = parse(summary_raw)
    for mode, name in enumerate(MODES):
        d = sum((matrices[name][i][i] for i in range(8)), F(0)) / 8
        need(d == codec.rational(summary['exact_modal_quality'][mode])
             == codec.rational(evaluation['exact_modal_quality'][mode]),
             'Every complete original batch modal diagonal mean is exact')
    d = sum((matrices['joint'][i][i] for i in range(8)), F(0)) / 8
    need(d == codec.rational(summary['exact_expectations']['G'])
         == codec.rational(evaluation['exact_joint_quality']), 'Original complete batch joint diagonal mean is exact')
    store.json('leaf_ledgers/' + label + '.private.json',
               {'schema': 'saved-training-complete-cross-target-leaf-ledger-v1',
                'checkpoint': dict(checkpoint), 'label': label, 'prefix': prefix,
                'context_order': list(CONTEXTS), 'rows': ledger, 'sources': 584,
                'mass_per_context': 1024, 'no_IID_sample_claim': True}, 4 * 1024**2)
    return {
        'label': label, 'prefix': prefix, 'checkpoint': dict(checkpoint),
        'context_order': list(CONTEXTS), 'tree_identities': tree_ids, 'metrics': statistics,
        'diagonal_checks': checks, 'batch_modal_diagonals_exact': True,
        'batch_joint_diagonal_exact': True, 'negative_results_retained': True,
        'head_or_neural_tensor_reconstruction_claimed': False,
        'feedback_or_actor_reexecuted_for_changed_targets': False,
    }
