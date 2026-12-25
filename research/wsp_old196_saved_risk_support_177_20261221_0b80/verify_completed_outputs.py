"""Read only saved original H evidence, manifest chunks and aggregate bytes."""
from pathlib import Path
import base64
import hashlib
import json

ROOT = Path(__file__).resolve().parent
EX = ROOT / 'execution'
OUT = ROOT / 'downloaded_output'


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def original(name):
    value = json.loads((EX / name).read_bytes())
    return value.get('structuredContent') or json.loads(next(
        item['text'] for item in value['content'] if item['type'] == 'text'))


def main():
    info = original('OUTPUT_MANIFEST_FILE_INFO.json')
    chunks = []
    for offset in (0,65536):
        row = original(f'OUTPUT_MANIFEST_CHUNK_{offset}.json')
        body = base64.b64decode(row['data_base64'], validate=True)
        assert row['path'] == info['path'] and row['version'] == info['version']
        assert row['offset'] == offset and row['next_offset'] == offset + len(body)
        assert hashlib.sha256(body).hexdigest() == row['chunk_sha256']
        assert row['eof'] == (row['next_offset'] == info['size'])
        chunks.append(body)
    manifest_raw = b''.join(chunks)
    assert pin(manifest_raw) == dict(bytes=info['size'],sha256=info['sha256'])
    with (OUT / 'OUTPUT_MANIFEST.json').open('xb') as handle:
        handle.write(manifest_raw)
    rows = json.loads(manifest_raw)
    manifest = {r['name']:{k:r[k] for k in ('bytes','sha256')} for r in rows}
    names = {'START.json','SYNTHETIC_QUALIFICATION.json','MODEL_IDENTITIES.json','ARRAY_SCHEMA.json',
             'CASE_INDEX.json','INPUT_READ_LOG.json','RESULT.json','OPEN_ACCOUNTING.json'}
    names.update(f'development_{i:03d}_{suffix}' for i in range(177)
                 for suffix in ('FLAGS.u8','SUPPORT.u8','SUMMARY.json'))
    assert len(rows) == len(manifest) == 539 and set(manifest) == names
    response = original('OUTPUT_AGGREGATE_READ_RESPONSE.json')
    assert response['truncated'] is False and len(response['files']) == 4
    for row in response['files']:
        raw = row['text'].encode()
        name = row['path'].rsplit('/',1)[-1]
        assert row['eof'] and pin(raw) == dict(bytes=row['size'],sha256=row['sha256']) == manifest[name]
        assert (OUT/name).read_bytes() == raw
    protocol_raw = (ROOT/'PROTOCOL_FROZEN.json').read_bytes()
    protocol = json.loads(protocol_raw)
    request = json.loads((EX/'ORIGINAL_AUDIT_REQUEST.json').read_bytes())
    start = original('ORIGINAL_AUDIT_START.json')
    job = start['job']
    assert start['reused'] is False and job['id'] == '1a29d12c076-d253-92e6'
    assert job['args'] == request['args'] and job['executable'] == request['executable']
    assert job['cwd'] == request['cwd'] == protocol['remote_root']
    assert job['idempotency_key'] == request['idempotency_key'] == protocol['event']
    assert job['args'][-1] == pin(protocol_raw)['sha256']
    status, logs = original('ORIGINAL_AUDIT_STATUS_01.json'), original('ORIGINAL_AUDIT_LOG_READ_01.json')
    assert status['job_id'] == logs['job_id'] == job['id'] and status['state'] == 'succeeded' and status['exit_code'] == 0
    assert all(status[k] for k in ('output_durable','output_complete','terminal_publication_confirmed'))
    assert not any(status[k] for k in ('timed_out','cancelled','automatic_retry'))
    for stream in ('stdout','stderr'):
        row = logs[stream]; raw = bytes.fromhex(row['bytes_hex'])
        assert raw == row['text'].encode() and row['offset'] == 0 and row['eof']
        assert len(raw) == row['size'] == row['next_offset'] == status['log_bytes'][stream]['seen'] == status['log_bytes'][stream]['stored']
        assert status['log_synced'][stream] and not status['log_truncated'][stream] and status['log_errors'][stream] is None
    assert logs['stderr']['size'] == 0
    terminal = json.loads(logs['stdout']['text'])
    assert terminal['event'] == protocol['event'] and terminal['CPU_after_fsync'] < 30 and terminal['wall_after_fsync'] < 45
    assert terminal['output_bytes_including_lock'] == sum(x['bytes'] for x in rows) + len(manifest_raw) + len(protocol_raw)
    result = json.loads((OUT/'RESULT.json').read_bytes())
    beginning = json.loads((OUT/'START.json').read_bytes())
    qualification = json.loads((OUT/'SYNTHETIC_QUALIFICATION.json').read_bytes())
    assert result['complete'] and result['event'] == protocol['event'] == beginning['event']
    assert beginning['protocol_sha256'] == pin(protocol_raw)['sha256'] and beginning['sources'] == protocol['sources']
    assert qualification == result['synthetic_qualification'] and qualification['complete']
    assert beginning['initial_allowed_actual_input_files'] == qualification['actual_inputs_read'] == 0
    assert result['counts']['actual_input_bytes_read'] == protocol['input_accounting']['total_actual_read_bytes']
    record = dict(complete=True,scope='saved evidence/byte/axis checks only; no target import or science rerun',
        original_job_id=job['id'],original_request_digest=job['request_digest'],same_original_durable0=True,
        original_stdout_bytes=logs['stdout']['size'],original_stderr_bytes=0,
        protocol=pin(protocol_raw),result=manifest['RESULT.json'],output_manifest=pin(manifest_raw),
        output_files=540,manifest_listed_files=539,all_expected_output_names_present=True,
        local_aggregate_files_full_byte_equal=4,complete_original_logs=True,
        full_remote_payload_hashes_checked_in_this_local_step=False,
        archive_pending_full_member_hash_verification=True,terminal_snapshots=terminal)
    data=(json.dumps(record,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode()
    with (EX/'COMPLETION_ADMISSION.json').open('xb') as handle:
        handle.write(data)
    print(data.decode())


if __name__ == '__main__':
    main()
