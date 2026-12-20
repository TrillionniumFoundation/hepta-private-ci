"""Rebuild the static counter ledger from byte-verified original transport.

Metadata only: no import, AST, compile or execution of any scientific source.
This recovery has a new identity; it does not impersonate the lost v1 files.
"""
from pathlib import Path
import base64
import hashlib
import io
import json
import zipfile

OUT = Path(__file__).resolve().parent
RECOVERY = OUT.parent / 'promise_child_reset_recovery_v1'
ORIGINAL_STAGE = ('d2fb9b9704dcf6d51477cf7ab57d518b3e1eb54a', 1056551,
    'fbedfd33f6ae2cf28198588a55fe829852087e824cfedd0d4b2fae0789182484')
ORIGINAL_STDOUT = ('b1e6e1ec0392be9db1cb0c3760925cdc7417e6e1', 523,
    '911335e58e892d885ffb249e79886a5afb0faf755027f8d81b2ca106e1a7673e')
ORIGINAL_RECEIPT = ('d2c55adff1eb106d801e9c8469cca54ee8d9b88c', 9049,
    '85e765d03dbd22ce99390666b9e7a0940b8bd2658ad3dc2c97f5a108ec877bf9')


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'git_blob': hashlib.sha1(('blob '+str(len(raw))+'\0').encode()+raw).hexdigest()}


def original(pin):
    blob, size, digest = pin
    raw = (RECOVERY / (blob+'.txt')).read_bytes()
    assert identity(raw) == {'bytes': size, 'sha256': digest, 'git_blob': blob}
    return raw


identities = {}
key_counts = {}


def count_keys(label, raw):
    total = 0
    def pairs(rows):
        nonlocal total
        result = {}
        for key, value in rows:
            assert key not in result
            total += 1
            result[key] = value
        return result
    result = json.loads(raw, object_pairs_hook=pairs)
    key_counts[label] = total
    return result


stage_raw = original(ORIGINAL_STAGE)
stage = json.loads(stage_raw)
wire = json.loads(stage['stdin'])
assert wire['compression'] == 'zlib-single-stream'
import zlib
compressed = base64.b64decode(wire['payload_base64'], validate=True)
assert identity(compressed) == wire['compressed']
stream = zlib.decompressobj()
expanded = stream.decompress(compressed, 1406427)
assert stream.eof and not stream.unused_data and not stream.unconsumed_tail
assert identity(expanded) == wire['expanded']
bundle = json.loads(expanded)
assert len(bundle['payloads']) == 21
payloads = {}
for row in bundle['payloads']:
    raw = (base64.b64decode(row['content'], validate=True)
           if row['encoding'] == 'base64' else row['content'].encode('utf-8'))
    assert identity(raw) == {k: row[k] for k in ('bytes', 'sha256', 'git_blob')}
    assert row['name'] not in payloads
    payloads[row['name']] = raw
    identities[row['name']] = identity(raw)
source = payloads['validate_index3.py']
assert len(source) == 48773
assert hashlib.sha256(source).hexdigest() == '1654ff5427623f34ba57c5ae7fb328db41e27d0fa93cc97ceb254da8fd66d7de'
spec = count_keys('spec', payloads['INPUT.json'])
failure_raw = original(ORIGINAL_STDOUT)
receipt_raw = original(ORIGINAL_RECEIPT)
failure, receipt = json.loads(failure_raw), json.loads(receipt_raw)
assert failure['reason'] == 'self_alarm85_not_outer_watchdog'
assert failure['error_type'] == 'Limited' and failure['counters']['checks'] == 37590
assert all(v == 0 for k, v in failure['counters'].items() if k != 'checks')
assert failure['published_prefix'] == {}
assert receipt['scientific_start_attempts'] == 1 and receipt['scientific_retries'] == 0
assert receipt['unit_stopped_observed'] is True and receipt['unknown_lifecycle'] is False
assert receipt['systemd_run_client_exit'] == receipt['process_exit_code'] == 1
for name in ('validate_index3.py', 'INPUT.json'):
    pin = receipt['actual_inputs'][bundle['task_root']+'/'+name]
    assert pin['bytes'] == identities[name]['bytes'] and pin['sha256'] == identities[name]['sha256']
roles = {'producer_candidates': 'inputs/producer_candidates.original.json',
         'producer_result': 'inputs/producer_result.original.json',
         'producer_normal': 'inputs/producer_normal.original.json',
         'independent_report': 'inputs/independent_report.original.json',
         'independent_final': 'inputs/independent_final.original.json',
         'runtime_lock': 'inputs/runtime_lock.original.json',
         'CANDIDATE': 'inputs/CANDIDATE.json'}
for role, name in roles.items():
    value = count_keys(role, payloads[name])
    if role == 'producer_normal':
        count_keys('nested_producer_terminal', value['terminal']['output'].splitlines()[-1])
archive_raw = payloads['inputs/original_inputs_v2.zip']
assert len(archive_raw) == 670503 and hashlib.sha256(archive_raw).hexdigest() == '74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d'
with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
    contract = json.loads(archive.read('INPUT_CONTRACT.json'))
    names = ['INPUT_CONTRACT.json', 'mapping.json', 'controller.json']
    names += ['tree_%02d.json' % c for c in range(8)]
    for name in names:
        raw = archive.read(name)
        pin = identity(raw)
        if name != 'INPUT_CONTRACT.json':
            assert all(pin[k] == contract['original_files'][name][k] for k in ('bytes', 'sha256'))
        identities['original_inputs_v2.zip!'+name] = pin
        count_keys(name, raw)
index_labels = list(roles)+['nested_producer_terminal']
stages = [
    ('main through READS caller_input', 11, key_counts['spec']),
    ('runtime admission', 18, 0),
    ('16 closed input roles and joint input cap', 1+16*5+1, 0),
    ('original bundle admission', 4+2+15+1, key_counts['INPUT_CONTRACT.json']),
    ('fixed model/tree and full checkpoint binding', 2, 0),
    ('index3 candidate admission', 1+7+5+40+2+1+1+2+1+5+2+1+1,
        sum(key_counts[k] for k in index_labels)),
    ('catalogue prelude including original 32 floors', 70,
        key_counts['mapping.json']+key_counts['controller.json'])]
for c in range(8):
    stages.append(('complete saved catalogue context %d' % c,
                   4+9*9+2+8+1+73*22+1, key_counts['tree_%02d.json' % c]))
stages += [('catalogue final eight-root/64-public check', 1, 0),
           ('output physical-path check', 1, 0),
           ('fresh_output_directory need entry', 1, 0)]
ledger, running = [], 0
for label, structural, json_keys in stages:
    running += structural+json_keys
    ledger.append({'through': label, 'structural_need_calls': structural,
                   'json_key_need_calls': json_keys, 'counter': running})
assert sum(key_counts.values()) == 23689
assert sum(r['json_key_need_calls'] for r in ledger) == 23689
assert sum(r['structural_need_calls'] for r in ledger) == 13901
assert running == 37590
record = {
    'schema': 'hepta.c1b8.static-check-count-progress.recovery-v2',
    'new_recovery_identity_not_original_v1_bytes': True,
    'lost_original_COUNT_PROGRESS_git_blob': '0de20de2e98bdb3687d2852e1aaea23af523a510',
    'lost_original_COUNT_PROGRESS_sha256': '714e0c53acaa9ad0aa4785440599c893037bb85b31c0043940d051b6bf42c88c',
    'method': 'Byte-verified original transport, JSON object-key counting, explicit reviewed call multiplicities',
    'scientific_AST_import_compile_execution': False, 'remote_calls': 0,
    'original_stage_process': identity(stage_raw), 'original_failure_stdout': identity(failure_raw),
    'original_carrier_receipt': identity(receipt_raw), 'source_identity': identity(source),
    'inputs': identities, 'json_key_counts': key_counts, 'ledger': ledger,
    'observed_failure_checks': 37590, 'json_key_total': 23689, 'structural_total': 13901,
    'entry_counter_for_exact_Torch_version_next_need': 37591,
    'proven_completed_prefix': ['runtime admission', 'all pinned scientific inputs',
        'full original bundle admission', 'fixed index3 candidate admission',
        'all eight complete saved physical catalogues', 'output physical-path check'],
    'last_need_return_itself_proved': False,
    'possible_interval': ['inside final fresh_output_directory need after increment',
        'return/transition to path.mkdir', 'path.mkdir', 'OUT assignment', 'budget call',
        'import torch', 'post-import Torch version comparison before next need increments'],
    'Torch_import_entered_or_completed_proved': False, 'output_directory_created_proved': False,
    'excluded_reached_stages': ['post-import exact_Torch_version need entry', 'thread settings',
        'fixed codec/model/tree/adjoint load_module calls', 'model.from_checkpoint',
        'ADMISSION save', 'policy queries'],
    'root_cause_is_not_identified': True, 'memory_OOM_or_Torch_import_cause_claimed': False}
(OUT/'COUNT_PROGRESS.json').write_text(json.dumps(record, ensure_ascii=False, indent=2)+'\n')
print(json.dumps({'metadata_only': True, 'checks': running, 'json_keys': 23689,
                  'structural': 13901, 'inputs': len(identities)}, sort_keys=True))
