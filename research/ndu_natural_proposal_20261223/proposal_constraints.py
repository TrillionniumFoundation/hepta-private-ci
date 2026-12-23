"""Exact cohort arithmetic and fixed first-pass gates; no ML or target decoding."""
from fractions import Fraction as F
import math
import struct

from proposal_sites import state_words
from proposal_types import (ActualEvaluation, CONTEXTS, GateDecision, MARGIN, MODES,
    Selection, canonical, digest, endpoint, rational, relative_name, require, sha, strict_json)

CAPS = (64, 3172, 32044, 12616)
EXTENSIONS = ('.txt', '.png', '.wav', '.avi')
FEES = (F(10, 64), F(15, 64), F(19, 64))


class FixedSiteInvariantError(ValueError):
    """Abort the fixed-site experiment; this is not an ordinary rejected candidate."""


def _node(record, remaining):
    require(type(record) is dict and type(record.get('remaining_refines')) is int
            and record['remaining_refines'] == remaining, 'Original remaining-refines state differs')
    sha(record['public_history_sha256'])
    state = state_words(record['state_f32_hex'])
    value = record['policy_f32_hex']
    require(type(value) is str and len(value) == 40, 'Five actual F32 policy words required')
    raw = bytes.fromhex(value)
    require(raw.hex() == value, 'Canonical policy hex required')
    words = struct.unpack('<5f', raw)
    require(all(math.isfinite(x) and x > 0 for x in words), 'Positive finite represented policy')
    values = [F.from_float(x) for x in words]
    total = sum(values)
    normalized = [x/total for x in values]
    quotas = [11*x for x in normalized]
    counts = [q.numerator//q.denominator for q in quotas]
    order = sorted(range(5), key=lambda j: (-(quotas[j]-counts[j]), j))
    for index in order[:11-sum(counts)]:
        counts[index] += 1
    counts = tuple(x+1 for x in counts)
    saved = record['integer_counts']
    require(type(saved) is list and all(type(x) is int for x in saved)
            and tuple(saved) == counts, 'Exact original positive integer16 policy differs')
    represented = record['normalized_represented_probabilities']
    require(type(represented) is list and len(represented) == 5
            and [rational(q) for q in represented] == normalized, 'Represented policy normalization differs')
    return counts, [state.hex(), raw.hex(), list(counts), remaining]


def _payload(record, mode, read_file):
    require(type(record) is dict and record.get('mode') == MODES[mode], 'Payload mode/order differs')
    item = record['original_file']
    require(type(item) is dict and set(item) == {'name', 'bytes', 'sha256'}, 'Original payload reference')
    sha(record['sha256'])
    sha(record['head_f32_sha256'])
    name = 'objects/%d/%s%s' % (mode, record['sha256'], EXTENSIONS[mode])
    require(item['name'] == name and relative_name(name) == name
            and item['sha256'] == record['sha256']
            and type(record['bytes']) is int and type(item['bytes']) is int
            and record['bytes'] == item['bytes'] and 0 <= item['bytes'] <= CAPS[mode],
            'Original bounded media reference differs')
    raw = read_file(name)
    require(type(raw) is bytes and len(raw) == item['bytes'] and digest(raw) == item['sha256'],
            'Original media bytes differ')
    valid = record['decoded_valid']
    require(type(valid) is bool and type(record['decode_status']) is str, 'Original decode status required')
    if mode == 0:
        try:
            raw.decode('utf-8', errors='strict')
            actual_valid = len(raw) <= 63
        except UnicodeError:
            actual_valid = False
        require(valid == actual_valid, 'Original text validity differs from its complete UTF8 bytes')
        completed = valid and bool(raw)
    else:
        # Complete PNG/WAV/AVI parsing and target-quality authentication belong
        # to the separately bound independent artifact auditor, not this gate.
        completed = valid
    quality = rational(record['quality'])
    require(0 <= quality <= 1 and (valid or quality == 0), 'Valid exact payload-quality range required')
    return raw, quality, completed


def _tree(raw, context, read_file):
    record = strict_json(raw)
    require(type(record) is dict and record.get('schema') == 'natural-phase-complete-actual-tree-v1'
            and record.get('original_schema') == 'neural-media-actual-tree-v1'
            and record.get('payloads_fully_saved') is True
            and type(record.get('context_index')) is int and record['context_index'] == context,
            'Exact complete training-tree schema/order required')
    for name, expected in (('integer_total', 1024), ('actual_head_outputs', 76),
                           ('actual_byte_decodes', 76), ('policy_calls', 9),
                           ('leaf_scores', 73), ('rng_calls', 0)):
        require(type(record.get(name)) is int and record[name] == expected, 'Complete tree counters differ')
    targets = record['target_sha256']
    require(type(targets) is list and len(targets) == 4, 'Four original target identities required')
    targets = tuple(sha(x) for x in targets)
    sha(record['initial_public_sha256'])
    nodes = record['policy_nodes']
    require(type(nodes) is list and len(nodes) == 9, 'Nine policy-node records required')
    parsed = [_node(node, 2 if index == 0 else 1) for index, node in enumerate(nodes)]
    require(nodes[0]['public_history_sha256'] == record['initial_public_sha256'], 'Root public identity')
    counts = [item[0] for item in parsed]
    node_words = canonical([item[1] for item in parsed])
    mode_order = list(range(4))
    for action in range(4):
        for _sign in (-1, 1):
            mode_order += [action] + [mode for mode in range(4) for _ in range(2)]
    payloads = record['payloads']
    require(type(payloads) is list and len(payloads) == 76, '76 complete payload records required')
    values = [_payload(p, mode, read_file) for p, mode in zip(payloads, mode_order)]
    nontext = tuple(value[0] for value, mode in zip(values, mode_order) if mode != 0)
    text_values = [value for value, mode in zip(values, mode_order) if mode == 0]
    expected = [(['STOP'], [0, 1, 2, 3], 64*counts[0][4], 0)]
    branches = []
    for branch in range(8):
        action, sign = branch//2, (-1, 1)[branch % 2]
        first = 4+9*branch
        current = [0, 1, 2, 3]
        current[action] = first
        k, ell = counts[0], counts[1+branch]
        stop = len(expected)
        expected.append(([action, sign, 'STOP'], current, 2*k[action]*ell[4], 1))
        follows = []
        for next_action in range(4):
            indices = []
            for next_sign in (-1, 1):
                terminal = list(current)
                terminal[next_action] = first+1+2*next_action+(next_sign == 1)
                indices.append(len(expected))
                expected.append(([action, sign, next_action, next_sign], terminal,
                                 k[action]*ell[next_action], 2))
            follows.append(indices)
        branches.append(dict(first_action=action, stop_leaf=stop, refine_leaves=follows,
                             public_key=nodes[branch+1]['public_history_sha256']))
    require(record['first_branches'] == branches, 'Complete first-branch topology differs')
    leaves = record['leaves']
    require(type(leaves) is list and len(leaves) == 73, '73 exact ordered leaves required')
    sums = dict(failure=F(0), joint=F(0), fee=F(0), reward=F(0))
    modal, depths, atoms = [F(0)]*4, [F(0)]*3, []
    for leaf, (path, ids, count, depth) in zip(leaves, expected):
        require(type(leaf) is dict and leaf['path'] == path and leaf['payload_ids'] == ids
                and all(type(x) is int for x in leaf['payload_ids'])
                and type(leaf['count']) is int and leaf['count'] == count
                and type(leaf['depth']) is int and leaf['depth'] == depth,
                'Complete leaf order, physical path, payload IDs or exact mass differs')
        require(all(type(x) is int if type(y) is int else type(x) is str
                    for x, y in zip(leaf['path'], path)), 'Boolean or coerced path component')
        quality = [values[index][1] for index in ids]
        joint = sum(quality)/8 + min(quality)/2
        fee, reward = FEES[depth], joint-FEES[depth]
        require(rational(leaf['quality']) == joint and rational(leaf['fee']) == fee
                and rational(leaf['reward']) == reward, 'Exact joint quality / terminal fee ledger differs')
        q32 = round(reward*(1 << 32))
        require(type(leaf['reward_q32_raw']) is int and leaf['reward_q32_raw'] == q32,
                'Original nearest-even Q32 reward differs')
        weight = F(count, 8192)
        sums['failure'] += weight*int(not all(values[index][2] for index in ids))
        sums['joint'] += weight*joint
        sums['fee'] += weight*fee
        sums['reward'] += weight*reward
        depths[depth] += weight
        for mode in range(4):
            modal[mode] += weight*quality[mode]
        atoms.append(dict(count=count, reward_q32_raw=q32, continuation_f64_bits='0000000000000000'))
    require(sum(x['count'] for x in atoms) == 1024, 'Single-tree exact mass differs')
    return dict(targets=targets, nodes=node_words, nontext=nontext, atoms=atoms,
                sums=sums, modal=modal, depths=depths,
                text_empty=all(not value[0] for value in text_values),
                text_zero=all(value[1] == 0 for value in text_values))


def evaluate_batch(tree_jsons, interval_record, read_file, checkpoint_sha, *, prefix):
    """Use complete saved tree bytes; authenticate target qualities separately."""
    require(type(tree_jsons) is tuple and len(tree_jsons) == 8, 'Eight saved original tree JSON bytes')
    sha(checkpoint_sha)
    relative_name(prefix)
    records = [_tree(raw, context, read_file) for context, raw in zip(CONTEXTS, tree_jsons)]
    if type(interval_record) is bytes:
        interval = strict_json(interval_record, 65536)
    else:
        require(type(interval_record) is dict, 'Original interval JSON bytes or object required')
        interval = strict_json(canonical(interval_record), 65536)
    atoms = [atom for record in records for atom in record['atoms']]
    raw_input = canonical(dict(eta_f64_bits='3ff0000000000000', atoms=atoms))
    require(type(interval) is dict and interval['input_sha256'] == digest(raw_input)
            and type(interval['atom_count']) is int and interval['atom_count'] == 584
            and type(interval['total_count']) is int and interval['total_count'] == 8192,
            'Original interval must bind the complete exact 584-atom mixture')
    ce = interval['ce_interval']
    lower, upper = endpoint(ce['lower']), endpoint(ce['upper'])
    return ActualEvaluation(prefix, checkpoint_sha, CONTEXTS,
        tuple(row['targets'] for row in records), tuple(digest(raw) for raw in tree_jsons),
        digest(canonical(interval)), digest(raw_input), sum(row['sums']['failure'] for row in records),
        tuple(sum(row['modal'][m] for row in records) for m in range(4)),
        sum(row['sums']['joint'] for row in records), sum(row['sums']['fee'] for row in records),
        sum(row['sums']['reward'] for row in records),
        tuple(sum(row['depths'][d] for row in records) for d in range(3)), lower, upper,
        all(row['text_empty'] for row in records), all(row['text_zero'] for row in records),
        tuple(row['nodes'] for row in records), tuple(row['nontext'] for row in records))


def _gate(anchor, candidate, stage):
    require(type(anchor) is ActualEvaluation and type(candidate) is ActualEvaluation,
            'Complete immutable actual evaluations required')
    require(anchor.context_indices == candidate.context_indices
            and anchor.target_sha256 == candidate.target_sha256, 'Same fixed cohort and target identities')
    if stage == 'supervised':
        require(anchor.all_text_empty and anchor.all_text_quality_zero,
                'Frozen supervised admission requires all initial text empty and zero quality')
        if anchor.node_words != candidate.node_words or anchor.nontext_words != candidate.nontext_words:
            raise FixedSiteInvariantError('Head-only public-state/policy/nontext byte invariant failed')
    changes = tuple(new-old for old, new in zip(anchor.modal_means, candidate.modal_means))
    lower = candidate.ce_lower-anchor.ce_upper
    reasons = []
    if candidate.failure_mass != 0:
        reasons.append('required_modality_completion_failed')
    if stage == 'supervised' and changes[0] <= 0:
        reasons.append('text_mean_not_strictly_improved')
    if stage == 'joint' and any(q < 0 for q in changes):
        reasons.append('modal_mean_regression')
    if lower <= MARGIN:
        reasons.append('strict_unquantized_ce_margin_not_met')
    return GateDecision(stage, not reasons, tuple(reasons), lower, changes, candidate.failure_mass)


def gate_supervised(initial, candidate):
    return _gate(initial, candidate, 'supervised')


def gate_joint(warmup, candidate):
    require(warmup.failure_mass == 0, 'Joint anchor must already meet required completion')
    return _gate(warmup, candidate, 'joint')


def select_first(anchor, ordered_step_evaluations, stage):
    require(stage in ('supervised', 'joint'), 'Known proposal stage required')
    expected = (8, 32) if stage == 'supervised' else (1, 2)
    require(type(ordered_step_evaluations) is tuple and len(ordered_step_evaluations) == 2
            and all(type(row) is tuple and len(row) == 2 and type(row[0]) is int
                    for row in ordered_step_evaluations)
            and tuple(row[0] for row in ordered_step_evaluations) == expected,
            'Both fixed candidate endpoints must be complete and in preregistered order')
    decide = gate_supervised if stage == 'supervised' else gate_joint
    candidates = tuple((step, value.checkpoint_sha256, decide(anchor, value))
                       for step, value in ordered_step_evaluations)
    passing = [row for row in candidates if row[2].accepted]
    step, checkpoint = (passing[0][0], passing[0][1]) if passing else (None, anchor.checkpoint_sha256)
    status = ('selected_first_passing' if passing else
              'capability_not_restored' if stage == 'supervised' else 'warmup_retained')
    return Selection(stage, anchor.checkpoint_sha256, candidates, step, checkpoint, status)
