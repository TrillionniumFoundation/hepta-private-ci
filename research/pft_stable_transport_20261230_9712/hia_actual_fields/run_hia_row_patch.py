"""Apply and exactly undo sealed scorer-row candidates through native HIA.

This uses an isolated in-process domain service and its owned native worker.
It does not invoke the installed MCP transport or write a model checkpoint.
The candidate manifest binds every exported row, including F16-to-F32 reloads.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import sqlite3
import struct
import sys
import time

import numpy as np


PROGRAM_SHA = '71b61f0b1e3b99183e7543f688ea76056ef1d58e0ffff5fc01cbb32b8bf61e7d'
CLIENT_SHA = '6c3cc066fec04a9a70963c0c974c14a81af73a5dc3a21ae295cfd9dbaab05dbd'
TRANSPORT_SHA = '86c100d949c1740f040e2aa3759b2709a0e5fb153a6c9860931fc67720e06dc4'
FIXTURE_SHA = '5d149e3773618b5d0a160cfa6bce615c8df512e0cb36f852634f7bdbf23daa5c'


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def need(condition, message):
    if not condition:
        raise AssertionError(message)


def save(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n').encode()
    with path.open('xb') as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return identity(raw)


def pack_patch(words, records):
    return b'P321' + struct.pack('<II', len(records), words) + b''.join(struct.pack('<III', *r) for r in records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source-root', 'manifest', 'input', 'candidates', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    started, cpu = time.monotonic(), time.process_time()
    spec_raw = args.manifest.read_bytes()
    spec = json.loads(spec_raw)
    need(spec['schema'] == 'hepta.hia.row_patch.binding.v1', 'Unknown binding schema')
    original_input, original_candidates = args.input.read_bytes(), args.candidates.read_bytes()
    need(identity(original_input) == spec['input'], 'Original input changed')
    need(identity(original_candidates) == spec['candidates'], 'Candidate archive changed')
    need(1 <= len(spec['rows']) <= 4, 'Expected every available row/profile, at most four')
    names = [r['name'] for r in spec['rows']]
    need(len(names) == len(set(names)), 'Duplicate candidate name')
    need(all(isinstance(n, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}', n) for n in names), 'Unsafe candidate name')
    with np.load(args.input, allow_pickle=False) as source, np.load(args.candidates, allow_pickle=False) as candidates:
        base = source['base_w1']
        need(base.shape == (768, 768), 'Wrong original body shape')
        rows = []
        for row in spec['rows']:
            index = row['row_index']
            need(type(index) is int and 4 <= index < 768, 'Row outside declared support')
            value = candidates[row['npz_key']]
            need(row['storage_dtype'] in ('float32', 'float16'), 'Storage profile outside protocol')
            need(value.shape == (768,) and str(value.dtype) == row['storage_dtype'], 'Stored row contract changed')
            old = np.asarray(base[index], dtype='<f4').tobytes()
            new = np.asarray(value, dtype='<f4').tobytes()
            need(identity(old) == row['original_f32'] and identity(new) == row['reloaded_f32'], 'Row bytes changed')
            old_words, new_words = struct.unpack('<768I', old), struct.unpack('<768I', new)
            records = [(i, a, b) for i, (a, b) in enumerate(zip(old_words, new_words)) if a != b]
            need(records, 'Actual candidate has no changed row words')
            rows.append((row, old, new, records))
    root = args.source_root.resolve(strict=True)
    paths = {'program': root / 'examples/hia_f32_patch/patch_f32.hepta',
             'client': root / 'tools/hia_agent_native_qualification.py',
             'transport': root / 'tools/hia_agent_native_transport.py',
             'fixture': root / 'examples/hia_f32_patch/SYNTHETIC_FIXTURE.json'}
    for name, wanted in [('program', PROGRAM_SHA), ('client', CLIENT_SHA), ('transport', TRANSPORT_SHA), ('fixture', FIXTURE_SHA)]:
        need(identity(paths[name].read_bytes())['sha256'] == wanted, 'Pinned HIA source changed: ' + name)
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(root / 'tools'))
    module_spec = importlib.util.spec_from_file_location('hia_agent_native_qualification', paths['client'])
    client_module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(client_module)
    from hepta.hia_agent_service import HIAAgentService
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    private = out / 'private'
    private.mkdir(mode=0o700)
    save(private / 'BINDING.private.json', spec_raw)
    journal = (private / 'OWNED_CALLS.private.jsonl').open('xb')
    os.fchmod(journal.fileno(), 0o600)
    service, owner = None, None
    report = {'schema': 'hepta.hia.actual_row_patch.v1', 'status': 'running',
              'source_sha256': identity(Path(__file__).read_bytes())['sha256'],
              'binding': identity(spec_raw), 'input': identity(original_input),
              'candidates': identity(original_candidates), 'row_cases': [],
              'mode': 'in_process_domain_service_with_owned_native_worker',
              'model_forward_calls': 0, 'live_checkpoint_modified': False,
              'model_quality_evaluated_here': False, 'installed_mcp_route_claimed': False}

    def record(value):
        journal.write((json.dumps(value, sort_keys=True) + '\n').encode())
        journal.flush()
        os.fsync(journal.fileno())

    def deadline(_signal, _frame):
        raise TimeoutError('120 second HIA mechanism replay limit')

    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(120)
    try:
        service = HIAAgentService(private / 'state', artifact_roots=(str(private),))
        client = client_module.ToolClient(service.call, validate=True, journal=record)
        session = client_module.Session(client, prefix='pft9712-row-patch/requests')
        fixtures = json.loads(paths['fixture'].read_bytes())['cases']
        labels = ['first_and_last', 'late_preimage_mismatch', 'late_new_quiet_nan']
        controls = [next(case for case in fixtures if case['label'] == label) for label in labels]
        workload = {'schema': 'hepta.hia.agent.workload.v2',
                    'foreign_buffer_exports': [{'function': 'patch_f32', 'max_buffer_bytes': 131072}],
                    'cases': [{'function': 'patch_f32', 'arguments': [{'bytes_hex': c['patch_hex']}, {'bytes_hex': c['payload_hex']}],
                               'expected': {'status': 'returned', 'values': [c['status']]}} for c in controls],
                    'warmup_iterations': 0, 'repetitions': 1}
        session.freeze(workload, budget={'max_candidates': 1, 'max_total_wall_ms': 60000, 'max_native_wall_ms': 5000})
        candidate = session.import_program(paths['program'].read_text(), format='hia-asm.v1')
        checked = session.verify(candidate)
        build = session.emit(candidate, receipts=[checked['verification_receipt']])
        encoding = session.encoding(candidate, build)
        need(all(c['status'] == 'proved' for c in encoding['checks']), 'Encoding checks incomplete')
        receipts = [checked['verification_receipt'], encoding['verification_receipt']]
        evaluation = session.evaluate(build, build, receipts=receipts)
        need(evaluation['outcome'] == 'unchanged' and evaluation['termination_confirmed'] and evaluation['planned_workload_complete'], 'Synthetic qualification incomplete')
        slot = 'pft9712-row-patch/private-operator'
        adoption = client.result('hia_adopt', session.arguments(target_slot=slot,
            expected_current={'generation': '0', 'epoch': '0'}, candidate_artifact=build['native_artifact'],
            evaluation_receipt=evaluation['evaluation_receipt'], verification_receipts=receipts))
        owner = service.owned_slot_leases('pft9712-row-patch/owner', {'binding': identity(spec_raw), 'adoption': adoption['current']})
        owner.acquire('patch', slot, expected_generation=adoption['current']['generation'], expected_artifact=adoption['active_artifact'])

        def invoke(key, patch, before, wanted_code, wanted_bytes):
            response = owner.invoke('patch', key, 'patch_f32', [{'bytes_hex': patch.hex()}, {'bytes_hex': before.hex()}])
            need(response['status'] == 'returned' and response['termination_confirmed'] and response['values'] == [wanted_code], 'Native result mismatch: ' + key)
            need([(b['argument'], b['kind']) for b in response['buffers']] == [(0, 'readbuf'), (1, 'mutbuf')], 'Buffer ABI changed')
            actual_patch, after = [service.store.get(b['artifact'])[0] for b in response['buffers']]
            need(actual_patch == patch and after == wanted_bytes, 'Native output bytes mismatch: ' + key)
            if wanted_code:
                need(after == before, 'Rejected request partially wrote row')
            return after, {'key': key, 'code': wanted_code, 'before': identity(before), 'after': identity(after), 'byte_exact': True}

        for row, before, after, records in rows:
            name = row['name']
            patch = pack_patch(768, records)
            inverse = pack_patch(768, [(i, b, a) for i, a, b in records])
            save(private / (name + '.patch.bin'), patch)
            save(private / (name + '.inverse.bin'), inverse)
            staged, first = invoke(name + '/stage', patch, before, 0, after)
            _, stale = invoke(name + '/stale-stage', patch, staged, 13, staged)
            restored, undo = invoke(name + '/inverse', inverse, staged, 0, before)
            _, stale_undo = invoke(name + '/stale-inverse', inverse, restored, 13, restored)
            save(private / (name + '.staged.f32'), staged)
            save(private / (name + '.restored.f32'), restored)
            report['row_cases'].append({'name': name, 'row_index': row['row_index'], 'storage_dtype': row['storage_dtype'],
                'reloaded_dtype': 'float32', 'changed_words': len(records), 'word_count': 768,
                'steps': [first, stale, undo, stale_undo], 'exact_rollback': restored == before})
        count = service.store.db.execute('SELECT COUNT(*) FROM hia_owned_lease_calls_v1').fetchone()[0]
        need(count == 4 * len(rows), 'Owned call count changed')
        closed = owner.close()
        need(closed['closed'], 'Owner not closed')
        owner = None
        active = service.store.db.execute('SELECT COUNT(*) FROM leases WHERE active=1').fetchone()[0]
        need(active == 0, 'Active lease remains')
        image = session.read(build['native_artifact'])
        save(private / 'patch_f32.so', image)
        with sqlite3.connect(private / 'owned_state.sqlite') as snapshot:
            service.store.db.backup(snapshot)
        need(args.input.read_bytes() == original_input and args.candidates.read_bytes() == original_candidates, 'Original input files changed')
        report.update(status='passed', owned_native_calls=count, active_leases=active,
                      formal_workload_cases=3, native_image=identity(image), hia_program=identity(paths['program'].read_bytes()),
                      installation=service.identities, source_files_unchanged=True,
                      every_available_exported_candidate_in_manifest_replayed=True)
    except BaseException as error:
        report.update(status='failed', error_type=type(error).__name__, error=str(error))
        raise
    finally:
        signal.alarm(0)
        cleanup_errors = []
        if owner is not None:
            try:
                owner.close()
            except BaseException as error:
                cleanup_errors.append({'stage': 'owner.close', 'type': type(error).__name__, 'error': str(error)})
        if service is not None:
            try:
                service.close()
            except BaseException as error:
                cleanup_errors.append({'stage': 'service.close', 'type': type(error).__name__, 'error': str(error)})
        if cleanup_errors:
            report.update(status='failed', cleanup_errors=cleanup_errors)
        journal.close()
        report.update(wall_seconds=time.monotonic() - started, cpu_seconds=time.process_time() - cpu)
        save(out / 'HIA_ROW_PATCH_RESULT.json', report)
        print(json.dumps({k: report.get(k) for k in ['status', 'owned_native_calls', 'active_leases', 'wall_seconds', 'error']}, allow_nan=False))
    if report['status'] != 'passed':
        raise RuntimeError('Native HIA replay or cleanup failed; inspect the saved result')


if __name__ == '__main__':
    main()
