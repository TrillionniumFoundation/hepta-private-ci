#!/usr/bin/env python3
"""Audit one immutable saved run. No candidate imports or numerical primitives."""
import argparse
from collections import Counter
import hashlib
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback
import zipfile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inert_saved import Checks, canonical, create, member_name, pack, parse, sha, stable_bytes, unpack
from saved_relations import audit

JOB = '1a2b99cb4d3-49c7-177c'
MANIFEST_SHA = 'a8b55dea667f81cf863181d62eaea558acc22ed40fccd1699ee2bf088675d614'
ZIP_BYTES = 24453995
ZIP_SHA = '8c5337b0d313dea41551225c316483dadcee2659194f60945bd398db73674062'
RECEIPT_BYTES = 22041
RECEIPT_SHA = 'c99d7799ac6ad286d755af9f36a562ce59334c1669c126a4fb2beaf815228c8a'
EXPECTED_COUNTS = {'requested': 4767, 'attempted': 4767, 'returned': 4767, 'retained': 4767,
                   'records': 10249, 'checks': 48, 'expected_exceptions': 0, 'journal_bytes': 17134600}
EXPECTED_ROLES = {'build_expanded_contract': 2, 'build_jump_model': 2, 'build_original_contract': 2,
    'compose_h_from_solver': 20, 'exp': 1810, 'final_policy_interval': 2, 'finite_moments': 20,
    'fixed_schedule': 2, 'held_policy_loss': 8, 'intersect_h_range': 20, 'interval_euler': 8,
    'local_global_solve': 20, 'original_qp': 628, 'original_resource_budget': 1,
    'post_common_optimum': 2, 'post_common_policy': 2, 'representative_model': 20, 'risk': 1256,
    'round_interval_euler': 8, 'round_local_bounds': 20, 'round_policy_loss': 8,
    'saved_input_admission': 1, 'sqrt': 905}
MIB = 1 << 20


def original_set(root, out, checks):
    names = ['NORMAL_REQUEST.original.json', 'NORMAL_START.original.json',
             'NORMAL_STATUS_001.original.json', 'NORMAL_LOGS.original.json',
             'first_finite_horizon_v1.RECEIPT.original.json']
    values, identities = {}, []
    for name in names:
        raw = stable_bytes(root / name, MIB)
        create(out / 'originals' / name, raw)
        identities.append({'path': str(root / name), 'bytes': len(raw), 'sha256': sha(raw)})
        values[name] = parse(raw)
    receipt = values[names[-1]]
    checks.need(identities[-1]['bytes'] == RECEIPT_BYTES and identities[-1]['sha256'] == RECEIPT_SHA,
                'normal', 'exact actual sibling receipt')
    return values, identities


def run(root, source, out, checks):
    n = checks.need
    originals, original_pins = original_set(root, out, checks)
    request = originals['NORMAL_REQUEST.original.json']
    start = originals['NORMAL_START.original.json']
    status = originals['NORMAL_STATUS_001.original.json']
    logs = originals['NORMAL_LOGS.original.json']
    receipt = originals['first_finite_horizon_v1.RECEIPT.original.json']
    n(start['job']['id'] == status['job_id'] == logs['job_id'] == JOB, 'normal', 'single original job')
    n(start['reused'] is False and start['launch']['ok'] is True
      and start['job']['launch_state'] == 'launched', 'normal', 'actual unique launch')
    for key in ('args', 'cwd', 'executable', 'idempotency_key', 'host'):
        n(request[key] == start['job'][key], 'normal', 'normal request/start ' + key)
    n(request['host'] == 'rog' and request['args'][:3] == ['-I', '-B', '-u']
      and request['args'][-1] == MANIFEST_SHA and request['timeout_seconds'] == 600
      and request['memory_max_bytes'] == 512 * MIB and request['cpu_quota_percent'] == 100
      and request['nice'] == 15, 'normal', 'fixed scientific normal resources and source')
    n(status['state'] == 'succeeded' and status['exit_code'] == 0
      and status['output_complete'] and status['output_durable']
      and status['terminal_publication_confirmed']
      and not status['automatic_retry'] and not status['timed_out'] and not status['cancelled'],
      'normal', 'original successful complete durable terminal')
    streams = {}
    for stream, size in [('stdout', 3300), ('stderr', 0)]:
        s = logs[stream]
        raw = bytes.fromhex(s['bytes_hex'])
        n(s['offset'] == 0 and s['next_offset'] == s['size'] == len(raw) == size
          and s['eof'] is True and raw.decode() == s['text'], 'normal', 'complete original ' + stream)
        n(status['log_bytes'][stream] == {'seen': size, 'stored': size}
          and status['log_synced'][stream] and not status['log_truncated'][stream]
          and status['log_errors'][stream] is None, 'normal', 'terminal stream accounting ' + stream)
        streams[stream] = create(out / 'originals' / (stream + '.original'), raw)
    printed = parse(bytes.fromhex(logs['stdout']['bytes_hex']))
    n(receipt['passed'] is True and receipt['failure'] is None and receipt['finalization_errors'] == []
      and printed['passed'] is True and printed['failure'] is None and printed['finalization_errors'] == [],
      'normal', 'receipt and stdout success conjunction')
    n(printed['receipt']['bytes'] == RECEIPT_BYTES and printed['receipt']['sha256'] == RECEIPT_SHA,
      'normal', 'stdout binds complete sibling receipt bytes')
    archive_path = root / 'first_finite_horizon_v1.original.zip'
    with archive_path.open('rb') as stream:
        initial = os.fstat(stream.fileno())
        h, size = hashlib.sha256(), 0
        for data in iter(lambda: stream.read(MIB), b''):
            h.update(data); size += len(data)
        final = os.fstat(stream.fileno())
    n(size == ZIP_BYTES and h.hexdigest() == ZIP_SHA and initial.st_size == final.st_size == size
      and initial.st_mtime_ns == final.st_mtime_ns and initial.st_ctime_ns == final.st_ctime_ns,
      'archive', 'whole immutable original ZIP SHA/size/EOF')
    pin = {'name': archive_path.name, 'bytes': size, 'sha256': h.hexdigest()}
    n(receipt['archive']['archive'] == printed['archive'] == pin
      and receipt['archive']['full_sha_crc_eof'] is True,
      'archive', 'same archive in normal and full sibling receipt')
    typed_stats = Counter()
    with zipfile.ZipFile(archive_path) as z:
        info = z.infolist(); names = [x.filename for x in info]
        declared = {x['name']: x for x in receipt['archive']['members']}
        n(len(names) == len(set(names)) == len(declared) == 53 and set(names) == set(declared),
          'archive', 'complete53-member namespace')
        inventory = []
        for item in info:
            name = item.filename
            n(member_name(name) and item.compress_type == zipfile.ZIP_STORED
              and not item.flag_bits & 1 and stat.S_ISREG(item.external_attr >> 16),
              'archive', 'bounded regular unencrypted member ' + name)
            dig, total, crc = hashlib.sha256(), 0, 0
            with z.open(item) as f:
                for data in iter(lambda: f.read(MIB), b''):
                    dig.update(data); total += len(data); crc = zlib.crc32(data, crc)
                n(f.read(1) == b'', 'archive', 'member EOF ' + name)
            row = {'name': name, 'bytes': total, 'sha256': dig.hexdigest(), 'crc32': crc & 0xffffffff}
            n(row == declared[name] and item.file_size == total and item.CRC == row['crc32'],
              'archive', 'member fullSHA/CRC ' + name)
            inventory.append(row)
        n(sum(x['bytes'] for x in inventory) == receipt['archive']['raw_bytes'] == 24445949,
          'archive', 'whole expanded byte count')
        mf = parse(z.read('FILE_MANIFEST.json'))
        n({x['name'] for x in mf['members']} == set(names) - {'FILE_MANIFEST.json'}
          and len(mf['members']) == 52, 'archive', 'pre-self FILE_MANIFEST complete namespace')
        for x in mf['members']:
            n(x == {k: declared[x['name']][k] for k in ('name', 'bytes', 'sha256')},
              'archive', 'pre-self FILE_MANIFEST member pin')
        n(mf['bytes'] == sum(x['bytes'] for x in mf['members']), 'archive', 'pre-self total bytes')
        srcmfraw = z.read('SOURCE_MANIFEST.original.json')
        srcmf = parse(srcmfraw)
        n(sha(srcmfraw) == MANIFEST_SHA and srcmfraw == stable_bytes(source / 'SOURCE_MANIFEST.json', MIB),
          'source', 'complete source manifest original bytes')
        before, after = [parse(z.read(name)) for name in ('SOURCE_BEFORE.json', 'SOURCE_AFTER.json')]
        n(before == after == receipt['source_before'] == receipt['source_after']
          and before['manifest'] == {'bytes': len(srcmfraw), 'sha256': MANIFEST_SHA},
          'source', 'source before/after/receipt identity')
        n(before['members'] == srcmf['members'] and len(srcmf['members']) == 40,
          'source', 'all40 declared payloads plus manifest')
        for item in srcmf['members']:
            raw = z.read('source_originals/' + item['name'])
            n(len(raw) == item['bytes'] and sha(raw) == item['sha256']
              and raw == stable_bytes(source / item['name'], 2 * MIB),
              'source', 'exact frozen/current/source-before payload ' + item['name'])
        n(z.read('INPUT_B2_RESULT.original.json') == z.read('source_originals/inputs/B2_RESULT.original.json'),
          'source', 'original full old B2 input unchanged')
        result, inner_request, environment = [parse(z.read(name)) for name in ('RESULT.json', 'REQUEST.json', 'ENVIRONMENT.json')]
        n(result['source_before'] == before and result['source_after'] == after
          and result['passed_before_archive'] and result['body_returned']
          and result['failure'] is None and result['finalization_errors'] == [],
          'body', 'complete body result and source-after')
        n(inner_request['argv'] == request['args'][3:] and inner_request['output'] == request['args'][5]
          and inner_request['source_manifest_sha256'] == environment['source_manifest_sha256'] == MANIFEST_SHA
          and environment['actual_runtime_parent_job'] == JOB and environment['affinity'] == [0],
          'normal', 'actual inner entry/output/environment to normal')
        counts = result['counts']
        n(counts == receipt['counts'] == printed['counts'], 'counts', 'all actual terminal counts identical')
        for key, expected in EXPECTED_COUNTS.items():
            n(counts[key] == expected, 'counts', 'actual ' + key)
        n({k: v['requested'] for k, v in counts['roles'].items()} == EXPECTED_ROLES,
          'counts', 'all23 actual role counts')
        index = unpack(parse(z.read('RECORD_INDEX.json')), typed_stats)
        calls = unpack(parse(z.read('CALLS.json')), typed_stats)
        body = unpack(parse(z.read('FULL_RETURN.json')), typed_stats)
        n(canonical(pack(index)) == z.read('RECORD_INDEX.json') and canonical(pack(calls)) == z.read('CALLS.json')
          and canonical(pack(body)) == z.read('FULL_RETURN.json'), 'typed', 'full typed control round trips')
        n(len(index) == 10249 and len(calls) == 4767, 'counts', 'full record index and call ledger')
        records, offset, trace_hash = [], 0, hashlib.sha256()
        with z.open('TRACE.jsonl') as stream:
            for sequence, line in enumerate(stream, 1):
                n(sequence <= len(index) and len(line) <= 4 * MIB and line.endswith(b'\n'),
                  'trace', 'bounded complete record line')
                raw_record = parse(line)
                rec = dict(raw_record, value=unpack(raw_record['value'], typed_stats))
                expected = {'sequence': sequence, 'offset': offset, 'bytes': len(line), 'sha256': sha(line),
                            **{k: rec[k] for k in ('event', 'role', 'case')}}
                n(set(rec) == {'sequence', 'case', 'event', 'role', 'call_id', 'value'}
                  and rec['sequence'] == sequence and expected == index[sequence - 1],
                  'trace', 'exact original record/index identity')
                n(canonical(dict(rec, value=pack(rec['value']))) == line,
                  'typed', 'whole record typed byte round trip')
                trace_hash.update(line); offset += len(line); records.append(rec)
            n(stream.read(1) == b'', 'trace', 'original trace EOF')
        n(len(records) == len(index) == 10249 and offset == 17134600,
          'trace', 'no omitted record or unacknowledged suffix')
        rb = parse(z.read('READBACK.json'))
        n(rb == result['readback'] and rb['records'] == len(index) and rb['bytes'] == offset
          and rb['file'] == {'bytes': offset, 'sha256': trace_hash.hexdigest()}
          and rb['full_typed_sha_eof'] and rb['no_scientific_replay'], 'trace', 'producer full readback matches independent bytes')
        stack, requested, returned = [], [], []
        events = Counter()
        for rec in records:
            events[(rec['event'], rec['role'])] += 1
            cid = rec['call_id']
            if rec['event'] == 'request' and cid is not None:
                n(cid == len(requested) + 1, 'calls', 'monotone original call allocation')
                requested.append(cid); stack.append(cid)
            elif rec['event'] == 'return':
                n(bool(stack) and stack.pop() == cid, 'calls', 'properly nested request/return pair')
                returned.append(cid)
            else:
                n(rec['event'] in ('request', 'intermediate_return', 'check') and cid is None,
                  'calls', 'successful run has only declared noncall records')
        n(not stack and len(requested) == len(returned) == len(calls) == 4767,
          'calls', 'all named boundaries complete, no pending')
        expected_intermediates = {'exact_jump_moments': 8, 'complete_energy_node': 628,
            'complete_point_oracle': 20, 'complete_finite_horizon_cell': 8, 'complete_finite_horizon_row': 2}
        n({role: count for (event, role), count in events.items() if event == 'intermediate_return'}
          == expected_intermediates and events[('request', 'whole_fixed_development_analysis')] == 1,
          'counts', 'all666 intermediates and one enclosing request explain10249 records')
        for cid, c in enumerate(calls, 1):
            n(c['id'] == cid and c['attempted'] is True and c['returned'] is True and c['retained'] is True
              and c['expected_exception'] is None and 'exception' not in c,
              'calls', 'exact success state of saved named boundary')
            for event in ('request', 'return'):
                p = c[event]; r = records[p['sequence'] - 1]
                n(p == index[p['sequence'] - 1] and r['event'] == event and r['call_id'] == cid
                  and r['role'] == c['role'] and r['case'] == c['case'], 'calls', 'request/return full pin to ledger')
            n(c['request']['sequence'] < c['return']['sequence'], 'calls', 'request precedes complete return')
        role_counter = Counter(c['role'] for c in calls)
        n(dict(role_counter) == EXPECTED_ROLES, 'counts', 'independently counted roles')
        for role, amount in role_counter.items():
            n(counts['roles'][role] == {'requested': amount, 'attempted': amount, 'returned': amount,
                                      'retained': amount, 'expected_exceptions': 0}, 'counts', 'all role states identical')
        ordinary = [r for r in records if r['event'] == 'check']
        n(len(ordinary) == 48 and all(r['value']['passed'] is True for r in ordinary),
          'counts', '48 ordinary saved checks all true')
        fixed = parse(z.read('source_originals/metadata/FIXED_MATRIX.json'))
        n(body['counts'] == counts and body['call_upper_by_role'] == fixed['named_upper_by_role']
          and body['success_exact_by_role'] == fixed['success_exact_by_role']
          and all(role_counter[k] == v for k, v in fixed['success_exact_by_role'].items())
          and all(role_counter[k] <= v for k, v in fixed['named_upper_by_role'].items()),
          'fixed_matrix', 'fixed exact counts and upper bounds')
        n(role_counter['risk'] == 2 * role_counter['original_qp']
          and role_counter['exp'] == 2 * role_counter['sqrt'], 'counts', 'original backend call ratios')
        relations = audit(records, index, calls, body, fixed, checks)
        n(result['original_native_model_codec_or_new_target_calls'] == 0
          and body['candidate_model_native_codec_new_target_H_Git_Rust_calls'] == 0
          and result['generator_or_clock_deployment'] is False, 'scope', 'original profile scope')
        for name in ['RESULT.json', 'FULL_RETURN.json', 'READBACK.json', 'SOURCE_BEFORE.json',
                     'SOURCE_AFTER.json', 'SOURCE_MANIFEST.original.json', 'REQUEST.json', 'ENVIRONMENT.json',
                     'FILE_MANIFEST.json']:
            create(out / 'originals' / name, z.read(name))
        create(out / 'ARCHIVE_INVENTORY.json', canonical(inventory))
        create(out / 'SAVED_RELATIONS.json', canonical(pack(relations)))
        create(out / 'SAVED_CHECKS.json', canonical(pack(ordinary)))
        create(out / 'CALL_AND_RECORD_SUMMARY.json', canonical({'counts': counts,
            'events': [{'event': a, 'role': b, 'count': c} for (a, b), c in sorted(events.items())],
            'all_pair_pin_validation': True, 'all_embedded_pin_validation': True,
            'trace_original_pin': declared['TRACE.jsonl'], 'call_original_pin': declared['CALLS.json'],
            'index_original_pin': declared['RECORD_INDEX.json']}))
    final_state = archive_path.stat()
    n(final_state.st_size == initial.st_size and final_state.st_mtime_ns == initial.st_mtime_ns
      and final_state.st_ctime_ns == initial.st_ctime_ns, 'archive', 'original archive unchanged through full audit')
    return {'schema': 'repo-audit.poisson-finite-horizon.saved-readback.v1', 'status': 'PASS',
        'original_job': JOB, 'original_archive': {'path': str(archive_path), **pin},
        'original_control_pins': original_pins, 'normal_streams': streams,
        'archive_members': 53, 'archive_uncompressed_bytes': 24445949,
        'source_manifest_sha256': MANIFEST_SHA, 'source_payload_count': 40,
        'counts': counts, 'typed_decoder_counters': dict(typed_stats),
        'scientific_wall_seconds_original_hex': receipt['wall_seconds_hex'],
        'scientific_wall_seconds_display': float.fromhex(receipt['wall_seconds_hex']),
        'original_usage': result['usage'], 'checks': checks.report(),
        'new_scientific_calls': 0, 'new_risk_QP_Euler_ODE_native_model_codec_target_evaluations': 0,
        'all_saved_values_decoded_not_recomputed': True,
        'scope': ['saved immutable bytes and complete type/reference graph',
                  'same retained witness, I/J and one outside fee',
                  'no independent re-solution of local oracle or policy ODE',
                  'new absorbing-Poisson profile on two exposed development rows',
                  'immediate Stop excluded from original ODE control set']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-root', type=Path, required=True)
    parser.add_argument('--frozen-source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=False)
    checks, started = Checks(), time.monotonic()
    if hasattr(sys, 'set_int_max_str_digits'):
        sys.set_int_max_str_digits(12000)
    resource.setrlimit(resource.RLIMIT_CPU, (50, 55))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 << 20, 64 << 20))
    try:
        result = run(args.original_root, args.frozen_source, args.output, checks)
        result['readonly_wall_seconds_hex'] = (time.monotonic() - started).hex()
        result['readonly_max_rss_kib'] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        create(args.output / 'RESULT.json', canonical(result))
        print(canonical({'status': 'PASS', 'original_job': JOB,
                         'predicates': result['checks']['predicates_evaluated'],
                         'source_manifest_sha256': MANIFEST_SHA, 'new_science': 0}).decode(), end='')
        return 0
    except BaseException as error:
        failure = {'status': 'FAILED_READONLY_AUDIT', 'type': type(error).__name__, 'message': str(error),
                   'traceback': traceback.format_exc(), 'checks': checks.report(),
                   'new_scientific_calls': 0, 'readonly_wall_seconds_hex': (time.monotonic() - started).hex()}
        create(args.output / 'FAILURE.json', canonical(failure))
        print(canonical({'status': failure['status'], 'type': failure['type'],
                         'message': failure['message']}).decode(), end='')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
