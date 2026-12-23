"""Fixed-tree public-policy relaxation checks; no producer or model imports."""
from fractions import Fraction as F
import hashlib
import struct

from audit_batches import parse
from audit_codec import need, pair, rational
from audit_interval import GRID, exp_negative, negative_log
from audit_tree import public_digest, words

UPSTREAM_TREE_SHA256 = 'ebd7b5d8df3e2daac3e181d63a7bb745ea4aa40d35597388a81890daf4025179'
FIELDS = {'schema','common_exponent_center','eta','lower_relaxed_scaled_partition',
    'candidate_scaled_partition_upper','quantized_ce_regret_upper','unquantized_ce_regret_upper',
    'initial_public_groups','continuation_details','shared_neural_policy_optimality_claimed',
    'outer_generator_global_optimality_claimed','population_error_bound','work'}
MARGIN = F(1, 1 << 32)


def mean(boxes):
    need(len(boxes) > 0, 'Nonempty conditional outcome law')
    return tuple(sum((v[side] for v in boxes), F(0))/len(boxes) for side in (0,1))


def t16(menu):
    """Exact minimum over five positive integer counts totaling sixteen."""
    need(len(menu) == 5, 'Five legal actions at every public decision')
    return tuple((sum((v[side] for v in menu), F(0))
                  +11*min(v[side] for v in menu))/16 for side in (0,1))


def negative_log_ratio(value):
    """Extend the independent log enclosure by exact binary rescaling."""
    need(isinstance(value,F) and F(1,16384) <= value <= 1, 'Original comparable ratio domain')
    scaled, power = value, 0
    while scaled < F(1,2):
        scaled *= 2
        power += 1
    need(0 <= power <= 13 and F(1,2) <= scaled <= 1, 'Exact binary log reduction')
    lo, hi = negative_log(scaled)
    two_lo, two_hi = negative_log(F(1,2))
    return lo+power*two_lo, hi+power*two_hi


def original_box(value):
    need(type(value) is list and len(value) == 2, 'Two original rational interval endpoints')
    lower, upper = (rational(v) for v in value)
    need(0 < lower <= upper <= 1, 'Positive ordered scaled moment enclosure')
    return lower, upper


def contains(saved, independent):
    lower, upper = original_box(saved)
    need(lower <= independent[0] <= independent[1] <= upper,
         'Original interval contains independent rational moment enclosure')


def _trees(read_file, prefix, batch):
    # The caller must first run verify_batch with independently bound bank data.
    need(type(batch) is dict and batch.get('passed') is True and batch.get('prefix') == prefix
         and batch.get('trees') == 8 and batch.get('atom_count') == 584
         and batch.get('total_count') == 8192, 'Previously validated complete eight-tree batch')
    identities, contexts = batch['tree_json_identities'], batch['context_indices']
    need(type(identities) is list and len(identities) == 8
         and type(contexts) is list and len(contexts) == 8, 'Prior tree identities/context order')
    records, roots, branch_keys = [], [], []
    for index in range(8):
        raw = read_file(prefix+'/tree_%02d.json' % index)
        need(type(raw) is bytes and 0 < len(raw) <= 131072
             and identities[index] == dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest()),
             'Oracle tree bytes equal prior independently validated tree bytes')
        tree = parse(raw)
        need(tree['context_index'] == contexts[index] and len(tree['leaves']) == 73
             and len(tree['first_branches']) == 8, 'Bound original context and complete topology')
        state, _ = words(tree['policy_nodes'][0]['state_f32_hex'],16)
        root = (state,struct.pack('<4f',1,1,1,1))
        need(tree['initial_public_sha256'] == public_digest(root), 'Actual initial-state/mask public key')
        keys = []
        for branch in range(8):
            payload = tree['payloads'][4+9*branch]
            body = read_file(payload['original_file']['name'])
            need(type(body) is bytes and len(body) == payload['bytes']
                 and hashlib.sha256(body).hexdigest() == payload['sha256'],
                 'Original first-emission bytes bound again for public grouping')
            key = root+(bytes([branch//2]),body)
            need(tree['first_branches'][branch]['public_key'] == public_digest(key),
                 'Actual public history includes action and bytes, not sign or context ID')
            keys.append(key)
        records.append(tree); roots.append(root); branch_keys.append(keys)
    return records, roots, branch_keys


def reconstruct(records, root_keys, branch_keys):
    cache, leaf_boxes = {}, []
    for tree in records:
        boxes = []
        for leaf in tree['leaves']:
            raw = leaf['reward_q32_raw']
            need(type(raw) is int and -(1 << 32) <= raw <= (1 << 32), 'Bound prior Q32 reward')
            if raw not in cache:
                cache[raw] = tuple(F(v,GRID) for v in exp_negative(1+F(raw,1 << 32)))
            boxes.append(cache[raw])
        leaf_boxes.append(boxes)
    roots = {}
    for index, key in enumerate(root_keys):
        roots.setdefault(key,[]).append(index)
    totals, details, aggregation = [F(0),F(0)], [], []
    for root_key, indices in roots.items():
        actions, children = [], []
        for first in range(4):
            groups = {}
            for index in indices:
                for branch_number, branch in enumerate(records[index]['first_branches']):
                    if branch['first_action'] == first:
                        groups.setdefault(branch_keys[index][branch_number],[]).append((index,branch))
            weighted, edges = [F(0),F(0)], []
            need(sum(map(len,groups.values())) == 2*len(indices), 'Both innovations for each context')
            for key, members in groups.items():
                menu = []
                for second in range(4):
                    menu.append(mean([mean([leaf_boxes[index][j] for j in branch['refine_leaves'][second]])
                                      for index,branch in members]))
                menu.append(mean([leaf_boxes[index][branch['stop_leaf']] for index,branch in members]))
                value = t16(menu)
                mass = F(len(members),2*len(indices))
                for side in (0,1):
                    weighted[side] += mass*value[side]
                edges.append((len(details),mass))
                details.append(dict(public_history_sha256=public_digest(key),conditional_members=len(members),
                                    action_q_intervals=menu,value_interval=value))
            actions.append(tuple(weighted))
            children.append(edges)
        actions.append(mean([leaf_boxes[index][0] for index in indices]))
        value = t16(actions)
        for side in (0,1):
            totals[side] += F(len(indices),8)*value[side]
        aggregation.append(dict(index=len(details),mass=F(len(indices),8),children=children))
        details.append(dict(initial_public_sha256=public_digest(root_key),context_members=len(indices),
                            action_q_intervals=actions,value_interval=value))
    candidate = tuple(sum((F(leaf['count'],8192)*leaf_boxes[index][j][side]
        for index,tree in enumerate(records) for j,leaf in enumerate(tree['leaves'])),F(0)) for side in (0,1))
    need(0 < totals[0] <= totals[1] <= 1 and 0 < candidate[0] <= candidate[1] <= 1
         and totals[0] <= candidate[1], 'Comparable independently enclosed relaxed/candidate moments')
    return dict(relaxed=tuple(totals),candidate=candidate,details=details,
                initial_public_groups=len(roots),distinct_exponents=len(cache),aggregation=aggregation)


def verify_oracle(read_file, validated_batch, prefix='eval_final'):
    """Verify the original post-training oracle after verify_batch succeeds.

    validated_batch must be the in-process result for the bank-bound eval batch.
    This checks serialized finite trees, not whether a neural model emitted them.
    """
    records, roots, keys = _trees(read_file,prefix,validated_batch)
    independent = reconstruct(records,roots,keys)
    original = read_file('fixed_generator_oracle.json')
    need(type(original) is bytes and 0 < len(original) <= 256*1024, 'Bounded original oracle JSON')
    report = parse(original)
    need(type(report) is dict and set(report) == FIELDS
         and report['schema'] == 'fixed-generator-public-feedback-dyadic-relaxation-v1'
         and report['common_exponent_center'] == '-1' and report['eta'] == '1',
         'Exact frozen fixed-generator oracle profile')
    need(report['shared_neural_policy_optimality_claimed'] is False
         and report['outer_generator_global_optimality_claimed'] is False
         and report['population_error_bound'] is None, 'Restricted finite-tree relaxation scope')
    need(type(report['initial_public_groups']) is int
         and report['initial_public_groups'] == independent['initial_public_groups'],
         'Original initial-public-state group count')
    details = report['continuation_details']
    need(type(details) is list and len(details) == len(independent['details']),
         'Complete original continuation and root detail list')
    for actual, expected in zip(details,independent['details']):
        need(type(actual) is dict and set(actual) == set(expected), 'Exact ordered oracle detail fields')
        for name in expected:
            if name.endswith('_members'):
                need(type(actual[name]) is int and actual[name] == expected[name],
                     'Exact conditional/context multiplicity')
            elif name.endswith('_sha256'):
                need(actual[name] == expected[name], 'Exact ordered public-group identity')
        need(type(actual['action_q_intervals']) is list and len(actual['action_q_intervals']) == 5,
             'Complete five-action original Q enclosure menu')
        for saved, enclosed in zip(actual['action_q_intervals'],expected['action_q_intervals']):
            contains(saved,enclosed)
        contains(actual['value_interval'],expected['value_interval'])
        need(original_box(actual['value_interval'])
             == t16([original_box(v) for v in actual['action_q_intervals']]),
             'Original value endpoints use the exact integer16 minimization operator')
    lower = rational(report['lower_relaxed_scaled_partition'])
    upper = rational(report['candidate_scaled_partition_upper'])
    bound = rational(report['quantized_ce_regret_upper'])
    unquantized = rational(report['unquantized_ce_regret_upper'])
    need(0 < lower <= upper <= 1 and lower/upper >= F(1,16384), 'Original comparable L/U domain')
    saved_total = F(0)
    for root in independent['aggregation']:
        original_root = details[root['index']]
        saved_total += root['mass']*original_box(original_root['value_interval'])[0]
        for action, edges in enumerate(root['children']):
            weighted = tuple(sum((mass*original_box(details[index]['value_interval'])[side]
                                  for index,mass in edges),F(0)) for side in (0,1))
            need(original_box(original_root['action_q_intervals'][action]) == weighted,
                 'Original root action interval equals its conditional public-group mixture')
    need(lower == saved_total, 'Original L equals the context-weighted relaxed root lower endpoints')
    need(lower <= independent['relaxed'][0] and independent['candidate'][1] <= upper,
         'Original L and U bound separately enclosed true relaxed and candidate moments')
    log_bounds = negative_log_ratio(lower/upper)
    need(bound >= log_bounds[1] >= 0 and unquantized == bound+MARGIN,
         'Original regret upper bound and exact two-policy Q32 margin')
    tighter = negative_log_ratio(independent['relaxed'][0]/independent['candidate'][1])
    work = report['work']
    need(type(work) is dict and set(work) == {'exp_terms','exp_squares','log_terms'}
         and all(type(v) is int and v >= 0 for v in work.values()), 'Nonnegative recorded oracle work')
    return dict(passed=True,prefix=prefix,oracle_sha256=hashlib.sha256(original).hexdigest(),
        tree_json_identities=validated_batch['tree_json_identities'],
        context_indices=validated_batch['context_indices'],trees=8,leaves=584,total_count=8192,
        initial_public_groups=independent['initial_public_groups'],
        public_decision_groups=len(details),action_intervals=5*len(details),
        distinct_exponents=independent['distinct_exponents'],
        independent_relaxed_scaled_partition=[pair(v) for v in independent['relaxed']],
        independent_candidate_scaled_partition=[pair(v) for v in independent['candidate']],
        original_lower_relaxed_scaled_partition=pair(lower),original_candidate_scaled_partition_upper=pair(upper),
        independent_minus_log_original_ratio=[pair(v) for v in log_bounds],
        original_quantized_ce_regret_upper=pair(bound),original_unquantized_ce_regret_upper=pair(unquantized),
        independent_quantized_ce_regret_upper=pair(tighter[1]),exact_unquantized_margin=pair(MARGIN),
        original_work=dict(work),upstream_tree_sha256=UPSTREAM_TREE_SHA256,
        scope='Fixed recorded trees and public-history integer16-policy relaxation on this eight-context empirical law.',
        shared_neural_policy_optimality_claimed=False,outer_generator_global_optimality_claimed=False,
        population_error_bound=None,
        recorded_only=['Original work counters and the instructions actually executed',
            'Neural head/state provenance and actual target-free execution; inherited from batch scope',
            'Attainability of the independently optimal count policy by a shared neural actor'])
