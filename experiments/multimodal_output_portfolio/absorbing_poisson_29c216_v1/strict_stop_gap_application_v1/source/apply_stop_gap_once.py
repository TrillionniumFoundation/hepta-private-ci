"""Two fixed exact-Fraction substitutions into the proved no-Stop gap.

Standard library only. This file never imports source_originals or invokes
risk, exp, sqrt, QP, an Euler/ODE solver, a model, or a native interface.
The root operator alone may run this frozen source once.
"""
from argparse import ArgumentParser
from fractions import Fraction
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import re
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile
import zlib

F = Fraction
PROFILE = 'repo-audit.poisson-stop-gap.application.v1'
SOURCE = Path(__file__).resolve().parents[1]
ORIGINAL_MF = 'a8b55dea667f81cf863181d62eaea558acc22ed40fccd1699ee2bf088675d614'
ARCHIVE_SHA = '8c5337b0d313dea41551225c316483dadcee2659194f60945bd398db73674062'
INPUT_PIN_SHA = '6027c46250ba17f516a0a32382fb4c2b340b1324e8bddf6e6d32760eb26a5000'
MAX_OUTPUT = 4 * 1024 * 1024
MAX_JSON = 2 * 1024 * 1024
MAX_ARCHIVE = 32 * 1024 * 1024
MAX_MEMBER = 20 * 1024 * 1024
I = (F(-1, 4), F(1))
T, K = F(1, 4), F(31, 16)
CASE_NAMES = ('SG01_P18_08', 'SG02_P31_06')


def need(condition, message):
    if not condition:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def same_pin(actual, expected):
    return all(actual[k] == expected[k] for k in ('bytes', 'sha256'))


def unique_dict(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, 'Duplicate JSON key: ' + key)
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError('Nonfinite JSON constant: ' + value)


def parse(raw):
    need(len(raw) <= MAX_JSON, 'Bounded JSON object')
    return json.loads(raw, object_pairs_hook=unique_dict, parse_constant=reject_constant)


def plain(value):
    if type(value) is F:
        return {'$fraction': [str(value.numerator), str(value.denominator)]}
    if type(value) is tuple:
        return {'$tuple': [plain(x) for x in value]}
    if type(value) is list:
        return [plain(x) for x in value]
    if type(value) is dict:
        need(all(type(k) is str for k in value), 'String dictionary keys')
        return {k: plain(v) for k, v in value.items()}
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError('Unexpected output type: ' + type(value).__name__)


def canonical(value):
    return (json.dumps(plain(value), ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def q(value, label):
    need(type(value) is dict and set(value) == {'$fraction'}, label + ': exact Fraction tag')
    pair = value['$fraction']
    need(type(pair) is list and len(pair) == 2, label + ': numerator/denominator')
    need(all(type(x) is str and len(x) <= 1300 and re.fullmatch(r'-?(0|[1-9][0-9]*)', x)
             for x in pair), label + ': bounded canonical decimal integers')
    n, d = map(int, pair)
    need(d > 0 and max(abs(n).bit_length(), d.bit_length()) <= 4096, label + ': word bound')
    value = F(n, d)
    need([str(value.numerator), str(value.denominator)] == pair, label + ': reduced exact word')
    return value


def tup(value, size, label):
    need(type(value) is dict and set(value) == {'$tuple'} and type(value['$tuple']) is list,
         label + ': original immutable tuple tag')
    need(len(value['$tuple']) == size, label + ': fixed tuple length')
    return value['$tuple']


def qs(value, size, label):
    return tuple(q(x, label + '/' + str(i)) for i, x in enumerate(tup(value, size, label)))


def safe_name(name):
    need(type(name) is str and name and '\\' not in name and '\x00' not in name,
         'Archive relative name')
    p = PurePosixPath(name)
    need(not p.is_absolute() and name == p.as_posix()
         and all(x not in ('', '.', '..') for x in p.parts), 'Canonical archive namespace')
    return name


def fsync_directory(path):
    fd = os.open(path, os.O_RDONLY | getattr(os, 'O_DIRECTORY', 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Store:
    def __init__(self, root):
        self.root, self.files, self.bytes = root, [], 0

    def raw(self, name, raw):
        safe_name(name)
        need(type(raw) is bytes and self.bytes + len(raw) <= MAX_OUTPUT, 'Bounded retained output')
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        fsync_directory(path.parent)
        need(path.read_bytes() == raw, 'Complete output readback: ' + name)
        identity = {'name': name, **pin(raw)}
        self.files.append(identity)
        self.bytes += len(raw)
        return identity

    def json(self, name, value):
        return self.raw(name, canonical(value))


def self_source(expected_sha):
    raw = (SOURCE / 'SOURCE_MANIFEST.json').read_bytes()
    need(hashlib.sha256(raw).hexdigest() == expected_sha, 'Frozen application manifest')
    mf = parse(raw)
    need(mf['schema'] == PROFILE + '.source' and len(mf['members']) == 4,
         'Four frozen source/proof/protocol/input-pin members')
    got = []
    for item in mf['members']:
        name = safe_name(item['name'])
        data = (SOURCE / name).read_bytes()
        actual = {'name': name, **pin(data)}
        need(same_pin(actual, item), 'Application source identity: ' + name)
        got.append(actual)
    need(len({r['name'] for r in got}) == 4, 'Unique application source names')
    return {'manifest': pin(raw), 'members': got}


def external_originals(input_root, pins, store):
    values, retained = {}, {}
    for item in pins['small_originals']:
        name = safe_name(item['name'])
        data = (input_root / name).read_bytes()
        retained[name] = store.raw('originals/' + name, data)
        need(same_pin(pin(data), item), 'Original control identity: ' + name)
        values[name] = parse(data)
    request = values['NORMAL_REQUEST.original.json']
    start = values['NORMAL_START.original.json']
    status = values['NORMAL_STATUS_001.original.json']
    logs = values['NORMAL_LOGS.original.json']
    receipt = values['first_finite_horizon_v1.RECEIPT.original.json']
    job = pins['source_job']
    need(start['job']['id'] == status['job_id'] == logs['job_id'] == job, 'Same original normal job')
    need(start['launch']['ok'] is True and start['job']['launch_error'] is None
         and start['job']['launch_state'] == 'launched', 'Original normal launched')
    for key in ('host', 'executable', 'cwd', 'args', 'idempotency_key'):
        need(request[key] == start['job'][key], 'Original request/START ' + key)
    need(request['host'] == 'rog' and request['args'][-1] == ORIGINAL_MF,
         'Original source MF in actual normal request')
    need(status['state'] == 'succeeded' and status['exit_code'] == 0,
         'Original scientific normal remains its actual succeeded0')
    for key in ('output_complete', 'output_durable', 'terminal_publication_confirmed'):
        need(status[key] is True, 'Original normal ' + key)
    for key in ('automatic_retry', 'cancelled', 'timed_out'):
        need(status[key] is False, 'Original normal no ' + key)
    streams = {}
    for name, expected_size in (('stdout', 3300), ('stderr', 0)):
        stream = logs[name]
        data = bytes.fromhex(stream['bytes_hex'])
        store.raw('originals/normal_' + name + '.original', data)
        need(stream['text'].encode() == data and stream['offset'] == 0
             and stream['eof'] is True and stream['size'] == stream['next_offset'] == len(data) == expected_size,
             'Complete actual ' + name)
        need(status['log_bytes'][name] == {'seen': expected_size, 'stored': expected_size}
             and status['log_synced'][name] is True and status['log_truncated'][name] is False
             and status['log_errors'][name] is None, 'Durable actual ' + name)
        streams[name] = data
    stdout = parse(streams['stdout'])
    for value in (stdout, receipt):
        need(value['passed'] is True and value['failure'] is None
             and value['finalization_errors'] == [], 'Original success receipt/control')
    need(same_pin(stdout['archive'], pins['archive'])
         and same_pin(receipt['archive']['archive'], pins['archive']), 'Original archive pins in controls')
    need(same_pin(stdout['receipt'], retained['first_finite_horizon_v1.RECEIPT.original.json']),
         'Original normal stdout binds exact receipt')
    need(receipt['source_manifest_sha256'] == ORIGINAL_MF and receipt['source_before'] == receipt['source_after'],
         'Original before/after source unchanged')
    need(receipt['archive']['full_sha_crc_eof'] is True
         and receipt['archive']['raw_bytes'] == pins['archive']['expanded_bytes'], 'Original archived full verification')
    return receipt


def inspect_archive(input_root, pins, receipt, store):
    path = input_root / pins['archive']['name']
    selected = {'FULL_RETURN.json', 'RESULT.json', 'FILE_MANIFEST.json', 'SOURCE_MANIFEST.original.json',
                'SOURCE_BEFORE.json', 'SOURCE_AFTER.json', 'READBACK.json', 'TRACE.jsonl'}
    kept, inventory = {}, []
    with path.open('rb') as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_size <= MAX_ARCHIVE, 'Bounded regular archive')
        h, size = hashlib.sha256(), 0
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            size += len(block); h.update(block)
        need(same_pin({'bytes': size, 'sha256': h.hexdigest()}, pins['archive']), 'Whole original archive SHA/EOF')
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            infos = archive.infolist()
            need(len(infos) == pins['archive']['members'] == 53, 'Exact original53 members')
            names = [safe_name(i.filename) for i in infos]
            need(len(set(names)) == len(names), 'No duplicate original archive names')
            need(sum(i.file_size for i in infos) == pins['archive']['expanded_bytes'] <= MAX_ARCHIVE,
                 'Exact bounded original expanded bytes')
            for info in infos:
                kind = stat.S_IFMT(info.external_attr >> 16)
                need(not info.is_dir() and kind in (0, stat.S_IFREG) and not info.flag_bits & 1,
                     'Regular unencrypted original member')
                need(0 <= info.file_size <= MAX_MEMBER and info.compress_type in
                     (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), 'Bounded original member/compression')
                digest, total, crc, chunks = hashlib.sha256(), 0, 0, []
                with archive.open(info) as member:
                    for block in iter(lambda: member.read(1024 * 1024), b''):
                        total += len(block); digest.update(block); crc = zlib.crc32(block, crc)
                        if info.filename in selected:
                            chunks.append(block)
                    need(member.read(1) == b'', 'Original member EOF')
                actual = {'name': info.filename, 'bytes': total,
                          'sha256': digest.hexdigest(), 'crc32': crc & 0xffffffff}
                need(total == info.file_size and actual['crc32'] == info.CRC, 'Complete original member bytes/CRC')
                inventory.append(actual)
                if info.filename in selected:
                    kept[info.filename] = b''.join(chunks)
        after = os.fstat(stream.fileno())
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
             == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
             'Original archive descriptor stable throughout read')
    actual_map = {r['name']: r for r in inventory}
    receipt_map = {r['name']: r for r in receipt['archive']['members']}
    need(len(receipt_map) == 53 and actual_map == receipt_map, 'Every member agrees with original full receipt')
    file_manifest = parse(kept['FILE_MANIFEST.json'])
    members = file_manifest['members']
    need(len(members) == 52 and {r['name'] for r in members} == set(actual_map) - {'FILE_MANIFEST.json'},
         'Complete original FILE_MANIFEST namespace')
    need(file_manifest['bytes'] == sum(r['bytes'] for r in members), 'Original FILE_MANIFEST total')
    for item in members:
        need(same_pin(actual_map[item['name']], item), 'Original member manifest identity')
    mf_raw = kept['SOURCE_MANIFEST.original.json']
    need(same_pin(pin(mf_raw), pins['original_source_manifest']), 'Exact original frozen source MF')
    original_source = parse(mf_raw)['members']
    source_before, source_after = (parse(kept[n]) for n in ('SOURCE_BEFORE.json', 'SOURCE_AFTER.json'))
    need(source_before == source_after == receipt['source_before'] == receipt['source_after'],
         'All original before/after source controls agree')
    need(same_pin(source_before['manifest'], pins['original_source_manifest'])
         and source_before['members'] == original_source, 'Complete original source-manifest coverage')
    need({n for n in actual_map if n.startswith('source_originals/')} ==
         {'source_originals/' + r['name'] for r in original_source}, 'Exact source-originals namespace')
    for item in original_source:
        need(same_pin(actual_map['source_originals/' + item['name']], item), 'Full original source bytes')
    for name, expected in (('FULL_RETURN.json', pins['FULL_RETURN']), ('TRACE.jsonl', pins['TRACE'])):
        need(same_pin(pin(kept[name]), expected), 'Complete original ' + name)
    body = parse(kept['RESULT.json'])
    full = parse(kept['FULL_RETURN.json'])
    need(body['body_returned'] is True and body['passed_before_archive'] is True
         and body['failure'] is None and body['finalization_errors'] == [], 'Original body success retained')
    need(body['source_before'] == body['source_after'] == source_before, 'Body source snapshots match')
    need(same_pin(body['full_return'], pins['FULL_RETURN']), 'Original body binds FULL_RETURN')
    need(body['counts'] == full['counts'] == receipt['counts'], 'Saved original counters agree')
    for key in ('attempted', 'requested', 'returned', 'retained'):
        need(full['counts'][key] == 4767, 'Original4767 ' + key)
    need(full['counts']['records'] == 10249 and full['counts']['checks'] == 48
         and full['counts']['expected_exceptions'] == 0, 'Original record/check counters')
    need(full['cases'] == 2 and full['steps_per_row'] == 4 and q(full['horizon'], 'full/T') == T,
         'Original two fixed rows/time profile')
    trace = kept.pop('TRACE.jsonl')
    need(trace.endswith(b'\n') and trace.count(b'\n') == pins['TRACE']['records'], 'Original journal boundaries')
    for name, raw in kept.items():
        store.raw('originals/' + name, raw)
    store.json('ARCHIVE_READBACK.json', {'archive': pins['archive'], 'members': inventory,
               'whole_SHA_and_all_member_SHA_CRC_EOF': True, 'source_before_after_equal': True,
               'record_scope': 'All bytes read; only selected original records decoded. No repeated4767-call scientific audit.'})
    return full, trace


def trace_record(trace, descriptor, expected, role, name, store):
    offset, length = descriptor['offset'], descriptor['bytes']
    need(type(offset) is int and type(length) is int and 0 <= offset < len(trace)
         and 0 < length <= 512 * 1024 and offset + length <= len(trace), 'Bounded exact TRACE descriptor')
    raw = trace[offset:offset + length]
    store.raw('originals/' + name, raw)
    need(same_pin(pin(raw), descriptor) and descriptor['sha256'] == expected,
         'Selected original TRACE bytes/SHA')
    need((offset == 0 or trace[offset - 1:offset] == b'\n') and raw.endswith(b'\n')
         and raw.count(b'\n') == 1, 'Whole original TRACE JSON line')
    value = parse(raw)
    for key in ('case', 'event', 'role', 'sequence'):
        need(value[key] == descriptor[key], 'TRACE reference ' + key)
    need(value['event'] == 'return' and value['role'] == role, 'Original expected return role')
    return value['value']


def apply_row(index, row, anchor, expanded, expected, store, state):
    case = CASE_NAMES[index]
    state['requested'] += 1
    store.json(case + '.INPUT.original-projection.json', {'case': case, 'saved_row': row,
        'anchor_record': row['original_anchor_model_return'],
        'expanded_record': row['new_expanded_contract_return'],
        'all_original_record_values_retained_separately': True})
    c = expanded['contract']
    coefficients = anchor['utility_coefficients']
    S, C = q(anchor['u_terminal_Gstop_gross'], 'S'), q(anchor['old_cash_common'], 'C')
    rho, kappa, A = (q(coefficients[k], k) for k in ('rho', 'kappa', 'A'))
    old_internal = qs(row['optimal_internal_value_interval'], 2, 'old internal interval')
    old_net = qs(row['optimal_net_value_interval'], 2, 'old net interval')
    static_net = q(row['saved_immediate_Static15_net_in_same_common_coordinate'], 'saved Static15 net')
    branches = tup(anchor['branches'], 4, 'four original branches')
    payoffs = tuple(qs(y, 2, 'contract payoffs') for y in tup(c['payoffs'], 4, 'payoff groups'))
    weights = tuple(qs(w, 2, 'contract weights') for w in tup(c['weights'], 4, 'law groups'))
    exact_a = qs(anchor['exact_a'], 4, 'original exact a at S')
    increments = qs(anchor['old_fee_placement']['branch_incremental'], 4, 'original branch increments')
    originals = []
    branch_checks = []
    for m, branch in enumerate(branches):
        Y = qs(branch['Y'], 2, 'original Y')
        gross = qs(branch['gross'], 2, 'original gross')
        raw = qs(branch['raw_weights'], 2, 'original raw weights')
        total = q(branch['raw_total'], 'original raw total')
        normalized = qs(branch['normalized_weights'], 2, 'original normalized weights')
        delta = qs(branch['delta'], 2, 'original delta')
        a = q(branch['a'], 'original saved a')
        increment = q(branch['incremental_old_fee'], 'original incremental fee')
        outputs = tup(branch['original_outputs'], 2, 'original output metadata')
        quality = tuple(q(v['quality']['joint'], 'saved hard joint') for v in outputs)
        mean_check = sum((w * (y - S) for w, y in zip(normalized, Y, strict=True)), F())
        originals.append({'modality': m, 'raw_weights': raw, 'raw_total': total,
            'raw_weight_words_original': branch['raw_weight_words'], 'normalized_weights': normalized,
            'gross': gross, 'incremental_fee': increment, 'Y': Y, 'a_saved': a,
            'a_arithmetic_consistency': mean_check})
        branch_checks.append({
            'ordered_modality': branch['modality'] == m,
            'original_sign_order': tup(branch['sign_order'], 2, 'sign order') == [-1, 1],
            'same_anchor': q(branch['u_anchor'], 'branch anchor') == S,
            'positive_same_raw_law': all(w > 0 for w in raw) and total == sum(raw, F())
                and total > 0 and normalized == tuple(w / total for w in raw),
            'exact_normalized_law': all(w > 0 for w in normalized) and sum(normalized, F()) == 1
                and normalized == weights[m],
            'same_payoff_and_original_gross': Y == payoffs[m] and gross == quality,
            'old_fee_once_in_Y': increment == increments[m] and F() <= increment <= F(1, 4)
                and Y == tuple(g - increment for g in gross),
            'same_saved_delta': delta == tuple(y - S for y in Y),
            'same_saved_mean': a == exact_a[m] == mean_check,
            'all_a_at_S_nonpositive': a <= 0,
            'Y_inside_whole_I': all(I[0] <= y <= I[1] for y in Y),
        })
    k_actual = q(c['optimal']['K'], 'original whole-I K')
    k_formula = 1 + 2 * A * (I[1] - I[0]) + rho + 3 * kappa
    # These are the only two new, explicitly named analytic substitutions.
    # No risk/exponential/root/ODE value is evaluated.
    b = rho * S + kappa * S * S * S
    gap = b * T / (1 + K * T)
    gap_16b95 = F(16, 95) * b
    upper_internal = S - gap
    upper_net = upper_internal - C
    intersection_internal = (old_internal[0], min(old_internal[1], upper_internal))
    intersection_net = (old_net[0], min(old_net[1], upper_net))
    full_external_net = qs(anchor['original_full_path_net_fractions'], 9, 'original complete external net')
    derived = {'schema': PROFILE + '.row-return', 'case': case, 'episode_id': expected['episode_id'],
        'row_identity': expected['row_identity'], 'S': S, 'C': C,
        'rho': rho, 'kappa': kappa, 'A': A, 'I': I, 'T': T, 'K_uniform': K,
        'saved_whole_I_K': k_actual, 'whole_I_K_formula': k_formula,
        'original_four_mean_and_law_inputs': originals,
        'b': b, 'gap_bT_over_1plusKT': gap, 'gap_16b_over95': gap_16b95,
        'new_internal_upper': upper_internal, 'new_net_upper': upper_net,
        'old_internal_interval': old_internal, 'old_net_interval': old_net,
        'new_internal_intersection': intersection_internal, 'new_net_intersection': intersection_net,
        'Static15_net_same_C': static_net,
        'exponential_bound_is_symbolic_only': True,
        'old_intervals_not_changed': True, 'new_QP_risk_exp_ODE_calls': 0,
        'return_saved_before_numeric_admission': True}
    identity = store.json(case + '.DERIVED.original.json', derived)
    state['returned'] += 1
    state['retained'] += 1
    checks = {
        'row_identity_and_order': row['episode_id'] == anchor['episode_id'] == expected['episode_id']
            and row['row_identity'] == anchor['row_identity'] == expected['row_identity'],
        'original_schemas': anchor['schema'] == 'ndu.modal4.absorbing-jump.model.v1'
            and expanded['schema'] == 'ndu.modal4.absorbing-poisson.finite-horizon.v1.domain'
            and c['schema'] == 'ndu.absorbing-poisson.bounds.v1',
        'original_admitted_gates_preserved': anchor['admitted'] is True and expanded['admitted'] is True
            and all(x is True for x in anchor['gates'].values())
            and all(x is True for x in expanded['gates'].values())
            and all(x is True for x in expanded['prior_analytic_checks'].values()),
        'same_terminal_S': S == q(anchor['u_anchor'], 'u anchor') == q(c['stop'], 'contract stop')
            == q(row['saved_immediate_Static15_gross'], 'saved Static15 gross'),
        'same_outside_C': C == q(row['outside_common_fee'], 'row common')
            == q(c['common_fee_outside_driver'], 'contract common')
            == q(anchor['old_fee_placement']['common_after_new_solution'], 'old common'),
        'same_coefficients': (rho, kappa, A) == tuple(q(c[k], 'contract/' + k)
            for k in ('rho', 'kappa', 'risk_scale')),
        'exact_dyadic_coefficient_gate': all(x.denominator & (x.denominator - 1) == 0
            and max(abs(x.numerator).bit_length(), x.denominator.bit_length()) <= 64 for x in (rho, kappa, A)),
        'whole_profile_envelope': 0 <= rho <= F(1, 8) and 0 <= kappa <= F(1, 16) and 0 <= A <= F(1, 4),
        'S_nonnegative_inside_I': 0 <= S <= I[1],
        'same_whole_I': qs(anchor['common_box'], 2, 'model box') == I
            and qs(expanded['fixed_optimal_box'], 2, 'fixed I') == I
            and qs(c['optimal']['box'], 2, 'contract I') == I,
        'actual_same_fixed_control_set': all(qs(c[key], 4, key) == (F(1),) * 4
            for key in ('rate_caps', 'resource_k', 'rate_quadratic', 'effective_caps'))
            and q(c['budget'], 'budget') == q(c['rate_sum_cap'], 'rate sum') == 1,
        'same_quadratic_rate_cost': q(c['quadratic_cost_cap'], 'quadratic cost cap') == 2,
        'same_fixed_time': q(c['horizon'], 'contract T') == q(expanded['horizon'], 'expanded T') == T
            and expanded['steps'] == 4,
        'uniform_K_on_whole_I': 0 < k_actual == k_formula <= K
            and q(c['optimal']['diameter'], 'diameter') == F(5, 4)
            and q(c['optimal']['magnitude'], 'magnitude') == 1,
        'same_original_net_coordinate': full_external_net == (S - C,) + tuple(
            y - C for yy in payoffs for y in yy) and static_net == S - C,
        'no_Stop_original_model': row['immediate_Stop_is_not_in_this_ODE_control_set'] is True
            and anchor['instant_Stop_is_not_idle_rate_zero'] is True,
        'same_constant_dissipation': q(anchor['constant_dissipation_at_anchor'], 'original constant') == -b,
        'strict_b_and_gap': b > 0 and gap > 0 and gap == gap_16b95,
        'original_interval_order_and_I': I[0] <= old_internal[0] <= old_internal[1] <= I[1],
        'original_interval_common_fee_once': old_net == tuple(x - C for x in old_internal),
        'old_interval_overlap_history_preserved': old_internal[0] <= S <= old_internal[1]
            and old_net[0] <= static_net <= old_net[1],
        'new_intersection_nonempty': intersection_internal[0] <= intersection_internal[1]
            and intersection_net[0] <= intersection_net[1],
        'new_intersection_same_fee': intersection_net == tuple(x - C for x in intersection_internal),
        'strict_below_same_Static15': upper_net < static_net and intersection_net[1] < static_net,
    }
    for m, branch in enumerate(branch_checks):
        checks.update({'branch_' + str(m) + '/' + k: v for k, v in branch.items()})
    failures = [name for name, passed in checks.items() if passed is not True]
    store.json(case + '.CHECKS.json', {'case': case, 'derived_return': identity,
        'checks': checks, 'failures': failures})
    need(not failures, case + ' exact saved-input/proof application gates: ' + ', '.join(failures))
    state['passed'] += 1
    return {'case': case, 'return': identity, 'checks': len(checks), 'b': b, 'gap': gap,
            'new_net_upper': upper_net, 'new_net_intersection': intersection_net,
            'Static15_net_same_C': static_net}


def deadline(signum, frame):
    raise TimeoutError('Frozen45-second wall or15-second soft CPU boundary')


def install_limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (15, 20))
    resource.setrlimit(resource.RLIMIT_AS, (256 * 1024 * 1024, 256 * 1024 * 1024))
    signal.signal(signal.SIGALRM, deadline)
    signal.signal(signal.SIGXCPU, deadline)
    signal.alarm(45)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--input-root', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--expected-source-manifest-sha256', required=True)
    args = parser.parse_args()
    input_root, output = Path(args.input_root).resolve(), Path(args.output).resolve()
    need(output != input_root and input_root not in output.parents, 'Output must be separate from original input root')
    need(output != SOURCE and output != SOURCE / 'source' and SOURCE / 'source' not in output.parents,
         'Output cannot overwrite application source')
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    fsync_directory(output.parent)
    store = Store(output)
    state = {'requested': 0, 'returned': 0, 'retained': 0, 'passed': 0}
    started = time.monotonic()
    rc = 1
    try:
        store.json('REQUEST.json', {'schema': PROFILE + '.request', 'argv': sys.argv,
            'input_root': str(input_root), 'output': str(output), 'cases': CASE_NAMES,
            'limits': {'wall_seconds': 45, 'cpu_soft_seconds': 15, 'cpu_hard_seconds': 20,
                       'address_space_bytes': 256 * 1024 * 1024, 'output_bytes': MAX_OUTPUT},
            'new_scientific_candidate_H_Git_calls': 0})
        install_limits()
        before = self_source(args.expected_source_manifest_sha256)
        store.json('SOURCE_BEFORE.json', before)
        input_raw = (SOURCE / 'INPUT_PINS.json').read_bytes()
        need(hashlib.sha256(input_raw).hexdigest() == INPUT_PIN_SHA, 'Fixed saved-input pin document')
        pins = parse(input_raw)
        need(pins['archive']['sha256'] == ARCHIVE_SHA
             and pins['original_source_manifest']['sha256'] == ORIGINAL_MF, 'Fixed original archive/source')
        store.raw('INPUT_PINS.original.json', input_raw)
        receipt = external_originals(input_root, pins, store)
        full, trace = inspect_archive(input_root, pins, receipt, store)
        rows = tup(full['rows'], 2, 'two original complete rows')
        results = []
        for i, row in enumerate(rows):
            expected = pins['rows'][i]
            anchor = trace_record(trace, row['original_anchor_model_return'], expected['anchor_sha256'],
                                  'build_jump_model', CASE_NAMES[i] + '.ANCHOR.original.jsonl', store)
            expanded = trace_record(trace, row['new_expanded_contract_return'], expected['expanded_sha256'],
                                    'build_expanded_contract', CASE_NAMES[i] + '.EXPANDED.original.jsonl', store)
            need(row['original_anchor_model_return']['case'] == expected['case']
                 and row['new_expanded_contract_return']['case'] == expected['case'], 'Original row cases')
            results.append(apply_row(i, row, anchor, expanded, expected, store, state))
        after = self_source(args.expected_source_manifest_sha256)
        store.json('SOURCE_AFTER.json', after)
        need(after == before and state == {'requested': 2, 'returned': 2, 'retained': 2, 'passed': 2},
             'Source unchanged and exactly two named substitutions')
        result = {'schema': PROFILE + '.result', 'status': 'PASS', 'rows': results,
            'counts': state, 'original_scientific_job': pins['source_job'],
            'original_scientific_normal_state': 'succeeded', 'original_scientific_archive': pins['archive'],
            'proof': 'D_prime>=b-KD; gap>=bT/(1+KT)=16b/95; full proof in frozen THEORY_ZH.md',
            'new_scientific_QP_risk_exp_sqrt_ODE_calls': 0,
            'original_intervals_unchanged': True, 'new_exact_Fraction_applications': 2,
            'wall_seconds_hex': (time.monotonic() - started).hex(),
            'max_rss_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            'complete_retained_files_before_RESULT': list(store.files),
            'success_requires_process_exit_zero_and_all_retained_file_readback': True}
        identity = store.json('RESULT.json', result)
        print(json.dumps({'status': 'PASS', 'cases': 2, 'counts': state, 'RESULT': identity,
                          'new_scientific_calls': 0}, sort_keys=True), flush=True)
        rc = 0
    except BaseException as error:
        failure = {'schema': PROFILE + '.failure', 'type': type(error).__name__, 'message': str(error),
            'traceback': traceback.format_exc(), 'completed_prefix': state,
            'retained_files': list(store.files), 'original_scientific_state_not_changed': True,
            'new_scientific_calls': 0, 'no_automatic_retry_or_threshold_change': True}
        try:
            store.json('FAILURE.json', failure)
        except BaseException:
            traceback.print_exc()
        traceback.print_exception(type(error), error, error.__traceback__)
    finally:
        signal.alarm(0)
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
