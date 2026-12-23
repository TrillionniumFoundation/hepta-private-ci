"""Independent finite-tree arithmetic; no producer, model or tensor imports."""
from fractions import Fraction as F
import hashlib
import math
import struct

from audit_codec import need, rational, verify_payload

UPSTREAM_COMMIT = '0da0c244afc878464e9e68d2667eeb763213cf32'
UPSTREAM_TREE_SHA256 = 'ebd7b5d8df3e2daac3e181d63a7bb745ea4aa40d35597388a81890daf4025179'
TREE_FIELDS = {'schema', 'original_schema', 'initial_public_sha256', 'policy_nodes',
    'payloads', 'leaves', 'first_branches', 'payloads_fully_saved', 'integer_total',
    'actual_head_outputs', 'actual_byte_decodes', 'policy_calls', 'leaf_scores',
    'rng_calls', 'context_index', 'target_sha256'}
NODE_FIELDS = {'public_history_sha256', 'state_f32_hex', 'policy_f32_hex',
    'normalized_represented_probabilities', 'integer_counts', 'remaining_refines'}
PAYLOAD_FIELDS = {'mode', 'bytes', 'sha256', 'head_f32_sha256', 'decoded_valid',
    'decode_status', 'feedback_f64_hex', 'quality', 'original_file'}
LEAF_FIELDS = {'payload_ids', 'count', 'depth', 'path', 'quality', 'fee', 'reward',
    'reward_q32_raw'}


def words(value, count, kind='f'):
    width = struct.calcsize('<'+kind)
    need(type(value) is str and len(value) == 2*width*count
         and all(c in '0123456789abcdef' for c in value), 'Canonical little-endian word hex')
    raw = bytes.fromhex(value)
    numbers = struct.unpack('<%d%s' % (count, kind), raw)
    need(all(math.isfinite(v) for v in numbers), 'Finite represented numerical words')
    return raw, numbers


def public_digest(pieces):
    digest = hashlib.sha256()
    for piece in pieces:
        need(type(piece) is bytes, 'Raw public-key byte pieces')
        digest.update(len(piece).to_bytes(8, 'big'))
        digest.update(piece)
    return digest.hexdigest()


def integer_policy(policy_raw):
    need(type(policy_raw) is bytes and len(policy_raw) == 20, 'Five F32 actor probabilities')
    values = struct.unpack('<5f', policy_raw)
    need(all(math.isfinite(v) and 0 < v <= 1 for v in values), 'Positive finite probability words')
    represented = [F(v) for v in values]
    normalized = [v/sum(represented) for v in represented]
    quotas = [11*v for v in normalized]
    base = [v.numerator//v.denominator for v in quotas]
    remainder = 11-sum(base)
    need(0 <= remainder < 5, 'Largest-remainder count')
    priority = sorted(range(5), key=lambda j: (-(quotas[j]-base[j]), j))
    winners = set(priority[:remainder])
    counts = [base[j]+1+(j in winners) for j in range(5)]
    need(sum(counts) == 16 and all(1 <= v <= 12 for v in counts), 'Positive dyadic actor counts')
    return counts, normalized


def q32(value):
    """Independent exact nearest-even rounding, including negative half ties."""
    need(isinstance(value, F) and -1 <= value <= 1, 'Bounded exact reward')
    quotient, remainder = divmod(value.numerator*(1 << 32), value.denominator)
    if 2*remainder > value.denominator or (2*remainder == value.denominator and quotient % 2):
        quotient += 1
    need(abs(value-F(quotient, 1 << 32)) <= F(1, 1 << 33), 'Exact Q32 error bound')
    return quotient


def _node(node, remaining, key, shared):
    need(type(node) is dict and set(node) == NODE_FIELDS
         and type(node['remaining_refines']) is int and node['remaining_refines'] == remaining,
         'Exact policy-node shape and legal remaining budget')
    state, _ = words(node['state_f32_hex'], 16)
    policy, _ = words(node['policy_f32_hex'], 5)
    counts, probabilities = integer_policy(policy)
    need(type(node['integer_counts']) is list and all(type(v) is int for v in node['integer_counts'])
         and node['integer_counts'] == counts, 'Exact integer16 policy from represented F32')
    need(type(node['normalized_represented_probabilities']) is list
         and len(node['normalized_represented_probabilities']) == 5
         and [rational(v) for v in node['normalized_represented_probabilities']] == probabilities,
         'Exact normalized represented policy probabilities')
    need(node['public_history_sha256'] == public_digest(key), 'Public-history digest from actual bytes')
    actual = (state, policy, tuple(counts))
    need(shared.setdefault(key, actual) == actual, 'Same public byte-history has identical actor record')
    return counts


def _expected_layout(root_counts, child_counts):
    """Construct the finite topology without invoking the original tree builder."""
    modes = [0, 1, 2, 3]
    leaves = [dict(payload_ids=[0, 1, 2, 3], count=64*root_counts[4], depth=0, path=['STOP'])]
    branches = []
    for branch in range(8):
        action, sign = branch//2, (-1 if branch % 2 == 0 else 1)
        first = 4+9*branch
        current = [0, 1, 2, 3]
        current[action] = first
        modes.append(action)
        stop = 1+9*branch
        child = child_counts[branch]
        leaves.append(dict(payload_ids=current[:], count=2*root_counts[action]*child[4],
                           depth=1, path=[action, sign, 'STOP']))
        groups = []
        for second in range(4):
            group = []
            for innovation in range(2):
                index = first+1+2*second+innovation
                modes.append(second)
                terminal = current[:]
                terminal[second] = index
                group.append(stop+1+2*second+innovation)
                leaves.append(dict(payload_ids=terminal, count=root_counts[action]*child[second],
                    depth=2, path=[action, sign, second, -1 if innovation == 0 else 1]))
            groups.append(group)
        branches.append(dict(first_action=action, stop_leaf=stop, refine_leaves=groups))
    need(len(modes) == 76 and len(leaves) == 73 and sum(v['count'] for v in leaves) == 1024,
         'Independent complete two-refinement tree mass')
    return modes, leaves, branches


def verify_tree(read_file, record, targets, *, mask_f32, context_index,
                target_sha256, shared_public=None):
    """Return 73 atoms and within-context exact expectations (denominator 1024).

    The caller must provide a fresh shared_public dictionary for each eight-tree
    batch and pass it to all eight calls. It must bind targets/mask/context to
    the original bank independently. No neural state or head is reconstructed.
    """
    need(type(record) is dict and set(record) == TREE_FIELDS, 'Exact complete retained tree schema')
    need(record['schema'] == 'natural-phase-complete-actual-tree-v1'
         and record['original_schema'] == 'neural-media-actual-tree-v1'
         and record['payloads_fully_saved'] is True, 'Original tree and full-payload retention')
    need(type(context_index) is int and 0 <= context_index < 16
         and type(record['context_index']) is int and record['context_index'] == context_index
         and record['target_sha256'] == target_sha256, 'Independent context/target identity binding')
    need(type(targets) in (list, tuple) and len(targets) == 4
         and all(t[0] is True for t in targets) and type(target_sha256) is list
         and len(target_sha256) == 4, 'Four valid independently decoded targets')
    need(type(mask_f32) is bytes and mask_f32 == struct.pack('<4f', 1, 1, 1, 1),
         'Original four-present F32 mask bytes')
    for name, count in {'integer_total':1024, 'actual_head_outputs':76,
            'actual_byte_decodes':76, 'policy_calls':9, 'leaf_scores':73, 'rng_calls':0}.items():
        need(type(record[name]) is int and record[name] == count, 'Tree count field: '+name)
    nodes, payloads, leaves, branches = (record[k] for k in
                                      ('policy_nodes', 'payloads', 'leaves', 'first_branches'))
    need(all(type(v) is list for v in (nodes, payloads, leaves, branches))
         and tuple(map(len, (nodes, payloads, leaves, branches))) == (9, 76, 73, 8),
         'Complete fixed tree record counts')
    shared = {} if shared_public is None else shared_public
    need(type(shared) is dict, 'Explicit batch public-history dictionary')
    initial_state, _ = words(nodes[0]['state_f32_hex'], 16)
    root_key = (initial_state, mask_f32)
    need(record['initial_public_sha256'] == public_digest(root_key), 'Initial public state/mask digest')
    root_counts = _node(nodes[0], 2, root_key, shared)
    # Read and decode every occurrence; content addressing may reuse the same file.
    known_modes = [0, 1, 2, 3]+[m for b in range(8) for m in
        [b//2, 0, 0, 1, 1, 2, 2, 3, 3]]
    actual = []
    for mode, item in zip(known_modes, payloads):
        need(type(item) is dict and set(item) == PAYLOAD_FIELDS, 'Exact retained payload schema')
        actual.append(verify_payload(read_file, mode, item, targets[mode]))
    child_counts, keys = [], []
    for branch in range(8):
        key = root_key+(bytes([branch//2]), actual[4+9*branch]['raw'])
        child_counts.append(_node(nodes[branch+1], 1, key, shared))
        keys.append(key)
    modes, expected, expected_branches = _expected_layout(root_counts, child_counts)
    need(modes == known_modes, 'Independent payload-position construction')
    for index, wanted in enumerate(expected_branches):
        need(type(branches[index]) is dict and set(branches[index])
             == {'first_action','public_key','stop_leaf','refine_leaves'}, 'Exact branch schema')
        need(type(branches[index]['first_action']) is int and type(branches[index]['stop_leaf']) is int
             and type(branches[index]['refine_leaves']) is list
             and all(type(group) is list and all(type(v) is int for v in group)
                     for group in branches[index]['refine_leaves']), 'Typed branch indices')
        need(branches[index] == dict(wanted, public_key=public_digest(keys[index])),
             'All branch pointers, public key and fixed order')
    sums = {k:F(0) for k in ('G','fee','reward','depth','text_invalid','text_empty','text_bytes')}
    modal, atoms = [F(0)]*4, []
    for saved, wanted in zip(leaves, expected):
        need(type(saved) is dict and set(saved) == LEAF_FIELDS, 'Exact terminal leaf schema')
        need(type(saved['count']) is int and type(saved['depth']) is int
             and type(saved['payload_ids']) is list and all(type(v) is int for v in saved['payload_ids'])
             and type(saved['path']) is list and all(type(v) is int or v == 'STOP' for v in saved['path'])
             and all(saved[k] == wanted[k] for k in wanted), 'Complete leaf payload/action/mass/budget topology')
        chosen = [actual[i] for i in wanted['payload_ids']]
        scores = [entry['quality'] for entry in chosen]
        quality = sum(scores, F(0))/8+min(scores)/2
        charge = F((10, 15, 19)[wanted['depth']], 64)
        reward = quality-charge
        raw = q32(reward)
        for name, value in (('quality', quality), ('fee', charge), ('reward', reward)):
            need(rational(saved[name]) == value, 'Exact joint leaf '+name)
        need(type(saved['reward_q32_raw']) is int and saved['reward_q32_raw'] == raw,
             'Exact nearest-even Q32 terminal reward')
        atoms.append(dict(count=wanted['count'], reward_q32_raw=raw,
                          continuation_f64_bits='0000000000000000'))
        weight = F(wanted['count'], 1024)
        text = chosen[0]
        values = dict(G=quality, fee=charge, reward=reward, depth=wanted['depth'],
            text_invalid=int(not text['decoded'][0]),
            text_empty=int(text['decoded'][0] and not text['raw']), text_bytes=len(text['raw']))
        for name, value in values.items():
            sums[name] += weight*value
        for mode in range(4):
            modal[mode] += weight*scores[mode]
    return dict(atoms=atoms, rational_metrics=sums, exact_modal_quality=modal,
        context_index=context_index, expectation_denominator=1024,
        checked_counts=dict(payload_occurrences=76, policy_records=9, leaves=73,
                            first_branches=8, integer_total=1024),
        original_payload_names=sorted({entry['name'] for entry in actual}),
        public_consistency_scope='provided_batch_dictionary' if shared_public is not None else 'this_tree_only',
        recorded_only=['Head tensor provenance and argmax/rounding from unsaved heads',
                       'Neural initial/advance/policy computation and hidden state trajectories',
                       'Actual target-free execution ordering, original call counts and absence of RNG calls'])
