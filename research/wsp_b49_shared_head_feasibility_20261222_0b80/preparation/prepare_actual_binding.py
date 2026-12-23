"""Only bind saved successful synthetic bytes; import no scientific target."""
from pathlib import Path
import difflib
import hashlib
import json
import os

ROOT = Path(__file__).absolute().parent


def pin(path):
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode()


def tool(value):
    return value.get('structuredContent') or json.loads(''.join(
        x['text'] for x in value['content'] if x['type'] == 'text'))


def main():
    review = ROOT/'source_review_v1'
    execution = ROOT/'synthetic_execution_v1'
    output = execution/'downloaded_output'
    original = (review/'REAL_PROTOCOL_DRAFT.json').read_bytes()
    protocol = json.loads(original)
    assert protocol['status'] == 'DRAFT_AWAITING_REVIEW'
    assert protocol['execution_authorized'] is False
    assert protocol['synthetic_qualification'] is None
    for name, expected in protocol['source_files'].items():
        assert pin(review/name) == pin(ROOT/name) == expected
    qprotocol = json.loads((ROOT/'SYNTHETIC_PROTOCOL_FROZEN.json').read_bytes())
    assert qprotocol['source_files'] == protocol['source_files']
    assert qprotocol['resources'] == protocol['resources']
    status, logs = map(tool, json.loads((execution/'H_ORIGINAL_TERMINAL.json').read_bytes()))
    assert status['job_id'] == logs['job_id'] == '1a29e88e763-d253-b73a'
    assert status['state'] == 'succeeded' and status['exit_code'] == 0
    assert status['output_complete'] and status['output_durable']
    assert not status['timed_out'] and not status['cancelled']
    for channel in ('stdout', 'stderr'):
        row = logs[channel]
        raw = bytes.fromhex(row['bytes_hex'])
        assert raw == row['text'].encode() and row['offset'] == 0 and row['eof']
        assert row['next_offset'] == row['size'] == len(raw)
        assert len(raw) == status['log_bytes'][channel]['seen'] == status['log_bytes'][channel]['stored']
        assert status['log_synced'][channel] and not status['log_truncated'][channel]
    assert logs['stderr']['size'] == 0
    response = json.loads(logs['stdout']['text'])
    result = json.loads((output/'RESULT.json').read_bytes())
    seal = json.loads((output/'PHASE_SEAL.json').read_bytes())
    assert result['complete'] and result['analysis']['passed'] and seal['complete']
    assert result['protocol_sha256'] == pin(ROOT/'SYNTHETIC_PROTOCOL_FROZEN.json')['sha256']
    assert pin(output/'RESULT.json') == {k:response['result'][k] for k in ('bytes','sha256')}
    assert pin(output/'PHASE_SEAL.json') == {k:response['seal'][k] for k in ('bytes','sha256')}
    for row in seal['files']:
        assert pin(output/row['name']) == {k:row[k] for k in ('bytes','sha256')}
    expected = json.loads((review/'metadata/ORIGINAL_NUMERIC_PROFILE.json').read_bytes())
    assert json.loads((output/'NUMERIC_PROFILES.json').read_bytes()) == [expected, expected]
    remote = protocol['root']
    protocol['synthetic_qualification'] = {
        'job_id': status['job_id'],
        'protocol': {'path': remote+'/SYNTHETIC_PROTOCOL_FROZEN.json',
                     **pin(ROOT/'SYNTHETIC_PROTOCOL_FROZEN.json')},
        'result': {'path': remote+'/synthetic_once/RESULT.json', **pin(output/'RESULT.json')},
        'seal': {'path': remote+'/synthetic_once/PHASE_SEAL.json', **pin(output/'PHASE_SEAL.json')},
        'profiles': {'path': remote+'/synthetic_once/NUMERIC_PROFILES.json', **pin(output/'NUMERIC_PROFILES.json')},
        'terminal': {'path': remote+'/metadata/SYNTHETIC_H_ORIGINAL_TERMINAL.json',
                     **pin(execution/'H_ORIGINAL_TERMINAL.json')},
    }
    protocol['status'] = 'READY_FOR_FINAL_REVIEW'
    ready = encode(protocol)
    diff = ''.join(difflib.unified_diff(original.decode().splitlines(True),
        ready.decode().splitlines(True), fromfile='original/REAL_PROTOCOL_DRAFT.json',
        tofile='bound/REAL_PROTOCOL_READY.json')).encode()
    out = ROOT/'actual_binding_review_v1'
    out.mkdir(mode=0o700)
    items = {
        'REAL_PROTOCOL_READY.json': ready,
        'QUALIFICATION_BINDING.diff': diff,
        'SYNTHETIC_H_ORIGINAL_TERMINAL.json': (execution/'H_ORIGINAL_TERMINAL.json').read_bytes(),
        'SYNTHETIC_FULL_READBACK.json': (execution/'FULL_READBACK.json').read_bytes(),
    }
    for name, raw in items.items():
        with (out/name).open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    index = {'scope':'saved successful qualification binding only; no real execution',
             'original_draft':pin(review/'REAL_PROTOCOL_DRAFT.json'),
             'ready':pin(out/'REAL_PROTOCOL_READY.json'), 'diff':pin(out/'QUALIFICATION_BINDING.diff'),
             'identical_source_files':protocol['source_files'], 'input_index':protocol['input_index'],
             'synthetic_qualification':protocol['synthetic_qualification'],
             'only_changed_fields':['status','synthetic_qualification'],
             'execution_authorized':False, 'scientific_targets_imported_or_executed':0}
    with (out/'REVIEW_INDEX.json').open('xb') as stream:
        stream.write(encode(index)); stream.flush(); os.fsync(stream.fileno())
    print(json.dumps({'ready':index['ready'],'diff':index['diff'],
        'index':pin(out/'REVIEW_INDEX.json'),'source_files':len(protocol['source_files']),
        'scientific_targets_imported_or_executed':0},sort_keys=True))


if __name__ == '__main__':
    main()
