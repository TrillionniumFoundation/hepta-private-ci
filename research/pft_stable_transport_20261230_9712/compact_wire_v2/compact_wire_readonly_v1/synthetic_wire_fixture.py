"""Synthetic provenance graph only; no actual message or model arrays."""
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
from wire_bindings import digest
from affine_exact import Budget
from ledger_model import IDENTITY_KEYS, canonical_json


def record(path, data):
    return {'path': str(path), 'bytes': len(data), 'sha256': digest(data)}


def fixture(root):
    root.mkdir(mode=0o700)
    records, docs = {}, {}
    def put(role, name, obj):
        data = canonical_json(obj) + b'\n'
        path = root / name
        with path.open('xb') as handle:
            handle.write(data)
        records[role] = record(path, data)
        docs[role] = obj
        return records[role]
    context = {'identities': {k: '0' * 64 for k in IDENTITY_KEYS}, 'rows': [4],
               'domain': [['0', '1'], ['1', '1']], 'budget': asdict(Budget())}
    context_hash = digest(canonical_json(context))
    put('context', 'CONTEXT_V1.json', context)
    geometry = {'constraints': 4, 'feature': 5, 'selected': 1}
    shards = [[0, 1], [1, 2], [2, 3], [3, 4]]
    original = {'context_value_sha256': context_hash, 'rows': [4],
                'dimensions': geometry, 'shards': shards, 'withdraw_shard': 1}
    put('prior_input_profile', 'PRIOR_INPUT_BINDINGS.json', original)
    freeze = {'schema': 'hepta.affine-ledger.readonly-freeze.v1', 'qualification': {'passed': True},
              'files': {'CONTEXT_V1.json': records['context'],
                        'INPUT_BINDINGS_V1.json': records['prior_input_profile']}}
    put('prior_freeze', 'PRIOR_FREEZE.json', freeze)
    messages = []
    for i in range(4):
        payload = {'tag': 'logical-shard-' + str(i), 'origin': 'fixed-logical-shard',
                   'raw_sha256': str(i + 1) * 64,
                   'columns': [[[['0', '1'], ['1', '1'], [str(i + 1), '1'], ['0', '1']]]]}
        messages.append({'schema': 'hepta.affine-ledger.message.v1', 'context': context,
                         'kind': 'add', 'payload': payload})
    removal = {'schema': 'hepta.affine-ledger.message.v1', 'context': context,
               'kind': 'remove', 'payload': {'tag': 'logical-shard-1'}}
    empty = {'schema': 'hepta.affine-ledger.state.v1', 'context': context, 'additions': [],
             'tombstones': [], 'visible': [[[['0', '1'], ['1', '1'], ['0', '1'], ['0', '1']]]]}
    forward = {'schema': 'hepta.affine-ledger.cli-input.v1', 'initial_state': empty,
               'operations': [{'op': 'apply', 'message': messages[i]} for i in (0, 1, 2, 3, 2)]}
    put('forward_input', 'FORWARD_INPUT.private.json', forward)
    full = deepcopy(empty)
    full['additions'] = [m['payload'] for m in messages]
    full_hash = digest(canonical_json(full))
    forward_out = {'schema': 'hepta.affine-ledger.cli-result.v1', 'status': 'completed',
                   'input_sha256': records['forward_input']['sha256'], 'state': full,
                   'final_state_sha256': full_hash,
                   'events': [{'status': 'completed', 'after_state_sha256': full_hash} for _ in range(5)]}
    put('forward_output', 'FORWARD_OUTPUT.private.json', forward_out)
    withdrawal = {'schema': 'hepta.affine-ledger.cli-input.v1', 'initial_state': full,
                  'operations': [{'op': 'apply', 'message': x} for x in (removal, messages[1], removal)]}
    put('withdrawal_input', 'WITHDRAWAL_INPUT.private.json', withdrawal)
    withdrawn = deepcopy(full)
    withdrawn['tombstones'] = ['logical-shard-1']
    withdrawn_hash = digest(canonical_json(withdrawn))
    withdrawal_out = {'schema': 'hepta.affine-ledger.cli-result.v1', 'status': 'completed',
                      'input_sha256': records['withdrawal_input']['sha256'], 'state': withdrawn,
                      'final_state_sha256': withdrawn_hash,
                      'events': [{'status': 'completed', 'after_state_sha256': withdrawn_hash} for _ in range(3)]}
    put('withdrawal_output', 'WITHDRAWAL_OUTPUT.private.json', withdrawal_out)
    binding_map = {'synthetic_identity': {'bytes': 3, 'sha256': '9' * 64}}
    calls = []
    for name, prefix, n in (('FORWARD', 'forward', 5), ('REVERSE', None, 4), ('WITHDRAWAL', 'withdrawal', 3)):
        call = {'name': name, 'successful_call': True, 'terminal_received': True, 'exit_code': 0,
                'event_statuses': ['completed'] * n}
        if prefix:
            for suffix in ('input', 'output'):
                call[suffix] = {k: records[prefix + '_' + suffix][k] for k in ('bytes', 'sha256')}
        calls.append(call)
    four_bytes = sum(len(canonical_json(x)) for x in messages)
    public = {'schema': 'hepta.affine-ledger.readonly-result.v1', 'status': 'passed',
              'freeze_sha256': records['prior_freeze']['sha256'], 'bound_bytes_unchanged': True,
              'bindings_before': binding_map, 'bindings_after': binding_map,
              'binding_errors_before': {}, 'binding_errors_after': {},
              'binding_key_count': 1, 'distinct_binding_pathnames': 1,
              'all_exact_comparisons_passed': True,
              'comparisons': [{'completed': True, 'equal': True} for _ in range(11)],
              'batch_preparations_attempted': 6, 'batch_preparations_completed': 6,
              'executed_cli_operations': 12, 'decoded_arrays_unchanged_and_readonly': True,
              'array_identity_qualified': ['C', 'D'], 'decoded_array_nbytes': 64,
              'wire_totals': {'distinct_shard_message_bytes': four_bytes},
              'context_value_sha256': context_hash, 'cli_calls': calls,
              'batch_summaries': [{}] + [{'tag': m['payload']['tag'],
                'raw_sha256': m['payload']['raw_sha256'], 'message_bytes': len(canonical_json(m))}
                for m in messages] + [{}]}
    put('prior_public', 'READONLY_LEDGER_PUBLIC.json', public)
    seal = {'schema': 'hepta.affine-ledger.readonly-seal.v1', 'status': 'passed',
            'freeze_sha256': records['prior_freeze']['sha256'],
            'files': [{'name': Path(records[k]['path']).name, 'bytes': records[k]['bytes'],
                       'sha256': records[k]['sha256']} for k in
                      ('prior_public', 'forward_input', 'withdrawal_input', 'forward_output', 'withdrawal_output')]}
    put('prior_seal', 'PRIOR_SEAL.json', seal)
    operator = {'schema': 'hepta.affine-ledger.readonly-operator.v1', 'status': 'passed',
                'child_exit_code': 0, 'child_terminal_received': True, 'freeze_unchanged': True,
                'freeze_expected': records['prior_freeze']['sha256'],
                'public': {k: records['prior_public'][k] for k in ('bytes', 'sha256')}}
    put('prior_operator', 'PRIOR_OPERATOR.json', operator)
    put('codec_freeze', 'CODEC_FREEZE.json', {'qualification_passed': True,
        'named_cases_passed': 14, 'qualification_attempts': 1, 'ledger_unchanged': True})
    profile = {'schema': 'hepta.compact-wire.readonly-inputs.v1', 'kind': 'synthetic-binding-only',
               'records': records, 'dimensions': geometry, 'rows': [4], 'shards': shards,
               'context_value_sha256': context_hash, 'prior_freeze_sha256': records['prior_freeze']['sha256'],
               'prior_binding_map_sha256': digest(canonical_json(binding_map)),
               'prior_binding_keys': 1, 'prior_distinct_paths': 1,
               'original_four_message_bytes': four_bytes, 'original_C_D_array_bytes': 64}
    return profile, docs
