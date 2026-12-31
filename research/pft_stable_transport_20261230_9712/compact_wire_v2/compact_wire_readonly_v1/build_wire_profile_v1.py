"""Prepare exact metadata-only bindings; no private CLI documents or NPZ are read."""
import hashlib
import json
import os
from pathlib import Path

ROOT = Path('/dev/shm/pft971240-global-20261231')
HERE = Path(__file__).resolve().parent
EXPECTED = {
    'prior_public': ('envelope_ledger_actual_v1/audit/READONLY_LEDGER_PUBLIC.json',
                     '16abd9a0168df005284d9f1bd95811dde16fb61bacbb8a7b8f90ac4cd803a66c'),
    'prior_seal': ('envelope_ledger_actual_v1/audit/READONLY_LEDGER_SEAL.json',
                   'f0ebbb241ecc8356beb01b14332f7331256bb171e2e37a6c037b2daeff04d40f'),
    'prior_operator': ('envelope_ledger_actual_v1/READONLY_OPERATOR_RECEIPT.json',
                       '5577cd2e57d9a1828589ada2e131f5ee9a7ed0aa1f139229455e11ce8690bab2'),
    'prior_freeze': ('envelope_ledger_v1/readonly_adapter_v1/READONLY_SOURCE_INPUT_CONTEXT_FREEZE_V1.json',
                     'b393d473b2feaecf4c2fc836971a4aa3b911514010cd843cc538d4411663a6dc'),
    'context': ('envelope_ledger_v1/readonly_adapter_v1/CONTEXT_V1.json',
                '10cce968608ca1507e18ea82f5a38a8ce8d643634c2eff5037e9156eb5911f72'),
    'prior_input_profile': ('envelope_ledger_v1/readonly_adapter_v1/INPUT_BINDINGS_V1.json',
                            '85c0f6fee31999e06b5e558976c1ad31d1735ba9b80bbb8dfc96b6cd606eef55'),
    'codec_freeze': ('compact_envelope_codec_v1/QUALIFIED_SOURCE_FREEZE_V1.json',
                     '93f5cd6e6183ff79fbd532d9d40e7d92f355e17c25ad3a50adf073f02a7d5e3b')}
PRIVATE = {
    'forward_input': 'FORWARD_INPUT.private.json',
    'withdrawal_input': 'WITHDRAWAL_INPUT.private.json',
    'forward_output': 'FORWARD_OUTPUT.private.json',
    'withdrawal_output': 'WITHDRAWAL_OUTPUT.private.json'}


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True,
                      allow_nan=False).encode('ascii')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    os.umask(0o077)
    target = HERE / 'WIRE_INPUT_BINDINGS_V1.json'
    if target.exists():
        raise FileExistsError('refusing an existing metadata profile')
    records, docs = {}, {}
    for role, (relative, expected) in EXPECTED.items():
        path = ROOT / relative
        if path.suffix.lower() == '.npz' or path.is_symlink():
            raise ValueError('forbidden metadata path')
        data = path.read_bytes()
        if sha(data) != expected:
            raise ValueError('restored metadata identity mismatch: ' + role)
        docs[role] = json.loads(data)
        records[role] = {'path': str(path), 'bytes': len(data), 'sha256': expected}
    seal = {row['name']: row for row in docs['prior_seal']['files']}
    if len(seal) != len(docs['prior_seal']['files']):
        raise ValueError('duplicate sealed filename')
    for role, name in PRIVATE.items():
        row = seal[name]
        records[role] = {'path': str(ROOT / 'envelope_ledger_actual_v1/audit' / name),
                         'bytes': row['bytes'], 'sha256': row['sha256']}
    public, original = docs['prior_public'], docs['prior_input_profile']
    if public['status'] != 'passed' or public['bindings_before'] != public['bindings_after']:
        raise ValueError('prior instance not qualified')
    context = docs['context']
    profile = {
        'schema': 'hepta.compact-wire.readonly-inputs.v1', 'kind': 'actual-wire-readonly',
        'records': records, 'dimensions': original['dimensions'], 'rows': original['rows'],
        'shards': original['shards'], 'context_value_sha256': sha(canonical(context)),
        'prior_freeze_sha256': records['prior_freeze']['sha256'],
        'prior_binding_map_sha256': sha(canonical(public['bindings_before'])),
        'prior_binding_keys': public['binding_key_count'],
        'prior_distinct_paths': public['distinct_binding_pathnames'],
        'original_four_message_bytes': public['wire_totals']['distinct_shard_message_bytes'],
        'original_C_D_array_bytes': public['decoded_array_nbytes'],
        'data_previously_exposed': True, 'actual_private_message_reads_during_preparation': 0,
        'NPZ_reads_during_preparation': 0, 'candidate_constructions': 0,
        'model_forwards': 0, 'optimizer_calls': 0, 'physical_network_experiments': 0,
        'private_record_source': 'original sealed artifact identity rows; no private JSON read during profile preparation'}
    data = json.dumps(profile, sort_keys=True, indent=2).encode() + b'\n'
    with target.open('xb') as handle:
        handle.write(data)
    print(json.dumps({'name': target.name, 'bytes': len(data), 'sha256': sha(data),
                      'metadata_files_read': len(EXPECTED), 'private_JSON_reads': 0,
                      'NPZ_reads': 0}))


if __name__ == '__main__':
    main()
