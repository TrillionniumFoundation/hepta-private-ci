"""Independent root readback of completed C/Rust and source preparation.

No candidate import, compile, model, numerical oracle or gradient execution.
"""
import hashlib
import json
from pathlib import Path
import struct
import zipfile

BASE = Path(__file__).resolve().parent


def read(path):
    return json.loads(Path(path).read_text())


def tool(path):
    v = read(path)
    assert not v.get('isError')
    return v.get('structuredContent') or json.loads(''.join(x['text'] for x in v['content'] if x['type'] == 'text'))


def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}


def write(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n')


def normal(status, logs, job, sizes):
    assert status['job_id'] == logs['job_id'] == job
    assert status['state'] == 'succeeded' and status['exit_code'] == 0
    assert status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed']
    assert not any(status[x] for x in ['automatic_retry', 'cancelled', 'timed_out'])
    streams = {}
    for s, size in zip(['stdout', 'stderr'], sizes):
        p = logs[s]; b = bytes.fromhex(p['bytes_hex'])
        assert len(b) == p['size'] == p['next_offset'] == size
        assert p['offset'] == 0 and p['eof'] is True
        assert status['log_bytes'][s] == {'seen': size, 'stored': size}
        assert status['log_synced'][s] and not status['log_truncated'][s] and status['log_errors'][s] is None
        streams[s] = b
    return streams


def c_review():
    root = BASE / 'root_actor72_actual_c1'
    status, logs = tool(root / 'STATUS_TOOL.original.json'), tool(root / 'LOGS_TOOL.original.json')
    streams = normal(status, logs, '1a2b583302a-d253-38eca', (996, 0))
    originals = {}
    for f in ['CORE_READBACK_TOOL.original.json', 'SCIENCE_READBACK_TOOL.original.json']:
        for item in tool(root / f)['files']:
            b = item['text'].encode()
            assert item['eof'] and pin(b) == {'bytes': item['size'], 'sha256': item['sha256']}
            originals[item['sha256']] = b
    local = list((root / 'originals').glob('*'))
    for p in local:
        assert p.read_bytes() == originals[pin(p.read_bytes())['sha256']]
    assert len(local) == len(originals) == 14
    o = lambda name: read(root / 'originals' / name)
    receipt = o('OUTER_RECEIPT.json')
    assert json.loads(streams['stdout']) == receipt
    assert receipt['passed'] and receipt['error'] is None and receipt['finalization_errors'] == []
    result = o('OUTER_RESULT.json')
    assert result['passed_before_archive'] and result['child']['exit_code'] == 0 and not result['child']['timed_out']
    assert result['error'] is None and result['finalization_errors'] == []
    for label, rec, fname in [('outer', receipt, 'OUTER_ARCHIVE_INFO_TOOL.original.json'),
            ('science', o('science.RECEIPT.json'), 'SCIENCE_ARCHIVE_INFO_TOOL.original.json')]:
        info = tool(root / fname)
        archive = rec['archive']
        assert {'bytes': info['size'], 'sha256': info['sha256']} == archive['archive_record']
        assert archive['preservation_passed'] and archive['full_member_sha_and_eof_crc_checked']
        assert archive['errors'] == [] and archive['within_fixed_cap']
    proc, kernel, rb, close = [o(x) for x in ['PROCESS.json', 'KERNEL_RESULT.original.json',
        'CONSUMER_COMPLETE_READBACK.json', 'CLOSE_RETURN.original.json']]
    assert proc['status'] == 'PASSED' and proc['error'] is None and proc['finalization_errors'] == []
    assert proc['actual_counts'] == o('ACTUAL_COUNTS.json')['counts']
    expected = {'actor72_actor': 5, 'actor72_context_ce': 1, 'actor72_floor_pullback': 5,
        'actor72_merge_parameter_bars': 1, 'actor72_moment_log': 1, 'actor72_path_ce': 1,
        'actor72_path_mass': 1, 'fixed_event_log': 20}
    assert kernel['actual_trace_counts'] == {k: {'requested': v, 'returned': v, 'exceptions': 0} for k, v in expected.items()}
    assert kernel['actual_trace_counts'] == proc['actual_counts']['trace']
    assert kernel['new_named_calls'] == sum(expected.values()) == 35
    assert kernel['actual_capture_count'] == rb['captures_read'] == len(rb['captures']) == 72
    assert rb['passed'] and rb['all_cache_and_72_parameter_bar_words_equal']
    assert not kernel['recursive_NDU_computed'] and not kernel['derivative_FD_qualification_performed']
    assert kernel['parameter_updates'] == kernel['new_encoder_physics_head_codec_target_C0_model_VJP_FD'] == 0
    scientific_result = o('RESULT.json')
    assert scientific_result['source_manifest_sha256'] == '8b6d01faf34bcc445998721fae66f702ef3f8ab842711d1160fc6d8cc0dfe2f6'
    assert scientific_result['published_commit'] == 'e3e707e0fbd0faead25a2484d099adc43a6e2995'
    assert scientific_result['original_G_status'] == 'FAILED' and scientific_result['evidence_is_composed']
    assert scientific_result['kernel_file'] == pin((root / 'originals/KERNEL_RESULT.original.json').read_bytes())
    assert close['captures_durable'] == close['captures_recorded'] == 72
    assert close['events_durable'] == close['events_recorded'] == 2
    assert close['frontier']['durable_frames'] == close['frontier']['completed_frames'] == 74
    assert close['status'] == 'ACKNOWLEDGED_COMPLETE' and close['error'] is None
    assert close['frontier']['closed'] and not close['frontier']['poisoned']
    assert not close['pending_capture_names'] and not close['pending_content_records']
    result_out = {'schema': 'ndu.actor72.C.root-metadata-review.v1', 'passed': True,
        'normal_job_id': status['job_id'], 'complete_stream_bytes': [996, 0],
        'small_originals_read_in_full': len(local), 'named_actual_returns': 35,
        'saved_captures': 72, 'saved_events': 2, 'durable_frames': 74,
        'outer_archive': receipt['archive']['archive_record'],
        'science_archive': o('science.RECEIPT.json')['archive']['archive_record'],
        'external_CE': kernel['external_ce'], 'parameter_bar_shapes': kernel['parameter_bars'],
        'fresh_root_metadata_and_file_hashes': True,
        'complete_frame_payload_verification': 'Separate independent C read-only audit required; this root pass verifies full small originals, terminal, counts, source binding and archive identities.',
        'FD_or_recursive_NDU_or_quality_improvement_claimed': False,
        'original_G_failed_preserved': True, 'new_scientific_calls': 0}
    write(root / 'ROOT_ACTUAL_METADATA_REVIEW.json', result_out)
    return result_out


def rust_review():
    root = BASE / 'root_rust_actual_review_v1'
    supplied = BASE / 'runtime_hia_main_real_types_compile_v1'
    streams = normal(tool(root / 'STATUS_TOOL.original.json'), tool(root / 'LOGS_TOOL.original.json'),
                     '1a2b577fbed-d253-38c46', (247, 0))
    ret = json.loads(streams['stdout'])
    assert ret['passed'] and ret['finalization_errors'] == []
    original_zip = supplied / 'COMPILATION_EVIDENCE.original.zip'
    raw = original_zip.read_bytes(); zpin = pin(raw)
    info = tool(root / 'ARCHIVE_INFO_TOOL.original.json')
    assert zpin == {'bytes': info['size'], 'sha256': info['sha256']}
    assert zpin['sha256'] == 'd552336cbcb42177cdec3c70228ed94dcf80e6eb3d0574ce0453dea71afde779'
    eocd = raw.rfind(b'PK\x05\x06')
    assert eocd >= 0 and eocd + 22 + struct.unpack_from('<H', raw, eocd + 20)[0] == len(raw)
    verified = []
    with zipfile.ZipFile(original_zip) as z:
        names = z.namelist(); assert len(names) == len(set(names)) == 87
        manifest = json.loads(z.read('EVIDENCE_FILE_MANIFEST.json'))
        rows = {x['name']: x for x in manifest['members']}
        assert set(names) == set(rows) | {'EVIDENCE_FILE_MANIFEST.json'}
        for n in names:
            b = z.read(n)
            if n in rows: assert pin(b) == {k: rows[n][k] for k in ['bytes', 'sha256']}
            verified.append({'name': n, **pin(b)})
        pinned = json.loads(z.read('source/PINNED_SOURCE_MANIFEST.json'))
        assert pinned['commit'] == '26eb2d635916be55600fdd1c47cc4d07d24e2805'
        for p in pinned['members']:
            b = z.read('source/pinned_main/' + p['path'])
            assert pin(b) == {k: p[k] for k in ['bytes', 'sha256']}
            assert hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest() == p['git_blob']
        result = json.loads(z.read('run_v1/RESULT.json'))
        assert ret['result']['sha256'] == pin(z.read('run_v1/RESULT.json'))['sha256']
        assert result['passed'] and result['error'] is None and result['finalization_errors'] == []
        assert result['result']['cargo_test']['exit_code'] == 0
        tests = z.read('run_v1/CARGO_TEST.stdout.original').decode()
        assert 'test result: ok. 10 passed; 0 failed' in tests
        assert 'running 10 tests' in tests
        source = z.read('source/new_source/interface_contract.rs').decode()
        assert source.count('#[test]') == 10
        for n in ['research_contract.rs', 'runtime_envelope.rs']:
            assert z.read('source/proposal/' + n) == (BASE / 'runtime_hia_main_integration_v2/proposal' / n).read_bytes()
    peer = read(supplied / 'LOCAL_CONTROLS_REVIEW.json')
    assert len(peer['checks']) == 174 and all(x['passed'] for x in peer['checks'])
    result_out = {'schema': 'hepta.real-types.root-complete-review.v1', 'passed': True,
        'normal_job_id': '1a2b577fbed-d253-38c46', 'normal_stream_bytes': [247, 0],
        'archive': zpin, 'members_read_to_EOF_with_CRC_SHA': verified,
        'actual_contract_tests': 10, 'peer_original_checks': 174,
        'full_real_type_crate_originals_verified': len(pinned['members']),
        'original_rust_proposals_unchanged': True, 'new_compiles_or_science': 0,
        'full_main_CI_or_numeric_worker_claimed': False,
        'wrong_initial_archive_locator_preserved': 'WRONG_PATH_INFO_TOOL.original.json'}
    write(root / 'ROOT_COMPLETE_REVIEW.json', result_out)
    return {'passed': True, 'members': 87, 'tests': 10}


def prep_review():
    root = BASE / 'root_oracle_v2_review'
    streams = normal(tool(root / 'PREPARE_STATUS_TOOL.original.json'), tool(root / 'PREPARE_LOGS_TOOL.original.json'),
                     '1a2b58cda5a-d253-390ab', (191, 0))
    ret = json.loads(streams['stdout'])
    got = tool(root / 'PREPARE_FILES_TOOL.original.json')['files'][0]
    raw = got['text'].encode()
    assert pin(raw) == ret['static_report'] == {'bytes': got['size'], 'sha256': got['sha256']}
    report = json.loads(raw)
    source = read(root / 'ROOT_SOURCE_REVIEW.json')
    assert report['members'] == source['members'] and report['passed']
    assert report['candidate_imports'] == report['scientific_calls'] == 0
    (root / 'STATIC_SOURCE_READBACK.original.json').write_bytes(raw)
    write(root / 'ROOT_PREPARATION_REVIEW.json', {'passed': True, 'normal_job_id': '1a2b58cda5a-d253-390ab',
        'normal_stream_bytes': [191, 0], 'all_12_source_members_equal': True,
        'candidate_imports': 0, 'scientific_calls': 0, 'static_report': pin(raw)})
    return {'passed': True, 'members': 12}


if __name__ == '__main__':
    import sys
    selected = {'c': c_review, 'rust': rust_review, 'prep': prep_review}[sys.argv[1]]
    print(json.dumps(selected(), ensure_ascii=False))
