"""Read original saved measurements; no HIA, model or native execution."""
import base64
import hashlib
import json
from pathlib import Path
import sys
import time
import zipfile

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def verify(archive_path):
    started = time.monotonic()
    raw_archive = Path(archive_path).read_bytes()
    assert len(raw_archive) == 4098577
    assert sha(raw_archive) == '9641062739ab62a8ecf7d1553b72b11cc07f4aa07e9110c305814e06fe6c93cb'
    with zipfile.ZipFile(archive_path) as z:
        raw = z.read('closed_original/capture/measurements.private.json')
        assert len(raw) == 6607290
        assert sha(raw) == '6294c09abcd027da5c9ffc4e23ad597441476252d0ef452d2fe1286f89f4296b'
        a = json.loads(raw)
        raw_panel = z.read('preparation/NUMERIC_PANEL.json')
        assert sha(raw_panel) == 'ccf2481c6e50a82faabba638269328fc497e039c1c507a299c223e171923e8d9'
        panel = json.loads(raw_panel)
        raw_oracle = z.read('preparation/INDEPENDENT_ORACLE_CAPSULE.json')
        assert sha(raw_oracle) == 'd8b06772203664aaf6139de22466b9b4112c2e6257f46d749f50e17b9bd00207'
        oracle = json.loads(raw_oracle)
    assert len(a['observations']) == len(panel['cases']) == a['planned_cases'] == 24
    assert a['planned_workload_complete'] is True
    core = 'bcd4d1fddae6153427e2e1a615d929a1faa089f091f714f376c8247234c38974'
    elf = '7871056c5f0d6e5b8fac35232dd7e160582c04daa6348b47328d16473c9deb20'
    for kind, digest in [('reference_runs', core), ('native_runs', elf)]:
        for role in ['baseline', 'candidate']:
            r = a[kind][role]
            if kind == 'native_runs':
                assert r['traps'] == []
                r = r['normal']
            assert r['returncode'] == 0 and r['started'] and r['termination_confirmed']
            q = r['report']
            assert q['artifact_sha256'] == digest and q['complete']
            assert q['completed_cases'] == q['planned_cases'] == len(q['observations']) == 24
            assert q['warmup'] == 0 and q['repetitions'] == 1
    rows = []
    for i, p in enumerate(panel['cases']):
        o = a['observations'][i]
        assert o['index'] == i and o['function'] == 'pred_count_step_v1'
        args = [bytes.fromhex(x['bytes_hex']) for x in o['arguments']]
        assert len(args) == 3 and int.from_bytes(args[2][8:12], 'little') == 1
        assert [{'bytes': len(x), 'sha256': sha(x)} for x in args] == p['initial_arguments']
        if i < 8:
            ref = oracle['cases'][i]
            assert ref['id'] == p['id']
            frame = base64.b64decode(ref['expected']['content'], validate=True)
            assert {'bytes': len(frame), 'sha256': sha(frame)} == p['expected_output']
        else:
            assert all(b['byte_length'] == len(args[j]) and b['sha256'] == sha(args[j]) for j, b in enumerate(p['expected_buffers']))
        for role in ['baseline', 'candidate']:
            for suffix, kind in [('vm', 'reference_runs'), ('native', 'native_runs')]:
                r = o[role + '_' + suffix]
                assert r['status'] == 'returned' and r['values'] == [p['return_code']]
                assert r['buffers'] == p['expected_buffers']
                batch = a[kind][role]
                if suffix == 'native':
                    batch = batch['normal']
                    assert r['mismatch'] is False
                    assert batch['buffer_snapshots'][i] == {'case': i, 'buffers': p['expected_buffers']}
                else:
                    ledger = r['ledger']
                    assert ledger['program_sha256'] == ledger['input_sha256'] == core
                    assert 0 <= ledger['steps'] <= 1290000 and ledger['word_bits'] == 64
                    assert ledger['external_buffers']['distinct_roots'] == 3
                    assert ledger['external_buffers']['byte_length'] == sum(map(len, args))
                    assert all(v == 0 for v in ledger['resources'].values())
                    if i < 8:
                        assert ledger['steps'] == p['source_derived_success_steps']
                assert batch['report']['observations'][i] == r
        rows.append({'id': p['id'], 'code': p['return_code'], 'baseline_ticks': o['baseline_vm']['ledger']['steps'], 'candidate_ticks': o['candidate_vm']['ledger']['steps']})
    return {'schema': 'hepta.pred-count.root-raw-review.v1', 'accepted': True, 'source_measurement_bytes': 6607290, 'cases': rows, 'initial_input_buffers_verified': 72, 'complete_output_digest_records_verified': 288, 'original_reference_calls': 48, 'original_native_calls': 48, 'actual_returned_frame_bytes_decoded': False, 'HIA_calls_added': 0, 'native_calls_added': 0, 'owner_calls_added': 0, 'elapsed_seconds': time.monotonic() - started}

if __name__ == '__main__':
    result = verify(sys.argv[1])
    with Path(sys.argv[2]).open('x') as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write('\n')
    print(json.dumps({'accepted': result['accepted'], 'cases': len(result['cases']), 'buffer_digest_records': result['complete_output_digest_records_verified'], 'scientific_reruns': 0}))
