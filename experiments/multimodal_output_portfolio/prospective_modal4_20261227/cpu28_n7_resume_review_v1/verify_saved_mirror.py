"""Read-only validation of saved reconcile outputs; no H/network/process calls.

This does not replay the reconcile, write mirrored files, run the installer,
or claim a fresh remote filesystem observation. Supply complete original
normal controls and the original receipt/bundle recovered by root.
"""
import argparse
import base64
import gzip
import hashlib
import io
import json
import os
import re
import stat
from pathlib import Path

REQUEST_SHA = 'd00409fae56cbbed8299f328a578326e635a7b40169c8d11388770d361036dd6'
REQUEST_BYTES = 230701
ROOT = '/home/qian-qi/HeptaRuntimeTasks/ndu-prospective-cpu28-encoder-29c21622-v1'
KEY = 'ndu-cpu28-env-samepath-reconcile-29c21622-v1'


def require(value, message):
    if not value:
        raise ValueError(message)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def read(path, cap):
    with Path(path).open('rb') as file:
        before = os.fstat(file.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_size <= cap, 'Bounded regular saved file')
        raw = file.read(cap + 1)
        after = os.fstat(file.fileno())
    token = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    require(token(before) == token(after) and len(raw) == before.st_size, 'Saved file changed/incomplete')
    return raw


def pairs(items):
    result = {}
    for key, value in items:
        require(key not in result, 'Duplicate JSON key')
        result[key] = value
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Nonfinite JSON')))


def normal_object(raw):
    value = parse(raw)
    if 'content' not in value:
        return value
    require(value.get('isError') is not True, 'MCP error is not normal success')
    options = []
    if isinstance(value.get('structuredContent'), dict):
        options.append(value['structuredContent'])
    for item in value['content']:
        if item.get('type') == 'text':
            options.append(parse(item['text']))
    require(options and all(item == options[0] for item in options), 'Unambiguous complete tool JSON')
    return options[0]


def run(args):
    contract_raw = read(Path(__file__).with_name('TEN_FILE_CONTRACT.json'), 32768)
    require(hashlib.sha256(contract_raw).hexdigest() == '2754ece8339305c3df297ee3eabd73072ea26839caa5adc1af97bcda3252cba3', 'Frozen ten-file contract')
    contract = parse(contract_raw)
    require(contract['schema'] == 'ndu.cpu28.rog-ten-file-resume-contract.v1', 'Contract schema')
    rows = contract['files']
    require(len(rows) == 10 and contract['total_original_bytes'] == 1358324, 'Ten-file scope')
    request_raw = read(args.normal_request, 300000)
    require(pin(request_raw) == {'bytes': REQUEST_BYTES, 'sha256': REQUEST_SHA}, 'Exact original COMPACT request')
    request = parse(request_raw)
    start = normal_object(read(args.normal_start, 131072))
    status = normal_object(read(args.normal_status, 131072))
    logs = normal_object(read(args.normal_logs, 8 << 20))
    job = start['job']
    job_id = job['id']
    require(re.fullmatch('[0-9a-f]+-[0-9a-f]+-[0-9a-f]+', job_id), 'Actual normal job ID')
    require(job['host'] == 'rog' and job['idempotency_key'] == KEY, 'Original host/key')
    for field in ('args', 'executable', 'cwd'):
        require(job[field] == request[field], 'Exact normal launch ' + field)
    require(status['job_id'] == logs['job_id'] == job_id, 'Normal job consistency')
    require(status['state'] == 'succeeded' and status['exit_code'] == 0, 'Actual normal successful terminal')
    for field in ('output_complete', 'output_durable', 'terminal_publication_confirmed'):
        require(status.get(field) is True, 'Actual normal ' + field)
    for field in ('timed_out', 'cancelled', 'automatic_retry'):
        require(status.get(field) is False, 'No timeout/cancel/retry')
    streams = {}
    for name in ('stdout', 'stderr'):
        stream = logs[name]
        raw = bytes.fromhex(stream['bytes_hex'])
        require(stream['offset'] == 0 and stream['eof'] is True, 'Whole original normal stream')
        require(stream['next_offset'] == stream['size'] == len(raw), 'Normal stream offsets')
        require(status['log_bytes'][name] == {'seen': len(raw), 'stored': len(raw)}, 'Normal stream byte totals')
        require(status['log_synced'][name] is True and status['log_truncated'][name] is False, 'Normal stream durability')
        require(status['log_errors'][name] is None, 'Normal stream error')
        streams[name] = raw
    require(streams['stderr'] == b'', 'Expected successful reconcile has no stderr')
    returned = parse(streams['stdout'])
    receipt_raw = read(args.receipt, 65536)
    receipt = parse(receipt_raw)
    require(returned['passed'] is True and returned['normal_job'] == job_id, 'Actual reconcile return')
    require(returned['receipt'] == pin(receipt_raw) and returned['report'] == receipt, 'Receipt equals complete returned report')
    require(receipt['schema'] == 'ndu.cpu28.rog-metadata-reconcile.v1' and receipt['passed'] is True, 'Receipt schema/result')
    require(receipt['normal_job'] == job_id, 'Receipt normal ID')
    require(receipt['prior_binary_write_index8_history'] == 'UNKNOWN; current file state separately confirmed', 'Keep original UNKNOWN history')
    require(receipt['ROG_scientific_environment_changed'] is False and receipt['candidate_installation'] is False, 'Metadata-only scope')
    require(receipt['model_media_target_calls'] == 0, 'No science in metadata transfer')
    bundle = read(args.bundle, 512 << 10)
    require(pin(bundle) == receipt['bundle'], 'Complete gzip bundle identity')
    require(base64.b64decode(returned['bundle_original_base64'], validate=True) == bundle, 'Returned bundle original bytes')
    with gzip.GzipFile(fileobj=io.BytesIO(bundle)) as file:
        body = file.read((2 << 20) + 1)
        require(len(body) <= 2 << 20 and file.read(1) == b'', 'Bounded full gzip CRC/EOF')
    require(pin(body) == receipt['uncompressed_bundle'], 'Complete decompressed bundle identity')
    contents = parse(body)
    require(contents['schema'] == 'ndu.cpu28.ten-originals-readback.v1' and contents['normal_job'] == job_id, 'Readback identity')
    originals = contents['originals']
    observed = receipt['files']
    require(len(originals) == len(observed) == 10, 'Exact complete original/receipt lists')
    decoded = {}
    for i, (expected, original, observation) in enumerate(zip(rows, originals, observed)):
        require(expected['index'] == observation['index'] == i, 'Original fixed order')
        require(original['path'] == observation['path'] == expected['path'], 'Original absolute path')
        raw = original['original_utf8'].encode('utf-8')
        expected_pin = {key: expected[key] for key in ('bytes', 'sha256')}
        require(pin(raw) == expected_pin, 'Whole original byte identity')
        for item in (original, observation):
            require({key: item[key] for key in ('bytes', 'sha256')} == expected_pin, 'Descriptor original identity')
        require(observation['complete_sha_readback'] is True, 'Producer full readback')
        require(type(observation['created']) is bool and type(observation['existing_won_publication_race']) is bool, 'Creation/race flags')
        require(not (observation['created'] and observation['existing_won_publication_race']), 'Exclusive publish outcomes')
        if i < 8:
            require(observation['created'] is False, 'Prior eight are verify-only')
        decoded[expected['key']] = parse(raw)
    require(receipt['full_original_bytes'] == sum(row['bytes'] for row in rows) == 1358324, 'Complete raw byte sum')
    lock = decoded['encoder_lock']
    require(lock['backend'] == 'desktop-cpu-f32' and lock['locked'] is True, 'CPU lock identity')
    require(lock['preparation_plan_identity'] is None, 'Preselection lock remains one-way')
    require(lock['source_manifest_sha256'] == contract['CPU_source_manifest_sha256'], 'CPU source lock')
    actual = lock['environment_actual']
    require(actual['job_id'] == contract['expected_original_environment_job'], 'Preserved original desktop environment job')
    for row in rows[:9]:
        expected = {'path': row['path'], 'bytes': row['bytes'], 'sha256': row['sha256']}
        require(actual[row['group']][row['key']] == expected, 'Unchanged lock reference')
    return {'schema': 'ndu.cpu28.saved-mirror-review.v1', 'passed': True,
            'actual_reconcile_job': job_id, 'original_environment_job': actual['job_id'],
            'originals': 10, 'complete_original_bytes': 1358324,
            'old_index8_history_remains_unknown': True, 'saved_evidence_consistency_verified': True,
            'fresh_remote_observations': 0, 'new_H_or_START_or_science': 0}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('normal-request', 'normal-start', 'normal-status', 'normal-logs', 'receipt', 'bundle'):
        parser.add_argument('--' + option, required=True)
    print(json.dumps(run(parser.parse_args()), sort_keys=True))
