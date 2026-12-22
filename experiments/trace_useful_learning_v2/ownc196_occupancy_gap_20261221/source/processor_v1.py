"""Frozen saved-policy occupancy/masked-gap algebra. No Actor, fit, flow, or DP."""
from pathlib import Path
from fractions import Fraction as F
import collections
import gzip
import hashlib
import io
import json
import math
import os
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile

EVENT = 'hepta.ownc196.occupancy-masked-gap.d01ae8c518bc.v1'
ARCHIVE = Path('/home/qian-qi/wsp0b80-ownc-head196-completed-archive-20261221/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip')
ARCHIVE_PIN = {'bytes': 152472944, 'sha256': '0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641'}
INDEX_PIN = {'bytes': 15339331, 'sha256': '05eda96ab841a8122705347b10f42952ea0f4cb1562a835b0747fd1a56e1d553'}
MANIFEST_PIN = {'bytes': 2220166, 'sha256': '9befdfc51df8ad9ddd74362041a842a6cb052589bd3742e742c4511d29da1368'}
PRIOR = Path('/home/qian-qi/ownc196-regret-audit-d01ae8c518bc-v1')
REFERENCE_PINS = {
    'RESULT.json': {'bytes': 2493, 'sha256': '02bf586f5be4e9d6b1181dd893675236d1fdb6758331ed9a17b564bbe3c36e86'},
    'PER_WORLD_ARM_EXACT.json.gz': {'bytes': 340442, 'sha256': '1d68067db24085ef37f117f6e9baac2bb7aad58d8d121a990e88f59a89aacafd'},
    'E6_BASELINE_CHANNELS_EXACT.json.gz': {'bytes': 51452, 'sha256': '3a14f0b11fc64c3441d7dc522fe4c6a0a496f86e0fcd30813e1dd8ff04272aef'},
}
PROTOCOL = Path('/home/qian-qi/ownc196_regret_occupancy_gap_PROTOCOL_d01ae8c518bc_v1.json')
INPUT_SCOPE = Path('/home/qian-qi/ownc196_regret_occupancy_gap_INPUT_SCOPE_d01ae8c518bc_v1.json')
OUT = Path('/home/qian-qi/ownc196-regret-occupancy-gap-d01ae8c518bc-v1')
ARMS = ('direct_q147', 'direct_belief49', 'direct_joint196', 'pgd20', 'pgd100', 'pgd500', 'pgd2000')
CHANNELS = ('terminal', 'continuation', 'total')
TRANSITIONS = ('T_to_T', 'T_to_C', 'C_to_T', 'C_to_C')
TERM = (0, 4, 5)
METRICS = ('delta', 'e6_anchor_occupancy', 'e6_anchor_masked_gap', 'symmetric_occupancy', 'symmetric_masked_gap', 'interaction')
GROUPS = (
    ('all', None, None, 305),
    ('development177', 'group', 'development177', 177),
    ('previous_validation64', 'group', 'previous_validation64', 64),
    ('new_confirmation64', 'group', 'new_confirmation64', 64),
    ('old', 'split', 'old', 1),
    ('train', 'split', 'train', 16),
    ('validation', 'split', 'validation', 16),
    ('iid', 'split', 'iid', 136),
    ('ood', 'split', 'ood', 136),
)
CPU_SOFT, CPU_HARD, WALL, AS_BYTES = 240, 270, 360, 512 * 1024**2
OUTPUT_CAP, FILE_CAP, ASSET_CAP, DECOMPRESSED_CAP = 64 * 1024**2, 16 * 1024**2, 8 * 1024**2, 16 * 1024**2
SCOPE = ('305 previously exposed worlds; fixed normalized learned legacy law; exact saved-policy algebra. '
         'E6-anchor and symmetric allocations differ, neither is causal, an intervention, a new policy, '
         'a new evaluation law, CVaR, NDU, or a new learning claim.')


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def identity(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def read_regular(path, expected=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, 'regular single-link input')
        need(before.st_size <= ASSET_CAP, 'external input byte cap')
        data = stream.read(ASSET_CAP + 1)
        need(len(data) == before.st_size and identity(os.fstat(stream.fileno())) == identity(before), 'stable external read')
    observed = pin(data)
    if expected is not None:
        need(observed == expected, 'pinned external identity: ' + str(path))
    return data, observed


def decode(data):
    if data[:2] == b'\x1f\x8b':
        with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
            raw = stream.read(DECOMPRESSED_CAP + 1)
        need(len(raw) <= DECOMPRESSED_CAP, 'decompressed input byte cap')
    else:
        raw = data
    return json.loads(raw)


def bounded(value):
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length()) <= 1000000, 'fraction bit bound')
    return value


def encode(value):
    if isinstance(value, F):
        value = bounded(value)
        display = float(value)
        need(math.isfinite(display), 'finite display')
        return {'exact': str(value), 'display': display}
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(item) for item in value]
    return value


def json_bytes(value):
    return (json.dumps(encode(value), ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def zeros():
    return {key: F(0) for key in METRICS}


def components(d0, d1, h0, h1):
    dd, dh = d0 - d1, h0 - h1
    result = {
        'delta': d0 * h0 - d1 * h1,
        'e6_anchor_occupancy': dd * h0,
        'e6_anchor_masked_gap': d1 * dh,
        'symmetric_occupancy': dd * (h0 + h1) / 2,
        'symmetric_masked_gap': (d0 + d1) * dh / 2,
        'interaction': dd * dh,
    }
    check_components(result)
    return result


def check_components(values):
    need(values['e6_anchor_occupancy'] + values['e6_anchor_masked_gap'] == values['delta'], 'E6-anchor exact sum')
    need(values['symmetric_occupancy'] + values['symmetric_masked_gap'] == values['delta'], 'symmetric exact sum')
    need(values['e6_anchor_occupancy'] - values['symmetric_occupancy'] == values['interaction'] / 2, 'occupancy allocation shift')
    need(values['symmetric_masked_gap'] - values['e6_anchor_masked_gap'] == values['interaction'] / 2, 'gap allocation shift')


def main():
    start, cpu = time.monotonic(), time.process_time()
    result = {
        'schema': 'hepta.saved-ownc-occupancy-masked-gap.v1',
        'event_id': EVENT, 'completed': False, 'scope': SCOPE,
        'new_Actor': 0, 'new_fit': 0, 'new_DP': 0, 'new_flow_evaluation': 0,
        'new_worlds': 0, 'new_policy_or_candidate': 0,
        'exact_fraction_postprocessing': True,
    }
    created = False
    total_output = 0
    output_manifest = {}
    counts = collections.Counter()
    verified = {}
    external_observations = {}
    try:
        resource.setrlimit(resource.RLIMIT_CPU, (CPU_SOFT, CPU_HARD))
        resource.setrlimit(resource.RLIMIT_AS, (AS_BYTES, AS_BYTES))
        resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_CAP, FILE_CAP))
        resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
        os.nice(15)
        allowed = sorted(os.sched_getaffinity(0))
        os.sched_setaffinity(0, {allowed[0]})
        signal.signal(signal.SIGALRM, lambda *_: (_ for _ in ()).throw(TimeoutError('wall budget')))
        signal.alarm(WALL)
        sys.set_int_max_str_digits(500000)

        source_data, source_pin = read_regular(Path(__file__))
        protocol_data, protocol_pin = read_regular(PROTOCOL)
        protocol = decode(protocol_data)
        scope_data, scope_pin = read_regular(INPUT_SCOPE)
        scope = decode(scope_data)
        need(protocol['event_id'] == scope['event_id'] == EVENT, 'frozen event identity')
        need(protocol['source_sha256'] == source_pin['sha256'], 'reviewed source identity')
        need(protocol['input_scope_sha256'] == scope_pin['sha256'], 'reviewed input scope identity')
        need(protocol['archive'] == scope['archive'] == {'path': str(ARCHIVE), **ARCHIVE_PIN}, 'protocol archive pin')
        need(protocol['reference_pins'] == scope['reference_pins'] == REFERENCE_PINS, 'protocol reference pins')
        need(protocol['output_directory'] == str(OUT), 'distinct output event')
        external_observations.update(source={'path': str(Path(__file__)), **source_pin},
                                     protocol={'path': str(PROTOCOL), **protocol_pin},
                                     input_scope={'path': str(INPUT_SCOPE), **scope_pin})
        need(not OUT.exists(), 'exclusive new output directory')
        OUT.mkdir(mode=0o700)
        created = True

        def save(name, data):
            nonlocal total_output
            need('/' not in name and name not in ('.', '..'), 'output basename')
            need(len(data) <= FILE_CAP and total_output + len(data) <= OUTPUT_CAP, 'output byte limits')
            total_output += len(data)
            with (OUT / name).open('xb') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            output_manifest[name] = pin(data)

        def jsave(name, value):
            raw = json_bytes(value)
            need(len(raw) <= OUTPUT_CAP, 'serialized output memory bound')
            save(name, gzip.compress(raw, mtime=0) if name.endswith('.gz') else raw)

        references = {}
        for name, expected in REFERENCE_PINS.items():
            data, observed = read_regular(PRIOR / name, expected)
            references[name] = decode(data)
            external_observations[name] = {'path': str(PRIOR / name), **observed}
        old_result = references['RESULT.json']
        need(old_result['completed'] and 'error' not in old_result and old_result['baseline_available'], 'sealed v1 success')
        need(old_result['archive_sha256'] == ARCHIVE_PIN['sha256'], 'sealed v1 archive')
        old_rows = references['PER_WORLD_ARM_EXACT.json.gz']
        base_rows = references['E6_BASELINE_CHANNELS_EXACT.json.gz']
        need(len(old_rows) == 2135 and len(base_rows) == 305, 'reference row counts')
        old_by_key = {(row['case'], row['arm']): row for row in old_rows}
        base_by_case = {row['case']: row for row in base_rows}
        need(len(old_by_key) == 2135 and len(base_by_case) == 305, 'unique reference axes')

        fd = os.open(ARCHIVE, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, 'rb') as stream:
            before = os.fstat(stream.fileno())
            need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, 'ordinary archive')
            need(before.st_size == ARCHIVE_PIN['bytes'], 'archive size')
            digest = hashlib.sha256()
            for data in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(data)
            need(digest.hexdigest() == ARCHIVE_PIN['sha256'], 'full archive SHA256')
            stream.seek(0)
            with zipfile.ZipFile(stream) as archive:
                index_data = archive.read('ARCHIVE_INDEX.json')
                need(pin(index_data) == INDEX_PIN, 'archive index pin')
                index = json.loads(index_data)
                need(index['schema'] == 'hepta.immutable-logical-file-cas-archive.v1', 'archive schema')
                logical, origins = index['logical_files'], index['source_paths']
                need(len(logical) == 41050 and len(index['assets']) == 20219, 'full fixed archive counts')
                members = archive.namelist()
                need(len(members) == len(set(members)), 'unique archive members')
                selected = {'v3/INPUT_MANIFEST.json'}
                need(logical['v3/INPUT_MANIFEST.json'] == MANIFEST_PIN, 'original manifest pin')

                def rd(key):
                    need(key in selected and key in logical, 'predeclared selected logical asset')
                    expected = logical[key]
                    need(0 <= expected['bytes'] <= ASSET_CAP, 'asset byte cap')
                    data = archive.read('assets/' + expected['sha256'])
                    need(pin(data) == expected, 'CAS asset hash and size: ' + key)
                    need(key not in verified, 'single read per selected asset')
                    verified[key] = {'logical_path': key, 'source_path': origins[key], **expected}
                    counts['asset_reads'] += 1
                    counts['asset_bytes_read'] += len(data)
                    return data

                def rj(key):
                    return decode(rd(key))

                manifest = rj('v3/INPUT_MANIFEST.json')
                cases = manifest['cases']
                need(len(cases) == 305 and len({c['output_name'] for c in cases}) == 305, 'fixed world roster')
                need(sum(c['states'] for c in cases) == 134211, 'fixed state roster')
                need({c['output_name'] for c in cases} == set(base_by_case), 'E6 complete world roster')
                need({(c['output_name'], arm) for c in cases for arm in ARMS} == set(old_by_key), 'candidate full Cartesian roster')
                regret_paths = set()
                for case in cases:
                    name = case['output_name']
                    need(name.replace('_', '').isalnum(), 'world identifier')
                    base = base_by_case[name]
                    need(base['states'] == case['states'] and base['group'] == case['group'] and base['split'] == case['split'], 'E6 metadata')
                    for role in ('world', 'teacher_optimal'):
                        key = 'v3/' + case[role]
                        need(logical[key] == manifest['inputs'][case[role]], 'original manifest asset binding')
                        selected.add(key)
                    for role in ('actions', 'pmf'):
                        key = base['input_logical_paths'][role]
                        need(key.startswith('evaluation_inputs/'), 'original E6 baseline namespace')
                        selected.add(key)
                    for arm in ARMS:
                        row = old_by_key[(name, arm)]
                        need(all(row[key] == case[key] for key in ('case_id', 'group', 'split', 'states')), 'reference metadata')
                        key = 'v3/evaluation/' + name + '/' + arm + '_C_REGRET.json.gz'
                        need(row['regret_logical_path'] == key, 'reference regret identity')
                        selected.add(key)
                        regret_paths.add(key)
                saved_regrets = {key for key in logical if key.startswith('v3/evaluation/') and key.endswith('_C_REGRET.json.gz')}
                need(regret_paths == saved_regrets and len(regret_paths) == 2135, 'all seven saved arms')
                need(len(selected) == 3356 and all(key in logical for key in selected), 'bounded selected input set')
                jsave('FROZEN_INPUTS.json.gz', {
                    'event_id': EVENT, 'archive': {'path': str(ARCHIVE), **ARCHIVE_PIN},
                    'index': INDEX_PIN, 'external_files': external_observations,
                    'logical_inputs': [{'logical_path': key, 'source_path': origins[key], **logical[key]} for key in sorted(selected)],
                    'scope': SCOPE,
                })

                rows = []
                for case in cases:
                    name, n = case['output_name'], case['states']
                    world = rj('v3/' + case['world'])
                    optimal = rj('v3/' + case['teacher_optimal'])
                    need(world['root'] == 0 and len(world['states']) == len(world['masks']) == len(optimal['values']) == len(optimal['q']) == len(optimal['gaps']) == n, 'state axes')
                    cv = list(map(F, optimal['values']))
                    cache = {}

                    def gap(i, action):
                        need(type(action) is int and 0 <= action < 6 and len(world['masks'][i]) == 6 and world['masks'][i][action], 'legal selected action')
                        key = (i, action)
                        if key not in cache:
                            q, g = optimal['q'][i][action], optimal['gaps'][i][action]
                            need(q is not None and g is not None, 'defined selected Q/gap')
                            value = F(g)
                            need(value >= 0 and value == cv[i] - F(q), 'stored selected gap identity')
                            cache[key] = value
                        return cache[key]

                    base_ref = base_by_case[name]
                    base_actions = rd(base_ref['input_logical_paths']['actions'])
                    base_pmf = rj(base_ref['input_logical_paths']['pmf'])
                    need(len(base_actions) == len(base_pmf['occupancy_exact']) == n, 'E6 action/occupancy axes')
                    d0s = list(map(F, base_pmf['occupancy_exact']))
                    g0s = [gap(i, action) for i, action in enumerate(base_actions)]
                    base_sums = {'terminal': F(0), 'continuation': F(0)}
                    for i, (action, d0, g0) in enumerate(zip(base_actions, d0s, g0s)):
                        need(d0 >= 0, 'nonnegative E6 occupancy')
                        base_sums['terminal' if action in TERM else 'continuation'] += d0 * g0
                        counts['baseline_state_terms'] += 1
                    base_sums['total'] = base_sums['terminal'] + base_sums['continuation']
                    need(cv[0] == F(base_ref['C_root']['exact']), 'same reference C root')
                    for channel in CHANNELS:
                        need(base_sums[channel] == F(base_ref['channels'][channel]['exact']), 'E6 sealed channel equality')
                    counts['baseline_worlds'] += 1

                    for arm in ARMS:
                        reference = old_by_key[(name, arm)]
                        path = reference['regret_logical_path']
                        regret = rj(path)
                        need(len(regret['terms']) == n, 'candidate complete state terms')
                        need(regret['summary']['scope'] == 'same normalized legacy own-C/learned graph only', 'saved semantic scope')
                        sums = {channel: zeros() for channel in CHANNELS}
                        candidate_sums = {'terminal': F(0), 'continuation': F(0)}
                        transitions = {label: {'states': 0, 'terminal': F(0), 'continuation': F(0), 'total': F(0)} for label in TRANSITIONS}
                        state_counts = collections.Counter()
                        for i, term in enumerate(regret['terms']):
                            need(term['state'] == i, 'candidate state axis')
                            a0, a1 = base_actions[i], term['action']
                            d0, d1 = d0s[i], F(term['occupancy'])
                            g0, g1 = g0s[i], gap(i, a1)
                            need(d1 >= 0 and F(term['gap']) == g1 and F(term['contribution']) == d1 * g1, 'saved candidate state identity')
                            terminal0, terminal1 = a0 in TERM, a1 in TERM
                            label = ('T' if terminal0 else 'C') + '_to_' + ('T' if terminal1 else 'C')
                            transitions[label]['states'] += 1
                            candidate_sums['terminal' if terminal1 else 'continuation'] += d1 * g1
                            state_counts['states'] += 1
                            state_counts['zero_occupancy_both'] += int(d0 == 0 and d1 == 0)
                            state_counts['occupancy_changed'] += int(d0 != d1)
                            state_counts['selected_action_changed'] += int(a0 != a1)
                            state_counts['selected_gap_changed'] += int(g0 != g1)
                            per_state = {}
                            for channel, take0, take1 in (
                                    ('terminal', terminal0, terminal1),
                                    ('continuation', not terminal0, not terminal1)):
                                h0, h1 = (g0 if take0 else F(0)), (g1 if take1 else F(0))
                                values = components(d0, d1, h0, h1)
                                per_state[channel] = values
                                for metric in METRICS:
                                    sums[channel][metric] += values[metric]
                                transitions[label][channel] += values['delta']
                                counts['masked_state_channel_identities'] += 1
                            total_values = {metric: per_state['terminal'][metric] + per_state['continuation'][metric] for metric in METRICS}
                            need(total_values['delta'] == d0 * g0 - d1 * g1, 'unmasked state partition')
                            check_components(total_values)
                            for metric in METRICS:
                                sums['total'][metric] += total_values[metric]
                            transitions[label]['total'] += total_values['delta']
                            counts['candidate_state_terms'] += 1
                        candidate_sums['total'] = candidate_sums['terminal'] + candidate_sums['continuation']
                        need(sum(value['states'] for value in transitions.values()) == n, 'transition category coverage')
                        for channel in CHANNELS:
                            check_components(sums[channel])
                            expected = F(reference['candidate_minus_E6_channels'][channel]['exact'])
                            need(sums[channel]['delta'] == expected, 'sealed v1 world/arm/channel delta')
                            need(candidate_sums[channel] == F(reference['channels'][channel]['exact']) == F(regret['summary'][channel]['exact']), 'saved candidate channel reference')
                            need(sums[channel]['delta'] == base_sums[channel] - candidate_sums[channel], 'original signed channel difference')
                            need(sum((entry[channel] for entry in transitions.values()), F(0)) == expected, 'action channel transition partition')
                            counts['world_arm_channel_reference_identities'] += 1
                        for metric in METRICS:
                            need(sums['terminal'][metric] + sums['continuation'][metric] == sums['total'][metric], 'component channel partition')
                        rows.append({
                            'case': name, 'case_id': case['case_id'], 'group': case['group'], 'split': case['split'],
                            'states': n, 'arm': arm, 'channels': sums,
                            'state_counts': dict(state_counts), 'action_channel_transitions': transitions,
                            'regret_logical_path': path, 'regret_source_path': origins[path],
                        })
                        counts['world_arm_identities'] += 1
                    counts['worlds'] += 1
                    if counts['worlds'] % 50 == 0:
                        print(json.dumps({'phase': 'occupancy-masked-gap', 'worlds': counts['worlds'], 'candidate_terms': counts['candidate_state_terms']}), flush=True)
                need(counts['worlds'] == counts['baseline_worlds'] == 305, 'world completion')
                need(counts['world_arm_identities'] == 2135 and counts['candidate_state_terms'] == 939477 and counts['baseline_state_terms'] == 134211, 'state/arm completion')
                need(counts['masked_state_channel_identities'] == 1878954 and counts['world_arm_channel_reference_identities'] == 6405, 'exact identity completion')
                need(set(verified) == selected and counts['asset_reads'] == 3356, 'all and only frozen selected assets')

                aggregate = {}
                for group, field, label, expected_n in GROUPS:
                    chosen = [row for row in rows if field is None or row[field] == label]
                    by_arm = {}
                    for arm in ARMS:
                        arm_rows = [row for row in chosen if row['arm'] == arm]
                        need(len(arm_rows) == expected_n, 'predeclared group count')
                        channels = {}
                        for channel in CHANNELS:
                            means = {metric: bounded(sum((row['channels'][channel][metric] for row in arm_rows), F(0)) / expected_n) for metric in METRICS}
                            check_components(means)
                            signs = {}
                            for method in ('e6_anchor', 'symmetric'):
                                occ_key, gap_key = method + '_occupancy', method + '_masked_gap'
                                values = [row['channels'][channel] for row in arm_rows]
                                signs[method] = {
                                    'negative_occupancy_worlds': sum(value[occ_key] < 0 for value in values),
                                    'negative_masked_gap_worlds': sum(value[gap_key] < 0 for value in values),
                                    'both_negative_worlds': sum(value[occ_key] < 0 and value[gap_key] < 0 for value in values),
                                    'negative_delta_occupancy_positive_gap_negative': sum(value['delta'] < 0 and value[occ_key] > 0 and value[gap_key] < 0 for value in values),
                                    'negative_delta_gap_positive_occupancy_negative': sum(value['delta'] < 0 and value[gap_key] > 0 and value[occ_key] < 0 for value in values),
                                }
                            channels[channel] = {'mean': means, 'sign_counts': signs,
                                'negative_delta_worlds': sum(row['channels'][channel]['delta'] < 0 for row in arm_rows),
                                'positive_delta_worlds': sum(row['channels'][channel]['delta'] > 0 for row in arm_rows),
                                'zero_delta_worlds': sum(row['channels'][channel]['delta'] == 0 for row in arm_rows)}
                        transitions = {transition: {
                            'state_rows': sum(row['action_channel_transitions'][transition]['states'] for row in arm_rows),
                            'mean_delta': {channel: bounded(sum((row['action_channel_transitions'][transition][channel] for row in arm_rows), F(0)) / expected_n) for channel in CHANNELS},
                        } for transition in TRANSITIONS}
                        for channel in CHANNELS:
                            need(sum((value['mean_delta'][channel] for value in transitions.values()), F(0)) == channels[channel]['mean']['delta'], 'aggregate transition partition')
                        by_arm[arm] = {'worlds': expected_n, 'weighting': 'equal world', 'channels': channels,
                                       'action_channel_transitions': transitions,
                                       'state_counts': {key: sum(row['state_counts'].get(key, 0) for row in arm_rows) for key in ('states', 'zero_occupancy_both', 'occupancy_changed', 'selected_action_changed', 'selected_gap_changed')}}
                    aggregate[group] = by_arm
                need(identity(os.fstat(stream.fileno())) == identity(before), 'archive descriptor unchanged')
                jsave('PER_WORLD_ARM_EXACT.json.gz', rows)
                jsave('AGGREGATE_EXACT.json.gz', aggregate)
                jsave('INPUT_ASSETS_VERIFIED.json.gz', {
                    'event_id': EVENT, 'archive': ARCHIVE_PIN, 'index': INDEX_PIN,
                    'external_files': external_observations, 'entries': [verified[key] for key in sorted(verified)],
                })
                result.update(
                    archive={'path': str(ARCHIVE), **ARCHIVE_PIN},
                    selected_input_paths=len(selected), all_selected_read=True,
                    group_world_counts={group: expected_n for group, _, _, expected_n in GROUPS},
                    source_sha256=source_pin['sha256'], protocol_sha256=protocol_pin['sha256'],
                    input_scope_sha256=scope_pin['sha256'], reference_pins=REFERENCE_PINS,
                    aggregate_all_display={arm: {channel: {metric: float(value) for metric, value in aggregate['all'][arm]['channels'][channel]['mean'].items()} for channel in CHANNELS} for arm in ARMS},
                    original_archive_stat={'device': before.st_dev, 'inode': before.st_ino, 'bytes': before.st_size, 'mtime_ns': before.st_mtime_ns},
                )
        need(not any(name in sys.modules for name in ('numpy', 'torch', 'value_core', 'exact_graph', 'head_common', 'evaluate_heads')), 'no scientific/model import')
        result['completed'] = True
    except BaseException as error:
        result['completed'] = False
        result['error'] = {'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()}

    result.update(counts=dict(counts), CPU_seconds=time.process_time() - cpu,
                  wall_seconds=time.monotonic() - start,
                  max_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  output_bytes_before_final_metadata=total_output,
                  limits={'CPU_soft': CPU_SOFT, 'CPU_hard': CPU_HARD, 'wall_seconds': WALL, 'AS_bytes': AS_BYTES,
                          'file_bytes': FILE_CAP, 'output_bytes': OUTPUT_CAP,
                          'affinity': sorted(os.sched_getaffinity(0))})
    if not created:
        print(json.dumps(encode(result), ensure_ascii=False), file=sys.stderr, flush=True)
        return 1
    try:
        jsave('RESULT.json', result)
        jsave('OUTPUT_MANIFEST.json', output_manifest)
        directory_fd = os.open(OUT, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except BaseException as error:
        result['completed'] = False
        result['finalization_error'] = {'type': type(error).__name__, 'message': str(error)}
        # A failed finalization can never return success, even if RESULT was already published.
        print(json.dumps(encode(result), ensure_ascii=False), file=sys.stderr, flush=True)
        return 1
    print(json.dumps({'completed': result['completed'], 'event_id': EVENT, 'output': str(OUT),
                      'CPU_seconds_post_fsync': time.process_time() - cpu,
                      'wall_seconds_post_fsync': time.monotonic() - start,
                      'output_files': output_manifest}, ensure_ascii=False), flush=True)
    return 0 if result['completed'] and 'error' not in result else 1


if __name__ == '__main__':
    raise SystemExit(main())
