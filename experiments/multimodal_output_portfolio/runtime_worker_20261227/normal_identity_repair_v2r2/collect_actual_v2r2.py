"""Extract only previously returned tool originals; no candidate imports or calls."""
import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
ART = BASE / 'artifacts'
OUT = BASE / 'actual_v2r2'
REMOTE = '/home/qian-qi/work/ndu-numeric-dispatch-profile-29c21622-20261226-v2/'

def digest(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def parse(raw):
    def pairs(xs):
        result = {}
        for k, v in xs:
            if k in result:
                raise ValueError('Duplicate JSON key: ' + k)
            result[k] = v
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def put(name, raw):
    p = OUT / name
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        if p.read_bytes() != raw:
            raise ValueError('Existing original differs: ' + name)
    else:
        with p.open('xb') as f:
            f.write(raw)
    if p.read_bytes() != raw:
        raise OSError('Original readback differs: ' + name)
    return {'local_path': str(p), **digest(raw)}

def tool_texts(path):
    value = parse(path.read_bytes())
    if value.get('status') == 'fulfilled':
        value = value['value']
    if value.get('isError'):
        raise ValueError('Tool error: ' + str(path))
    return [c['text'] for c in value['content'] if c['type'] == 'text']

records = {}
tools = []
for name in [
    'R2_ACTUAL_CONTROLS_0_TOOL.original.json',
    'R2_ACTUAL_CONTROLS_1_TOOL.original.json',
    'R2_FINAL_DETAILS_TOOL.original.json',
    'IDENTITY_FIRST_FAILURE_DETAILS_TOOL.original.json',
    'R2_REQUEST_SOURCE_READBACK_TOOL.original.json',
]:
    p = ART / name
    tools.append({'path': str(p), **digest(p.read_bytes())})
    for text in tool_texts(p):
        value = parse(text)
        if 'files' not in value:
            continue
        if value.get('truncated'):
            raise ValueError('Truncated tool original')
        for item in value['files']:
            if not item.get('eof') or not item['path'].startswith(REMOTE):
                raise ValueError('Not a complete owned file: ' + item['path'])
            raw = item['text'].encode('utf-8')
            if digest(raw) != {'bytes': item['size'], 'sha256': item['sha256']}:
                raise ValueError('Original bytes differ: ' + item['path'])
            rel = item['path'][len(REMOTE):]
            record = {**put('originals/' + rel, raw), 'remote_path': item['path'],
                      'version': item.get('version'), 'tool_original': str(p)}
            if rel in records:
                old = records[rel]
                if (old['bytes'], old['sha256']) != (record['bytes'], record['sha256']):
                    raise ValueError('Repeated original changed: ' + rel)
            records[rel] = record

normal = {}
for tag, prefix, job in [
    ('qualification_first_failed', 'NORMAL_IDENTITY', '1a2b5f2e2f9-d253-3a15d'),
    ('qualification_v2r2', 'NORMAL_IDENTITY_R2', '1a2b5f87867-d253-3a27b'),
]:
    original = {}
    values = {}
    for suffix in ['START', 'STATUS', 'LOGS']:
        p = ART / (prefix + '_' + suffix + '_TOOL.original.json')
        ts = tool_texts(p)
        if len(ts) != 1:
            raise ValueError('One complete normal original required')
        raw = ts[0].encode('utf-8')
        original[suffix] = {**put('normal/' + tag + '/' + suffix + '.original.json', raw),
                            'tool_original': str(p)}
        values[suffix] = parse(raw)
    status, logs = values['STATUS'], values['LOGS']
    if status['job_id'] != job or logs['job_id'] != job:
        raise ValueError('Actual job identity mismatch')
    for stream in ['stdout', 'stderr']:
        item = logs[stream]
        raw = bytes.fromhex(item['bytes_hex'])
        if not (item['offset'] == 0 and item['eof'] is True and
                item['next_offset'] == item['size'] == len(raw) and
                raw.decode('utf-8') == item['text'] and
                status['log_bytes'][stream] == {'seen': len(raw), 'stored': len(raw)} and
                status['log_synced'][stream] is True and
                status['log_truncated'][stream] is False and
                status['log_errors'][stream] is None):
            raise ValueError('Incomplete normal stream: ' + stream)
        original[stream] = put('normal/' + tag + '/' + stream + '.original', raw)
    normal[tag] = {'job_id': job, 'files': original,
                   'exit_code': status['exit_code'], 'state': status['state'],
                   'output_complete': status['output_complete'],
                   'output_durable': status['output_durable']}

index = {'schema': 'ndu.normal-parent-repair.saved-originals.v2r2',
         'candidate_imports': 0, 'new_model_native_FD_VJP_calls': 0,
         'files': records, 'normal': normal, 'read_tools': tools}
raw = (json.dumps(index, sort_keys=True, separators=(',', ':'), ensure_ascii=False) + '\n').encode()
print(json.dumps({'index': put('ORIGINALS_INDEX.json', raw), 'files': len(records), 'normal': normal}, ensure_ascii=False))
