"""Frozen saved-data dyadic64 episode controller and exact-law verifier.

One bounded pre-action source result; errors select complete column A.
No generator, actor, codec, optimizer, exp/log or entropy source is called.
"""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import io
import json
import lzma
import math
import os
import re
import resource
import signal
import stat
import sys
import time
import zipfile

Q = 1 << 192
MASK = bytes.fromhex('0000803f' * 4)
COUNTS, START = 0, None
CAPS = {'source.original.py': 65536, 'input.original.json': 32768,
        'CONTROLLER.json': 2 << 20, 'AUDIT.json': 512 << 10,
        'SYNTHETIC.json': 128 << 10, 'RECEIPT.json': 32768,
        'ARTIFACT_MANIFEST.json': 32768}


class Unknown(Exception):
    pass


def need(ok, reason):
    global COUNTS
    COUNTS += 1
    if START is not None and time.monotonic() - START > 100:
        raise Unknown('work_deadline')
    if not ok:
        raise ValueError(reason)


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(raw):
    return {'bytes': len(raw), 'sha256': sha(raw),
            'git_blob': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}


def unique(pairs):
    out = {}
    for k, v in pairs:
        need(k not in out, 'duplicate_json_key')
        out[k] = v
    return out


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def integer(x):
    if type(x) is int:
        n = x
    else:
        need(type(x) is str and len(x) <= 310 and re.fullmatch(r'0|-?[1-9][0-9]*', x) is not None, 'integer_lexeme')
        n = int(x)
    need(abs(n).bit_length() <= 1024, 'integer_domain')
    return n


def rat(x):
    need(type(x) is list and len(x) == 2, 'rational_pair')
    n, d = map(integer, x)
    need(d > 0, 'positive_denominator')
    q = F(n, d)
    need(q.numerator == n and q.denominator == d, 'canonical_rational')
    return q


def pair(x):
    need(max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= 1024, 'result_fraction_domain')
    return [str(x.numerator), str(x.denominator)]


def read_pinned(pin):
    path = Path(pin['path'])
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_size == pin['bytes'] <= 4 << 20, 'input_regular_size')
    with path.open('rb') as f:
        raw = f.read(pin['bytes'] + 1)
    after = path.lstat()
    need(all(getattr(before, k) == getattr(after, k) for k in ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')), 'input_changed_during_read')
    need(identity(raw) == {k: pin[k] for k in ('bytes', 'sha256', 'git_blob')}, 'input_identity')
    return raw


def framed(parts):
    return b''.join(len(p).to_bytes(8, 'big') + p for p in parts)


def public_key(h0, mask, action=None, payload=None):
    need(type(h0) is bytes and len(h0) == 64 and type(mask) is bytes and len(mask) == 16, 'public_root_shape')
    if action is None:
        need(payload is None, 'root_has_no_payload')
        return framed((h0, mask)).hex()
    need(type(action) is int and 0 <= action < 4 and type(payload) is bytes and len(payload) <= 32768, 'public_successor_shape')
    return framed((h0, mask, bytes([action]), payload)).hex()


def feature_key(h, remaining, mask):
    need(type(h) is bytes and len(h) == 64 and type(mask) is bytes and len(mask) == 16, 'feature_shape')
    need(type(remaining) is int and remaining in (1, 2), 'remaining_domain')
    extra = bytes.fromhex('0000803f00000000' if remaining == 2 else '0000003f0000003f')
    return (h + extra + mask).hex()


def bucket(ticket, weights):
    need(type(weights) is list and 1 <= len(weights) <= 5 and all(type(w) is int and w > 0 for w in weights), 'bounded_positive_weights')
    need(sum(weights) <= 65536, 'weight_total')
    need(type(ticket) is int and 0 <= ticket < sum(weights), 'ticket_range')
    cumulative = 0
    for i, weight in enumerate(weights):
        need(type(weight) is int and weight > 0, 'positive_integer_weight')
        cumulative += weight
        if ticket < cumulative:
            return i
    raise ValueError('unreachable_ticket')


class EpisodeController:
    """Persistent full column; pre-action source errors select A before any action."""
    def __init__(self, plan, domain):
        need(domain in ('public_history', 'actor_feature'), 'explicit_domain')
        encoded = canonical(plan)
        need(len(encoded) <= 2 << 20, 'bounded_plan')
        body = parse(encoded)
        need(body['schema'] == 'hepta.fixed677d.p50.dyadic64-controller.v1', 'dyadic_controller_schema')
        recorded = body.pop('controller_id')
        need(sha(canonical(body)) == recorded, 'plan_identity')
        self.plan_id, self.domain, self.roots = recorded, domain, body['domains'][domain]

    def begin(self, root_public_key, status, word_hi=0, word_lo=0):
        """Consume one already-completed bounded source result before any action.
        status 0 is success; 1/2/3 mean reported error/timeout/incomplete.
        Malformed result words also select A. No entropy is called here.
        """
        if root_public_key not in self.roots:
            raise Unknown('unrecognized_public_root')
        row = self.roots[root_public_key]
        chosen, outcome, attempts = 0, 'NOT_REQUIRED', 0
        if len(row['columns']) == 2:
            attempts = 1
            th, tl = row['threshold_u32']
            need(type(th) is int and type(tl) is int
                 and 0 <= th < 1 << 32 and 0 <= tl < 1 << 32
                 and (th != 0 or tl != 0), 'frozen_unsigned_threshold')
            good = (type(status) is int and status == 0
                    and type(word_hi) is int and type(word_lo) is int
                    and 0 <= word_hi < 1 << 32 and 0 <= word_lo < 1 << 32)
            if good:
                chosen = 0 if word_hi < th or (word_hi == th and word_lo < tl) else 1
                outcome = 'SUCCESS'
            elif type(status) is int and status in (1, 2, 3):
                outcome = ('REPORTED_ERROR', 'TIMEOUT', 'INCOMPLETE')[status-1]
            else:
                outcome = 'MALFORMED_SOURCE_RESULT'
        else:
            need(len(row['columns']) == 1 and row['threshold_u32'] is None, 'single_column_no_draw')
        return {'plan': self.plan_id, 'domain': self.domain, 'root': root_public_key,
                'column': chosen, 'column_id': row['columns'][chosen]['id'], 'stage': 0,
                'first_action': None, 'preaction_source_outcome': outcome,
                'preaction_source_call_cap': attempts,
                'actual_source_cost_not_observed': None}

    def begin_signed(self, root_public_key, status, word_i64):
        """Signed ABI alternative: preserve the full 64-bit pattern, including negatives."""
        if type(word_i64) is int and -(1 << 63) <= word_i64 < 1 << 63:
            hi, lo = (word_i64 >> 32) & 0xffffffff, word_i64 & 0xffffffff
        else:
            hi, lo = -1, -1
        return self.begin(root_public_key, status, hi, lo)

    def act(self, state, observation_key, ticket):
        need(type(state) is dict and state['plan'] == self.plan_id and state['domain'] == self.domain, 'episode_identity')
        need(state['root'] in self.roots and type(state['column']) is int, 'episode_root_column')
        row = self.roots[state['root']]
        need(0 <= state['column'] < len(row['columns']), 'column_index')
        column = row['columns'][state['column']]
        need(state['column_id'] == column['id'] and state['stage'] in (0, 1), 'persistent_column_or_finished')
        if state['stage'] == 0:
            need(state['first_action'] is None, 'first_stage')
            candidates = [0]
        else:
            a = state['first_action']
            need(type(a) is int and 0 <= a < 4, 'first_action')
            candidates = [1 + 2 * a, 2 + 2 * a]
        matches = [i for i in candidates if row['observations'][i] == observation_key]
        if not matches:
            raise Unknown('unrecognized_public_successor')
        need(all(column['counts'][i] == column['counts'][matches[0]] for i in matches), 'observation_alias')
        action = bucket(ticket, column['counts'][matches[0]])
        nxt = dict(state)
        nxt['stage'] = 2 if state['stage'] == 1 or action == 4 else 1
        if state['stage'] == 0:
            nxt['first_action'] = action
        return action, nxt


def occupancy(counts):
    need(type(counts) is list and len(counts) == 9, 'nine_policy_rows')
    out = []
    for n, row in enumerate(counts):
        need(type(row) is list and len(row) == 5 and all(type(x) is int and 1 <= x <= 10 for x in row)
             and sum(row) == 16 and all(2*row[a]+row[b] <= 22 for a in range(5) for b in range(5) if a != b), 'D16_P50_row')
        reach = F(1) if n == 0 else F(counts[0][(n-1)//2], 32)
        out += [reach * F(k, 16) for k in row]
    return out


def row_value(row, u, c):
    total = F()
    for i, n, d in row['terms']:
        need(c*45 <= i < (c+1)*45, 'local_row_indices')
        total += F(integer(n), integer(d)) * u[i-c*45]
    return total


def check_local(mapping, u, c, include_floors):
    for row in mapping['equalities']:
        if row['terms'] and row['terms'][0][0] // 45 == c:
            need(row_value(row, u, c) == rat(row['rhs']), 'flow_or_alias')
    for row in mapping['greater_equal_inequalities']:
        if row['terms'] and row['terms'][0][0] // 45 == c and (include_floors or row['kind'] != 'quality'):
            need(row_value(row, u, c) >= rat(row['rhs']), 'minimum_mass_or_floor')
    for n in range(9):
        reach = sum(u[5*n:5*n+5], F())
        need(reach > 0 and all(16*u[5*n+a] <= 10*reach for a in range(5))
             and all(16*(2*u[5*n+a]+u[5*n+b]) <= 22*reach for a in range(5) for b in range(5) if a != b), 'homogeneous_P50')


def measures(mapping, cache, u, c):
    qualities, lower, upper, mass = [F() for _ in range(4)], F(), F(), F()
    for leaf in mapping['leaves'][73*c:73*(c+1)]:
        prob = rat(leaf['chance']) * u[leaf['variable']-45*c]
        mass += prob
        e = cache[leaf['reward_q32_raw']]
        lower += prob * F(integer(e['lower_grid_integer']), Q)
        upper += prob * F(integer(e['upper_grid_integer']), Q)
        for m, value in enumerate(leaf['quality']):
            qualities[m] += prob * rat(value)
    need(mass == 1 and 0 <= lower <= upper <= 1, 'complete_conditional_law')
    return qualities, [lower, upper]


def load_routes(xz_raw, spec, public_mapping, feature_report):
    decoder = lzma.LZMADecompressor(memlimit=64 << 20)
    raw = decoder.decompress(xz_raw, max_length=32 << 20)
    need(decoder.eof and not decoder.unused_data and len(raw) == spec['zip_bytes'] and sha(raw) == spec['zip_sha256'], 'single_original_zip')
    routes, source_ids = [], {}
    public_groups, feature_groups = {}, {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        need(len(infos) == 59 and len({i.filename for i in infos}) == 59
             and all(not i.is_dir() and 0 <= i.file_size <= 4 << 20 for i in infos), 'fixed_zip_namespace')
        manifest_raw = z.read('ARTIFACT_MANIFEST.json')
        need(identity(manifest_raw)['git_blob'] == '517e156e99424ebc154893fcdf105968db73d5c2', 'failed_prefix_manifest')
        manifest = parse(manifest_raw)
        pins = {r['name']: r for r in manifest['files']}
        need(len(pins) == 58 and manifest['complete'] is False and set(pins) | {'ARTIFACT_MANIFEST.json'} == {i.filename for i in infos}, 'failed_prefix_scope_preserved')

        def member(name):
            data = z.read(name)
            need(len(data) == pins[name]['bytes'] and sha(data) == pins[name]['sha256'], 'member_identity:' + name)
            return data

        need(pins['checkpoints/proposed.f32le']['sha256'] == spec['current_checkpoint'], 'candidate_generator')
        need(pins['checkpoints/incumbent.f32le']['sha256'] == spec['floor_checkpoint'], 'original_floor_generator')
        for name, git in spec['scientific_source_blobs'].items():
            data = member(name)
            need(identity(data)['git_blob'] == git, 'scientific_source_identity')
            source_ids[name] = identity(data)
        observed = {(r['context'], r['node']): r for r in feature_report['nodes']}
        for c in range(8):
            name = f'train_candidate/tree_{c:02}.json'
            tree_raw = member(name)
            t = parse(tree_raw)
            need(t['schema'] == 'neural-media-complete-tree-payload-v1' and t['decoder_route'] == 'text-initial-memory-v1'
                 and t['integer_total'] == 1024 and t['all_canonical_paths_constructed'] is True
                 and t['payloads_fully_saved'] is True and t['failure_probability_count'] == 0, 'fixed_complete_tree')
            ns, ls, ps = t['policy_nodes'], t['leaves'], t['payloads']
            need(len(ns) == 9 and len(ls) == 73 and len(ps) == 76 and len(t['first_branches']) == 8, 'H2_shape')
            need(t['actual_head_outputs'] == t['actual_byte_decodes'] == 76 and t['policy_calls'] == 9 and t['leaf_scores'] == 73, 'saved_call_counts')
            storage = t['payload_storage']
            blob = member(storage['bundle']['name'])
            need(len(blob) == storage['bundle']['bytes'] and sha(blob) == storage['bundle']['sha256']
                 and len(storage['offsets']) == 76 and storage['offsets'][0] == 0, 'payload_storage')
            payloads = []
            for j, p in enumerate(ps):
                begin, end = storage['offsets'][j], storage['offsets'][j] + p['bytes']
                need(end == (storage['offsets'][j+1] if j < 75 else len(blob)), 'payload_contiguous')
                data = blob[begin:end]
                need(len(data) == p['bytes'] and sha(data) == p['sha256'] and p['structural_complete'] is True, 'saved_complete_payload')
                payloads.append(data)
            h0 = bytes.fromhex(ns[0]['state_f32_hex'])
            root_key = public_key(h0, MASK)
            need(sha(bytes.fromhex(root_key)) == t['initial_public_sha256'], 'root_public_bytes')
            keys = {'public_history': [], 'actor_feature': []}
            for n, node in enumerate(ns):
                need(node['completed_modalities'] == [True]*4 and node['legal_actions'] == list(range(5))
                     and node['remaining_refines'] == (2 if n == 0 else 1), 'complete_legal_node')
                feature = feature_key(bytes.fromhex(node['state_f32_hex']), node['remaining_refines'], MASK)
                if n == 0:
                    public = root_key
                else:
                    a, j = (n-1)//2, n-1
                    s = -1 if j % 2 == 0 else 1
                    stop = ls[1+9*j]
                    need(stop['path'] == [a, s, 'STOP'] and stop['payload_ids'][a] == 4+9*j, 'first_branch_path')
                    public = public_key(h0, MASK, a, payloads[stop['payload_ids'][a]])
                    need(t['first_branches'][j]['first_action'] == a and t['first_branches'][j]['stop_leaf'] == 1+9*j
                         and sha(bytes.fromhex(public)) == t['first_branches'][j]['public_key'], 'branch_public_identity')
                need(sha(bytes.fromhex(public)) == node['public_history_sha256'], 'complete_history_identity')
                need(observed[c, n]['feature_hex'] == feature and observed[c, n]['public_sha256'] == node['public_history_sha256'], 'prior_feature_evidence')
                keys['public_history'].append(public)
                keys['actor_feature'].append(feature)
                public_groups.setdefault(public, []).append([c, n])
                feature_groups.setdefault(feature, []).append([c, n])
            for i, leaf in enumerate(ls):
                ref = public_mapping['leaves'][73*c+i]
                qs = [rat(ps[k]['quality']) for k in leaf['payload_ids']]
                need(ref['context'] == c and ref['leaf'] == i and ref['path'] == leaf['path']
                     and ref['quality'] == [pair(x) for x in qs] and ref['reward_q32_raw'] == leaf['reward_q32_raw'], 'saved_leaf_mapping')
                need(leaf['terminal_status'] == 'complete' and leaf['structural_complete'] is True, 'no_failure_leaf')
            routes.append({'root': root_key, 'keys': keys, 'tree': identity(tree_raw),
                           'baseline_counts': [node['integer_counts'] for node in ns]})
    need(len({x['root'] for x in routes}) == 8 and len(public_groups) == 64 and len(feature_groups) == 40, 'complete_public_feature_groups')
    need(all(len({x[0] for x in g}) == 1 for g in feature_groups.values()), 'no_hidden_root_split_for_feature')
    return routes, source_ids


def alias_counts(counts, keys):
    by_key = {}
    for row, key in zip(counts, keys):
        need(key not in by_key or row == by_key[key], 'column_public_feature_alias')
        by_key[key] = row


def verify_and_compile(spec, raw, source_sha):
    parsed = {k: parse(v) for k, v in raw.items() if k != 'archive'}
    mappings = {'public_history': parsed['public_mapping'], 'actor_feature': parsed['feature_mapping']}
    pub, feat = mappings['public_history'], mappings['actor_feature']
    need(len(pub['leaves']) == len(feat['leaves']) == 584 and pub['leaves'] == feat['leaves']
         and pub['variables'] == feat['variables'] and len(pub['variables']) == 360, 'same_fixed_matrix_leaves')
    need(len(pub['equalities']) == 112 and len(feat['equalities']) == 232, 'public_feature_equalities')
    need(pub['greater_equal_inequalities'] == feat['greater_equal_inequalities']
         and len(pub['greater_equal_inequalities']) == 392, 'original_floors_and_mass_rows')
    need(pub['global_context_probability'] == feat['global_context_probability'] == ['1', '8']
         and pub['Q'] == feat['Q'] == 1 << 32, 'fixed_prior_reward_grid')
    cache = parsed['exp_cache']
    need(cache['grid_bits'] == 192 and cache['center_q32_raw'] == pub['center_q32_raw'] == 2662452046, 'same_cached_center')
    exp_rows = {r['reward_q32_raw']: r for r in cache['rows']}
    need(len(cache['rows']) == len(exp_rows) == 408
         and all(0 < integer(e['lower_grid_integer']) <= integer(e['upper_grid_integer']) <= Q for e in exp_rows.values()), 'saved_408_intervals')
    result, certs, catalog = parsed['p50_result'], parsed['certificates'], parsed['catalog']
    need(result['status'] == 'EXACT_ALL_ROOTS_CLOSED' and result['all_roots_exact'] is True
         and result['new_exp'] == result['new_log'] == 0 and result['current'] == spec['current_checkpoint']
         and result['floor_center'] == spec['floor_checkpoint'], 'frozen_closed_result')
    need(certs['NN_realization_claimed'] is False and certs['true_exponential_optimum_claimed'] is False, 'source_scope')
    manifests = {r['name']: r for r in parsed['p50_manifest']['files']}
    need(parsed['p50_manifest']['complete_publication'] is True, 'complete_p50_manifest')
    for key, name in spec['manifest_members'].items():
        need(manifests[name]['sha256'] == sha(raw[key]) and manifests[name]['bytes'] == len(raw[key]), 'p50_member:' + key)
    routes, science_sources = load_routes(raw['archive'], spec, pub, parsed['feature_report'])
    roots = {(r['domain'], r['context']): r for r in certs['complete_roots_only']}
    catalog_roots = {(r['domain'], r['context']): r for r in catalog['roots']}
    need(len(roots) == len(catalog_roots) == 16 and set(roots) == set(catalog_roots), '16_root_records')
    plan = {'schema': 'hepta.fixed677d.p50.episode-mixture-controller.v1', 'source_sha256': source_sha,
            'generator_checkpoint_sha256': spec['current_checkpoint'], 'original_floor_checkpoint_sha256': spec['floor_checkpoint'],
            'scientific_sources_not_imported': science_sources, 'global_prior': ['1', '8'],
            'domain_selection_is_explicit': True, 'positive_action_denominator': 16,
            'column_draw_once_per_episode': True, 'live_model_validation_performed': False,
            'entropy_contract': 'Independent uniform root ticket and new uniform action tickets; supplied by caller.',
            'bounded_adapter_UNKNOWN_is_not_in_certified_law': True,
            'conditioning_global_cohort_on_sampler_success_changes_prior': True,
            'input_binding': {k: identity(v) for k, v in raw.items()}, 'domains': {d: {} for d in mappings}}
    audit, global_cost, policy_count = [], {d: [F(), F()] for d in mappings}, 0
    for domain in ('public_history', 'actor_feature'):
        mapping = mappings[domain]
        for c in range(8):
            cert = roots[domain, c]
            entries = catalog_roots[domain, c]['columns']
            need(5 <= len(entries) <= 133 and len({v['id'] for v in entries}) == len(entries), 'bounded_unique_catalog')
            columns = {v['id']: v for v in entries}
            floors = [None]*4
            for row in mapping['greater_equal_inequalities']:
                if row['kind'] == 'quality' and row['context'] == c:
                    need(floors[row['modality']] is None, 'unique_quality_row')
                    floors[row['modality']] = rat(row['rhs'])
            need(all(v is not None for v in floors) and [pair(x) for x in floors] == cert['original_kappa'], 'original_32_floors')
            derived = {}
            for col in entries:
                if col['kind'] == 'slack':
                    m = int(col['id'].split(':')[1])
                    need(0 <= m < 4 and col['id'] == f'slack:{m}' and col['counts'] is None
                         and rat(col['cost']) == rat(col['upper_cost']) == 0
                         and list(map(rat, col['quality'])) == [F(-int(j == m)) for j in range(4)], 'negative_slack_column')
                    continue
                need(col['kind'] == 'policy', 'policy_column_type')
                counts = col['counts']
                if col['id'] == 'baseline':
                    need(counts == routes[c]['baseline_counts'], 'original_baseline_count_table')
                u = occupancy(counts)
                need(col['id'] == 'baseline' or col['id'] == 'policy:' + ''.join(f'{x:02d}' for row in counts for x in row), 'count_column_identity')
                alias_counts(counts, routes[c]['keys'][domain])
                check_local(mapping, u, c, False)
                quality, costs = measures(mapping, exp_rows, u, c)
                need([pair(x) for x in quality] == col['quality'] and pair(costs[0]) == col['cost']
                     and pair(costs[1]) == col['upper_cost'], 'column_saved_measures')
                derived[col['id']] = (u, quality, costs)
                policy_count += 1
            basis, weights = cert['basis'], list(map(rat, cert['basis_values']))
            need(len(basis) == len(weights) == 5 and all(w >= 0 for w in weights), 'five_row_nonnegative_basis')
            need(all(v['id'] in columns and columns[v['id']] == v for v in basis), 'basis_catalog_full_match')
            selected = [(v, w) for v, w in zip(basis, weights) if v['kind'] == 'policy' and w > 0]
            need(1 <= len(selected) <= 5 and sum((w for _, w in selected), F()) == 1, 'policy_probability_mass')
            denominator = math.lcm(*(w.denominator for _, w in selected))
            need(1 <= denominator <= 65536, 'actual_sampling_denominator')
            integer_weights = [w.numerator*(denominator//w.denominator) for _, w in selected]
            need(all(w > 0 for w in integer_weights) and sum(integer_weights) == denominator, 'exact_integer_mixture')
            mixed = [sum((w*derived[v['id']][0][i] for v, w in selected), F()) for i in range(45)]
            need([pair(x) for x in mixed] == cert['primal_occupancy'], 'complete_saved_mixture')
            check_local(mapping, mixed, c, True)
            quality, costs = measures(mapping, exp_rows, mixed, c)
            need([pair(x) for x in quality] == cert['quality'] and [pair(x) for x in costs] == cert['cost_interval_same_primal']
                 and costs[0] == rat(cert['full_dual_value']), 'mixed_cost_quality_and_cminus_equality')
            slack = [sum((w*rat(v['quality'][m]) for v, w in zip(basis, weights) if v['kind'] == 'slack'), F()) for m in range(4)]
            need(all(quality[m] >= floors[m] and quality[m]+slack[m] == floors[m] for m in range(4)), 'all_four_conditional_floors')
            posteriors = []
            for n in range(9):
                reach = sum(mixed[5*n:5*n+5], F())
                alpha = [w*sum(derived[v['id']][0][5*n:5*n+5], F())/reach for v, w in selected]
                behavioral = [mixed[5*n+a]/reach for a in range(5)]
                need(sum(alpha, F()) == 1 and all(sum((alpha[j]*F(v['counts'][n][a], 16) for j, (v, _) in enumerate(selected)), F()) == behavioral[a] for a in range(5)), 'posterior_behaviorization')
                posteriors.append({'node': n, 'posterior_column_weights': [pair(x) for x in alpha],
                                   'behavioral_action_probabilities': [pair(x) for x in behavioral]})
            for n in range(9):
                for j in range(n):
                    if routes[c]['keys'][domain][j] == routes[c]['keys'][domain][n]:
                        need(posteriors[j]['posterior_column_weights'] == posteriors[n]['posterior_column_weights']
                             and posteriors[j]['behavioral_action_probabilities'] == posteriors[n]['behavioral_action_probabilities'], 'posterior_same_public_feature_alias')
            root = routes[c]['root']
            plan['domains'][domain][root] = {'observations': routes[c]['keys'][domain],
                'denominator': str(denominator), 'integer_weights': list(map(str, integer_weights)),
                'columns': [{'id': v['id'], 'counts': v['counts']} for v, _ in selected]}
            members = [{'column_id': v['id'], 'weight': pair(w),
                        'individual_quality_minus_original_floor': [pair(derived[v['id']][1][m]-floors[m]) for m in range(4)]} for v, w in selected]
            audit.append({'domain': domain, 'context_for_audit_only': c, 'root_public_key': root, 'tree': routes[c]['tree'],
                'all_catalog_policy_columns': len(derived), 'support': len(selected), 'denominator': str(denominator),
                'integer_weights': list(map(str, integer_weights)), 'members': members, 'original_kappa': [pair(x) for x in floors],
                'quality': [pair(x) for x in quality], 'quality_slack': [pair(quality[m]-floors[m]) for m in range(4)],
                'cost_interval': [pair(x) for x in costs], 'posterior_behaviorization': posteriors,
                'sampling_width': (denominator-1).bit_length(),
                'uncapped_expected_trials_under_iid_bits': pair(F(1 << (denominator-1).bit_length(), denominator)) if denominator > 1 else ['0','1'],
                'unknown_probability_under_iid_bits_at_32': pair(F((1 << (denominator-1).bit_length())-denominator, 1 << (denominator-1).bit_length())**32) if denominator > 1 else ['0','1']})
            for j in range(2):
                global_cost[domain][j] += costs[j]/8
    need(policy_count == 69, 'all_69_saved_policy_columns')
    for domain, costs in global_cost.items():
        need([pair(x) for x in costs] == result['global_cost_bounds'][domain]['cost_interval'], 'global_eighth_once')
        need(parsed['ce_translation']['domains'][domain]['cost_interval'] == [pair(x) for x in costs], 'existing_four_log_binding_only')
    baseline = parsed['baseline_interval']
    old_ce = [F(integer(baseline['ce_interval'][side]['numerator']), integer(baseline['ce_interval'][side]['denominator'])) for side in ('lower', 'upper')]
    need(baseline['eta_exact'] == {'numerator':'1','denominator':'1'}
         and F(integer(baseline['center']['numerator']), integer(baseline['center']['denominator'])) == F(2662452046, 1 << 32), 'original_incumbent_CE_contract')
    saved_gates = {}
    for domain in mappings:
        ce = list(map(rat, parsed['ce_translation']['domains'][domain]['CE_interval']))
        gap = ce[0]-old_ce[1]
        saved_gates[domain] = {'new_law_lower_minus_incumbent_upper': pair(gap),
                               'strict_saved_CE_gate': gap > F(1, 1 << 32),
                               'live_forward_or_sampler_validated': False}
    plan['controller_id'] = sha(canonical(plan))
    return plan, {'roots': audit, 'policy_columns_verified': policy_count,
                  'global_cost_intervals': {d: [pair(x) for x in values] for d, values in global_cost.items()},
                  'saved_CE_translation_not_recomputed': parsed['ce_translation']['domains'],
                  'saved_law_CE_gates_not_live_adoption': saved_gates}


def compile_dyadic64(spec, raw, original, old_audit):
    """Recompute two endpoint laws; every root-dependent error rate is their mixture."""
    declared = parse(raw['dyadic_plan'])
    need(declared['schema'] == 'hepta.p50.u64-safe-column.proposed.v1'
         and declared['fixed_seed_word_bits'] == 64 and declared['root_prior'] == ['1', '8']
         and declared['new_exp_log_LP_DP_model_sampling_calls'] == 0
         and declared['deployment_cost'] is None and declared['general_g_claim'] is False
         and declared['shared_NN_realization_claim'] is False, 'declared_dyadic_scope')
    declared_rows = {(x['domain'], x['context_for_audit_only']): x for x in declared['root_rows']}
    need(set(declared_rows) == {(d, c) for d in ('public_history', 'actor_feature') for c in range(8)}, 'fixed_16_dyadic_roots')
    mappings = {d: parse(raw[k]) for d, k in (('public_history', 'public_mapping'), ('actor_feature', 'feature_mapping'))}
    exp_rows = {x['reward_q32_raw']: x for x in parse(raw['exp_cache'])['rows']}
    translation = parse(raw['ce_translation'])['domains']
    baseline = parse(raw['baseline_interval'])
    old_upper = F(integer(baseline['ce_interval']['upper']['numerator']),
                  integer(baseline['ce_interval']['upper']['denominator']))
    plan = original
    original_id = plan.pop('controller_id')
    plan['schema'] = 'hepta.fixed677d.p50.dyadic64-controller.v1'
    plan['original_exact_mixture_controller_id_under_same_input_binding'] = original_id
    plan['entropy_contract'] = declared['random_source']
    plan.pop('bounded_adapter_UNKNOWN_is_not_in_certified_law')
    plan.pop('conditioning_global_cohort_on_sampler_success_changes_prior')
    plan['preaction_reported_error_selects_A'] = True
    plan['global_prior_is_not_conditioned_on_source_success'] = True
    plan['source_word_bits'] = 64
    plan['new_real_entropy_or_model_calls'] = 0
    plan['runtime_source_cost_and_live_completion_verified'] = False
    plan['additional_utility_fee_sufficient_bound'] = ['1', '32']
    plan['fee_bound_is_a_required_deployment_assumption_not_a_measurement'] = True
    scenarios = ('successful_uniform_word', 'arbitrary_preaction_reported_errors')
    totals = {d: {s: [F(), F()] for s in scenarios} for d in mappings}
    deltas = {d: {s: F() for s in scenarios} for d in mappings}
    records = []
    for a in old_audit['roots']:
        d, c, key = a['domain'], a['context_for_audit_only'], a['root_public_key']
        row, expected = plan['domains'][d][key], declared_rows[d, c]
        columns, members = row['columns'], a['members']
        need(len(columns) == len(members) in (1, 2) and expected['root_public_key'] == key, 'dyadic_support_and_public_root')
        need(expected['column_A'] == columns[0]['id']
             and expected['column_B'] == (columns[1]['id'] if len(columns) == 2 else None), 'frozen_column_order')
        floors = list(map(rat, a['original_kappa']))
        parts = [occupancy(x['counts']) for x in columns]
        derived = [measures(mappings[d], exp_rows, u, c) for u in parts]
        pstar = rat(members[0]['weight'])
        if len(columns) == 2:
            qa, qb = derived[0][0], derived[1][0]
            low, high = F(), F(1)
            for m in range(4):
                slope, rhs = qa[m]-qb[m], floors[m]-qb[m]
                if slope > 0:
                    low = max(low, rhs/slope)
                elif slope < 0:
                    high = min(high, rhs/slope)
                else:
                    need(rhs <= 0, 'constant_floor_feasible')
            need(low == pstar and high == 1, 'entire_four_floor_feasible_segment')
            threshold = ((1 << 64)*pstar.numerator+pstar.denominator-1)//pstar.denominator
            need(0 < threshold < 1 << 64, 'nontrivial_u64_threshold')
            probability = F(threshold, 1 << 64)
            need(pstar <= probability < pstar+F(1, 1 << 64), 'upward_round_probability')
            need(derived[0][1][0] > derived[1][1][1], 'true_cost_monotone_toward_A')
            delta_slope = derived[0][1][1]-derived[1][1][0]
            row['threshold_u32'] = [threshold >> 32, threshold & 0xffffffff]
            need(row['threshold_u32'] == [expected['threshold_hi_u32'], expected['threshold_lo_u32']]
                 and str(threshold) == expected['threshold_unsigned_decimal']
                 and str(threshold-(1 << 63)) == expected['signed_biased_order_threshold_i64'], 'frozen_threshold_encodings')
        else:
            need(pstar == 1 and expected['draw_seed_word'] is False, 'deterministic_root')
            probability, delta_slope = F(1), F()
            row['threshold_u32'] = None
            need(expected['threshold_unsigned_decimal'] is None, 'no_u64_overflow_sentinel')
        need(pair(probability) == expected['probability_A_on_success']
             and expected['probability_A_on_error'] == ['1', '1'], 'frozen_probability_endpoints')
        row['original_exact_denominator'] = row.pop('denominator')
        row['original_exact_integer_weights'] = row.pop('integer_weights')
        row['success_probability_A'] = pair(probability)
        row['error_probability_A'] = ['1', '1']
        row['source_call_cap'] = int(len(columns) == 2)
        root_record = {'domain': d, 'context_for_audit_only': c, 'root_public_key': key,
                       'original_kappa': a['original_kappa'], 'original_exact_probability_A': pair(pstar),
                       'success_probability_A': pair(probability), 'error_probability_A': ['1', '1'],
                       'threshold_u32': row['threshold_u32'], 'source_cost_actual': None, 'laws': {}}
        for scenario, pa, field in ((scenarios[0], probability, 'cost_on_success'), (scenarios[1], F(1), 'cost_on_error')):
            weights = [pa, 1-pa] if len(columns) == 2 else [F(1)]
            mixed = [sum((w*u[i] for w, u in zip(weights, parts)), F()) for i in range(45)]
            check_local(mappings[d], mixed, c, True)
            quality, costs = measures(mappings[d], exp_rows, mixed, c)
            need([pair(x) for x in costs] == expected[field], 'frozen_endpoint_cost_interval')
            original_rows = expected['original_rows']
            need(len(original_rows) == 4 and all(x['modality'] == m and x['original_kappa'] == a['original_kappa'][m]
                 and x['all_error_probabilities_safe'] is True for m, x in enumerate(original_rows)), 'original_floor_row_identity')
            qfield = 'U64_success_mean' if scenario == scenarios[0] else 'reported_error_mean'
            need(all(pair(quality[m]) == original_rows[m][qfield] and quality[m] >= floors[m] for m in range(4)), 'all_four_actual_endpoint_floors')
            leaf_law = [rat(x['chance'])*mixed[x['variable']-45*c] for x in mappings[d]['leaves'][73*c:73*(c+1)]]
            need(len(leaf_law) == 73 and sum(leaf_law, F()) == 1 and all(x > 0 for x in leaf_law), 'full_73_leaf_law')
            posterior = []
            for n in range(9):
                reach = sum(mixed[5*n:5*n+5], F())
                alpha = [w*sum(u[5*n:5*n+5], F())/reach for w, u in zip(weights, parts)]
                behavioral = [mixed[5*n+j]/reach for j in range(5)]
                need(sum(alpha, F()) == 1 and all(sum((alpha[j]*F(col['counts'][n][action], 16)
                     for j, col in enumerate(columns)), F()) == behavioral[action] for action in range(5)), 'dyadic_posterior_behaviorization')
                posterior.append({'node': n, 'posterior_column_weights': [pair(x) for x in alpha],
                                  'behavioral_action_probabilities': [pair(x) for x in behavioral]})
            for n in range(9):
                for j in range(n):
                    if row['observations'][j] == row['observations'][n]:
                        need(posterior[j]['posterior_column_weights'] == posterior[n]['posterior_column_weights']
                             and posterior[j]['behavioral_action_probabilities'] == posterior[n]['behavioral_action_probabilities'], 'dyadic_alias_preserved')
            root_record['laws'][scenario] = {'occupancy': [pair(x) for x in mixed],
                'leaf_probabilities_in_original_order': [pair(x) for x in leaf_law],
                'quality': [pair(x) for x in quality], 'quality_slack': [pair(quality[m]-floors[m]) for m in range(4)],
                'cost_interval': [pair(x) for x in costs], 'posterior_behaviorization': posterior,
                'mass': ['1', '1'], 'original_context_prior': ['1', '8']}
            for j in range(2):
                totals[d][scenario][j] += costs[j]/8
            delta = (pa-pstar)*delta_slope
            need(delta >= 0, 'nonnegative_cost_increase_bound')
            deltas[d][scenario] += delta/8
            if scenario == scenarios[1]:
                need(pair(delta) == expected['worst_true_cost_increase_vs_saved_mixture'], 'frozen_all_error_delta')
        records.append(root_record)
    net = {}
    for d in mappings:
        reference_lower = rat(old_audit['global_cost_intervals'][d][0])
        ce_lower = rat(translation[d]['CE_interval'][0])
        need(reference_lower > 0, 'positive_original_cost_lower')
        net[d] = {}
        for scenario in scenarios:
            delta = deltas[d][scenario]
            loss = delta/reference_lower
            new_lower, gain = ce_lower-loss, ce_lower-loss-old_upper
            expected = declared['net_bounds_from_existing_CE_translation'][d][scenario]
            computed = {'true_cost_increase_bound': delta, 'CE_loss_bound_delta_over_L': loss,
                        'new_CE_lower': new_lower, 'gain_lower_vs_saved_old_upper': gain,
                        'strict_additional_fee_ceiling_after_Q32': gain-F(1, 1 << 32),
                        'strict_additional_fee_ceiling_with_requantization': gain-F(1, 1 << 31)}
            need(all(pair(v) == expected[k] for k, v in computed.items()), 'frozen_pure_rational_CE_bounds')
            need(gain-F(1, 32)-F(1, 1 << 32) > F(1, 1 << 32), 'declared_fee_one_over_32_sufficient')
            net[d][scenario] = {k: pair(v) for k, v in computed.items()}
            net[d][scenario].update(global_cost_interval=[pair(x) for x in totals[d][scenario]],
                strict_saved_CE_bound=True, additional_fee_pathwise_assumption=['1', '32'],
                actual_fee=None, actual_new_sampler_or_model_verified=False)
    need(len(records) == 16 and sum(len(row['columns']) for rows in plan['domains'].values() for row in rows.values()) == 22, 'six_nontrivial_and_ten_single_roots')
    plan['controller_id'] = sha(canonical(plan))
    return plan, {'schema': 'hepta.fixed677d.p50.dyadic64.audit.v1',
        'roots': records, 'original_exact_mixture_evidence': old_audit,
        'net_CE_bounds_no_new_log': net, 'root_prior_preserved_for_every_error_rate': ['1', '8'],
        'random_source_contract': declared['random_source'],
        'whole_preaction_outcome_preserves_later_action_and_physical_kernels_required': True,
        'independent_node_redraw_implemented': False, 'column_is_persistent': True,
        'all_error_rate_family_proof': 'Each root law is (1-epsilon)*success_law+epsilon*A_law for epsilon in [0,1]. Both complete laws satisfy all original floors. True cost is monotone toward A under the checked disjoint endpoint inequality.',
        'seed_conditional_floors_claimed': False, 'source_error_cost_actual': None,
        'same_fixed_677d_only': True, 'new_checkpoint_bound_transfer_claimed': False,
        'general_recursive_NDU_or_shared_NN_realization_claimed': False}


def synthetic_checks(plan):
    """Deterministic complete interval boundaries; no random source is sampled."""
    original = canonical(plan)
    cases, negatives, word_cases, fallback_cases, signed_cases = [], [], [], [], []

    def fails(label, function, error):
        try:
            function()
        except error:
            negatives.append(label)
            return
        raise ValueError('missing_expected_rejection:' + label)

    for domain_id, domain in enumerate(('public_history', 'actor_feature')):
        controller = EpisodeController(plan, domain)
        for root_i, (root_key, row) in enumerate(plan['domains'][domain].items()):
            threshold = None if row['threshold_u32'] is None else (row['threshold_u32'][0] << 32) + row['threshold_u32'][1]
            if threshold is not None:
                need(0 < threshold < 1 << 64, 'complete_two_unsigned_intervals')
                points = sorted({0, threshold-1, threshold, min(threshold+1, (1 << 64)-1),
                                 (1 << 63)-1, 1 << 63, (1 << 64)-1})
                for value in points:
                    expected = 0 if value < threshold else 1
                    state = controller.begin(root_key, 0, value >> 32, value & 0xffffffff)
                    signed = value if value < 1 << 63 else value-(1 << 64)
                    alternative = controller.begin_signed(root_key, 0, signed)
                    need(state == alternative and state['column'] == expected
                         and state['preaction_source_outcome'] == 'SUCCESS', 'u32_signed_same_64_bit_pattern')
                    word_cases.append([domain_id, root_i, str(value), str(signed), expected])
                need(F(threshold, 1 << 64) == rat(row['success_probability_A']), 'all_word_partition_cardinality')
            else:
                state = controller.begin(root_key, 3, -1, -1)
                need(state['column'] == 0 and state['preaction_source_call_cap'] == 0
                     and state['preaction_source_outcome'] == 'NOT_REQUIRED', 'single_column_no_source_request')
            for status, hi, lo in ((1, 0, 0), (2, 0, 0), (3, 0, 0),
                                   (0, -1, 0), (0, 0, -1), (0, 1 << 32, 0),
                                   (0, 0, 1 << 32), (0, True, 0), (False, 0, 0),
                                   (-1, 0, 0), (4, 0, 0), (None, 0, 0), (0, '0', 0)):
                state = controller.begin(root_key, status, hi, lo)
                need(state['column'] == 0 and state['column_id'] == row['columns'][0]['id']
                     and state['stage'] == 0, 'every_preaction_error_selects_complete_A')
                fallback_cases.append([domain_id, root_i, str(status), str(hi), str(lo), state['preaction_source_outcome']])
            for invalid in (-(1 << 63)-1, 1 << 63, True, '0'):
                state = controller.begin_signed(root_key, 0, invalid)
                need(state['column'] == 0, 'invalid_signed_word_selects_A')
                signed_cases.append([domain_id, root_i, str(invalid), state['preaction_source_outcome']])
            for col_i, col in enumerate(row['columns']):
                value = 0 if col_i == 0 else threshold
                seed = controller.begin(root_key, 0, value >> 32, value & 0xffffffff)
                need(seed['column'] == col_i and seed['column_id'] == col['id'], 'fixed_episode_column')
                for n, counts in enumerate(col['counts']):
                    if n == 0:
                        before = seed
                    else:
                        first_a = (n-1)//2
                        first_ticket = sum(col['counts'][0][:first_a])
                        chosen, before = controller.act(seed, row['observations'][0], first_ticket)
                        need(chosen == first_a and before['column_id'] == col['id'], 'persistent_root_choice')
                    cumulative = 0
                    for action, count in enumerate(counts):
                        for ticket in sorted({cumulative, cumulative+count-1}):
                            frozen = canonical(before)
                            got, after = controller.act(before, row['observations'][n], ticket)
                            need(got == action and after['column_id'] == col['id'] and canonical(before) == frozen, 'finite_event_result')
                            need(after['stage'] == (2 if n > 0 or action == 4 else 1), 'H2_terminal_state')
                            cases.append([domain_id, root_i, col_i, n, action, ticket])
                        cumulative += count
            state = controller.begin(root_key, 0, 0, 0)
            fails('wrong_observation', lambda: controller.act(state, '', 0), Unknown)
            for bad_ticket in (-1, 16, True):
                fails('invalid_action_ticket', lambda: controller.act(state, row['observations'][0], bad_ticket), ValueError)
            tampered = dict(state)
            tampered['plan'] = '0'*64
            fails('wrong_plan_state', lambda: controller.act(tampered, row['observations'][0], 0), ValueError)
            stop_ticket = sum(row['columns'][state['column']]['counts'][0][:4])
            _, terminal = controller.act(state, row['observations'][0], stop_ticket)
            fails('terminal_reuse', lambda: controller.act(terminal, row['observations'][0], 0), ValueError)
        fails('unknown_root_is_not_fallback', lambda: controller.begin('', 1, 0, 0), Unknown)
    altered = parse(original)
    altered['source_word_bits'] = 63
    fails('plan_identity_tamper', lambda: EpisodeController(altered, 'public_history'), ValueError)
    need(canonical(plan) == original and len(cases) <= 2500 and len(word_cases) <= 128
         and len(fallback_cases) <= 256 and len(signed_cases) == 64 and len(negatives) <= 128, 'immutable_plan_and_bounded_event_counts')
    return {'schema': 'hepta.p50.dyadic64.synthetic.v1', 'random_trials': 0,
            'model_or_decoder_calls': 0, 'boundary_events': cases,
            'negative_cases': negatives, 'word_boundary_cases': word_cases,
            'reported_error_or_malformed_fallback_cases': fallback_cases,
            'malformed_signed_word_fallback_cases': signed_cases,
            'uniformity_or_live_cost_validated': False,
            'all_2pow64_words_covered_by_ordered_interval_proof_not_enumeration': True}


def main():
    global START
    started_cpu = time.process_time()
    START = time.monotonic()
    started_wall = START
    def tighten(kind, soft, hard):
        old_soft, old_hard = resource.getrlimit(kind)
        h = hard if old_hard == resource.RLIM_INFINITY else min(hard, old_hard)
        s = min(soft, h) if old_soft == resource.RLIM_INFINITY else min(soft, h, old_soft)
        resource.setrlimit(kind, (s, h))
    tighten(resource.RLIMIT_AS, 256 << 20, 256 << 20)
    tighten(resource.RLIMIT_CPU, 60, 61)
    tighten(resource.RLIMIT_FSIZE, 4 << 20, 4 << 20)
    tighten(resource.RLIMIT_NOFILE, 32, 32)
    tighten(resource.RLIMIT_CORE, 0, 0)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    os.setpriority(os.PRIO_PROCESS, 0, max(15, os.getpriority(os.PRIO_PROCESS, 0)))
    signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(Unknown('alarm_110_seconds')))
    signal.alarm(110)
    need(sys.version_info[:3] == (3, 12, 16) and len(sys.argv) == 4, 'frozen_interpreter_argv')
    path = Path(__file__).resolve()
    source, input_raw = path.read_bytes(), (path.parent/'INPUT.json').read_bytes()
    need(len(source) <= CAPS['source.original.py'] and len(input_raw) <= CAPS['input.original.json']
         and sha(source) == sys.argv[1] and sha(input_raw) == sys.argv[2], 'source_input_identity')
    spec = parse(input_raw)
    need(spec['schema'] == 'hepta.fixed677d.p50.dyadic64-preparation.v1'
         and spec['output_path'] == sys.argv[3], 'frozen_request')
    output = Path(sys.argv[3])
    need(output.parent.resolve() == path.parent and not output.exists(), 'create_only_output')
    output.mkdir(mode=0o700)
    written = {}

    def save(name, data):
        if name not in CAPS or name in written or len(data) > CAPS[name] or sum(x['bytes'] for x in written.values()) + len(data) > 4 << 20:
            raise Unknown('output_cap')
        dest = output/name
        with dest.open('xb') as f:
            if f.write(data) != len(data):
                raise Unknown('short_output_write')
        if dest.read_bytes() != data:
            raise Unknown('output_readback')
        written[name] = identity(data)

    save('source.original.py', source)
    save('input.original.json', input_raw)
    status, reason, completed = 'UNKNOWN', None, False
    try:
        need(set(spec['files']) == {'archive', 'baseline_interval', 'catalog', 'ce_translation', 'certificates', 'exp_cache',
             'feature_mapping', 'feature_report', 'p50_manifest', 'p50_result', 'public_mapping', 'dyadic_plan'}, 'fixed_twelve_input_roles')
        raw = {name: read_pinned(pin) for name, pin in spec['files'].items()}
        need(sum(map(len, raw.values())) <= 8 << 20, 'bounded_input_total')
        original_plan, original_audit = verify_and_compile(spec, raw, sha(source))
        plan, audit = compile_dyadic64(spec, raw, original_plan, original_audit)
        synthetic = synthetic_checks(plan)
        for name, pin in spec['files'].items():
            need(read_pinned(pin) == raw[name], 'whole_run_input_unchanged')
        need(path.read_bytes() == source and (path.parent/'INPUT.json').read_bytes() == input_raw, 'whole_run_source_and_request_unchanged')
        audit.update(schema='hepta.fixed677d.p50.dyadic64.audit.v1', status='VERIFIED_DYADIC64_SAVED_LAWS',
                     checks=COUNTS, new_DP_LP_exp_log_model_codec_calls=0, new_random_trials=0,
                     old_scientific_sources_imported=False, inputs_byte_equal_after=True,
                     deployment=False, seed_conditional_quality_floors_claimed=False,
                     original_P50_costs_reused_not_resolved=True)
        encoded = {'CONTROLLER.json': canonical(plan), 'AUDIT.json': canonical(audit), 'SYNTHETIC.json': canonical(synthetic)}
        need(all(len(v) <= CAPS[k] for k, v in encoded.items()), 'success_outputs_fit')
        for name, data in encoded.items():
            save(name, data)
        status, completed = 'VERIFIED_DYADIC64_SAVED_LAWS', True
    except (Unknown, MemoryError, OSError) as error:
        status, reason = 'UNKNOWN', type(error).__name__ + ':' + str(error)[:512]
    except (ValueError, KeyError, TypeError, IndexError, OverflowError, ZeroDivisionError, zipfile.BadZipFile, lzma.LZMAError) as error:
        status, reason = 'INVALID_INPUT_OR_CERTIFICATE', type(error).__name__ + ':' + str(error)[:512]
    START = None
    try:
        receipt = {'schema': 'hepta.p50.dyadic64.receipt.v1', 'status': status, 'reason': reason,
                   'complete_verification_before_receipt': completed, 'source': identity(source), 'input': identity(input_raw),
                   'checks': COUNTS, 'cpu_seconds_before_publication': time.process_time()-started_cpu,
                   'wall_seconds_before_publication': time.monotonic()-started_wall,
                   'CPU_soft_hard_seconds': list(resource.getrlimit(resource.RLIMIT_CPU)),
                   'AS_soft_hard_bytes': list(resource.getrlimit(resource.RLIMIT_AS)), 'alarm_seconds': 110,
                   'single_process': True, 'cgroup_limit_claimed': False, 'prefix_is_not_complete': True,
                   'new_DP_LP_exp_log_model_codec_calls': 0, 'RNG_or_entropy_source_calls': 0}
        save('RECEIPT.json', canonical(receipt))
        need({p.name for p in output.iterdir()} == set(written), 'output_namespace')
        manifest = {'schema': 'hepta.p50.dyadic64.artifacts.v1', 'status': status, 'complete': completed,
                    'manifest_excludes_itself': True, 'files': [{'name': k, **v} for k, v in sorted(written.items())]}
        save('ARTIFACT_MANIFEST.json', canonical(manifest))
    except (Unknown, MemoryError, OSError, ValueError):
        print(json.dumps({'status': 'UNKNOWN_PUBLICATION_PREFIX', 'completed': False}))
        return 2
    print(json.dumps({'status': status, 'completed': completed, 'files': len(written), 'checks': COUNTS}, sort_keys=True))
    return 0 if completed else 2


if __name__ == '__main__':
    raise SystemExit(main())
