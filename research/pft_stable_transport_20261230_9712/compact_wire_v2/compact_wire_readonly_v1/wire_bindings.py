"""Read-only provenance and exact JSON contracts; NPZ paths are forbidden."""
import hashlib
from pathlib import Path
import sys

CODEC_ROOT = Path('/dev/shm/pft971240-global-20261231/compact_envelope_codec_v1')
if str(CODEC_ROOT) not in sys.path:
    sys.path.insert(0, str(CODEC_ROOT))
from compact_cli import strict_json
from ledger_model import canonical_json

FILE_CAP = 8 * 1024 * 1024
PRIVATE_ROLES = ('forward_input', 'withdrawal_input', 'forward_output', 'withdrawal_output')


class BindingError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise BindingError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify_records(records):
    require(type(records) is dict and records, 'nonempty records required')
    grouped = {}
    for key, row in records.items():
        require(type(key) is str and type(row) is dict and set(row) == {'path', 'bytes', 'sha256'}, 'binding shape')
        path = Path(row['path'])
        require(path.is_absolute() and '..' not in path.parts and path.suffix.lower() != '.npz', 'NPZ or unsafe path forbidden')
        require(type(row['bytes']) is int and 0 <= row['bytes'] <= FILE_CAP, 'input file size cap')
        require(type(row['sha256']) is str and len(row['sha256']) == 64 and all(x in '0123456789abcdef' for x in row['sha256']), 'SHA identity')
        old = grouped.get(str(path))
        if old:
            require(old['row'] == row, 'conflicting pathname aliases')
            old['keys'].append(key)
        else:
            grouped[str(path)] = {'row': row, 'keys': [key]}
    return grouped


def scan(records, result, retain=()):
    grouped = verify_records(records)
    result['binding_key_count'] = len(records)
    result['distinct_binding_pathnames'] = len(grouped)
    result['binding_aliases'] = {p: v['keys'] for p, v in grouped.items() if len(v['keys']) > 1}
    found, cache, errors = {}, {}, {}
    for filename, item in sorted(grouped.items()):
        row, keys = item['row'], item['keys']
        result['file_reads_attempted'] += 1
        try:
            path = Path(filename)
            require(not path.is_symlink(), 'input symlink rejected')
            require(path.stat().st_size <= FILE_CAP, 'input file cap exceeded')
            with path.open('rb') as handle:
                data = handle.read(FILE_CAP + 1)
            result['instrumented_binding_read_bytes'] += len(data)
            result['file_reads_completed'] += 1
            actual = {'bytes': len(data), 'sha256': digest(data)}
            for key in keys:
                found[key] = actual
            require(actual['bytes'] == row['bytes'] and actual['sha256'] == row['sha256'], 'bound file identity mismatch')
            for key in keys:
                if key in retain:
                    cache[key] = data
        except BaseException as error:
            for key in keys:
                errors[key] = {'type': type(error).__name__, 'error': str(error)}
    return found, cache, errors


def metadata_contract(documents, profile):
    public, seal = documents['prior_public'], documents['prior_seal']
    operator, prior_freeze = documents['prior_operator'], documents['prior_freeze']
    context = documents['context']
    require(public['schema'] == 'hepta.affine-ledger.readonly-result.v1' and public['status'] == 'passed', 'prior public status/schema')
    require(seal['schema'] == 'hepta.affine-ledger.readonly-seal.v1' and seal['status'] == 'passed', 'prior seal status/schema')
    require(operator['schema'] == 'hepta.affine-ledger.readonly-operator.v1' and operator['status'] == 'passed', 'prior operator status/schema')
    require(operator['child_exit_code'] == 0 and operator['child_terminal_received'] is True and operator['freeze_unchanged'] is True, 'prior process incomplete')
    expected = profile['prior_freeze_sha256']
    require(public['freeze_sha256'] == seal['freeze_sha256'] == operator['freeze_expected'] == expected, 'prior freeze cross-binding')
    require(prior_freeze['schema'] == 'hepta.affine-ledger.readonly-freeze.v1' and prior_freeze['qualification']['passed'] is True, 'prior qualification')
    require(public['bound_bytes_unchanged'] is True and public['bindings_before'] == public['bindings_after'], 'prior identities changed')
    require(not public['binding_errors_before'] and not public['binding_errors_after'], 'prior binding failures')
    require(digest(canonical_json(public['bindings_before'])) == profile['prior_binding_map_sha256'], 'inherited map changed')
    require(public['binding_key_count'] == profile['prior_binding_keys'] and public['distinct_binding_pathnames'] == profile['prior_distinct_paths'], 'alias accounting changed')
    require(public['all_exact_comparisons_passed'] is True and len(public['comparisons']) == 11 and all(x['completed'] and x['equal'] for x in public['comparisons']), 'prior comparisons failed')
    require(public['batch_preparations_attempted'] == public['batch_preparations_completed'] == 6 and public['executed_cli_operations'] == 12, 'prior fixed plan changed')
    require(public['decoded_arrays_unchanged_and_readonly'] is True and public['array_identity_qualified'] == ['C', 'D'], 'prior array audit incomplete')
    require(public['decoded_array_nbytes'] == profile['original_C_D_array_bytes'], 'C/D denominator changed')
    require(public['wire_totals']['distinct_shard_message_bytes'] == profile['original_four_message_bytes'], 'JSON denominator changed')
    require(digest(canonical_json(context)) == public['context_value_sha256'] == profile['context_value_sha256'], 'context value mismatch')
    require(context['rows'] == profile['rows'] and context['domain'] == [['0', '1'], ['1', '1']], 'fixed rows/domain changed')
    for name in ('CONTEXT_V1.json', 'INPUT_BINDINGS_V1.json'):
        role = 'context' if name == 'CONTEXT_V1.json' else 'prior_input_profile'
        bound = prior_freeze['files'][name]
        require(all(bound[k] == profile['records'][role][k] for k in ('path', 'bytes', 'sha256')), 'prior metadata binding mismatch')
    old_profile = documents['prior_input_profile']
    require(old_profile['context_value_sha256'] == profile['context_value_sha256'] and old_profile['rows'] == profile['rows'], 'physics context mismatch')
    require(old_profile['dimensions'] == profile['dimensions'] and old_profile['shards'] == profile['shards'] and old_profile['withdraw_shard'] == 1, 'geometry/shard mismatch')
    files = seal['files']
    require(type(files) is list and len({x['name'] for x in files}) == len(files), 'seal duplicate filenames')
    by_name = {x['name']: x for x in files}
    for role in ('prior_public',) + PRIVATE_ROLES:
        row = profile['records'][role]
        expected_row = by_name[Path(row['path']).name]
        require(all(row[k] == expected_row[k] for k in ('bytes', 'sha256')), 'seal/file mismatch: ' + role)
    require(operator['public']['bytes'] == profile['records']['prior_public']['bytes'] and operator['public']['sha256'] == profile['records']['prior_public']['sha256'], 'operator public mismatch')
    calls = public['cli_calls']
    require([x['name'] for x in calls] == ['FORWARD', 'REVERSE', 'WITHDRAWAL'], 'prior CLI ordering')
    for call, count in zip(calls, (5, 4, 3)):
        require(call['successful_call'] is True and call['terminal_received'] is True and call['exit_code'] == 0 and call['event_statuses'] == ['completed'] * count, 'prior CLI incomplete')
    for call, prefix in ((calls[0], 'forward'), (calls[2], 'withdrawal')):
        for suffix in ('input', 'output'):
            row = profile['records'][prefix + '_' + suffix]
            require(all(row[k] == call[suffix][k] for k in ('bytes', 'sha256')), 'CLI source mismatch')
    return context


def document_contract(documents, profile, context_wire):
    forward, withdrawal = (documents[k] for k in ('forward_input', 'withdrawal_input'))
    output, withdrawn_output = (documents[k] for k in ('forward_output', 'withdrawal_output'))
    for doc, count in ((forward, 5), (withdrawal, 3)):
        require(set(doc) == {'schema', 'initial_state', 'operations'} and doc['schema'] == 'hepta.affine-ledger.cli-input.v1', 'sealed input schema')
        require(type(doc['operations']) is list and len(doc['operations']) == count, 'sealed operation count')
        require(doc['initial_state']['context'] == context_wire, 'initial-state context mismatch')
        for op in doc['operations']:
            require(set(op) == {'op', 'message'} and op['op'] == 'apply', 'only frozen apply operations allowed')
    messages = [x['message'] for x in forward['operations'][:4]]
    require(forward['operations'][4]['message'] == messages[2], 'forward replay mismatch')
    for index, message in enumerate(messages):
        require(set(message) == {'schema', 'context', 'kind', 'payload'} and message['schema'] == 'hepta.affine-ledger.message.v1', 'addition wire schema')
        payload = message['payload']
        require(message['context'] == context_wire and message['kind'] == 'add', 'addition context/kind')
        require(set(payload) == {'tag', 'origin', 'raw_sha256', 'columns'}, 'addition payload shape')
        require(payload['tag'] == 'logical-shard-' + str(index) and payload['origin'] == 'fixed-logical-shard', 'shard identity')
        row = documents['prior_public']['batch_summaries'][index + 1]
        require(payload['tag'] == row['tag'] and payload['raw_sha256'] == row['raw_sha256'] and len(canonical_json(message)) == row['message_bytes'], 'shard summary mismatch')
    removal = withdrawal['operations'][0]['message']
    require(removal == {'schema': 'hepta.affine-ledger.message.v1', 'context': context_wire, 'kind': 'remove', 'payload': {'tag': 'logical-shard-1'}}, 'whole-batch removal changed')
    require(withdrawal['operations'][1]['message'] == messages[1] and withdrawal['operations'][2]['message'] == removal, 'late/replay plan changed')
    require(forward['initial_state']['additions'] == [] and forward['initial_state']['tombstones'] == [], 'initial state not empty')
    expected_states = {}
    for doc, role, count, target in ((output, 'forward_input', 5, 'full'), (withdrawn_output, 'withdrawal_input', 3, 'withdrawn')):
        require(doc['schema'] == 'hepta.affine-ledger.cli-result.v1' and doc['status'] == 'completed', 'sealed output incomplete')
        require(doc['input_sha256'] == profile['records'][role]['sha256'], 'sealed output/input mismatch')
        require(len(doc['events']) == count and all(x['status'] == 'completed' for x in doc['events']), 'sealed events incomplete')
        require(doc['state']['context'] == context_wire, 'sealed output context mismatch')
        require(doc['final_state_sha256'] == digest(canonical_json(doc['state'])), 'sealed state digest mismatch')
        expected_states[target] = doc['final_state_sha256']
    require(output['state'] == withdrawal['initial_state'], 'forward/withdrawal linkage')
    require(output['events'][3]['after_state_sha256'] == output['events'][4]['after_state_sha256'] == expected_states['full'], 'forward replay state mismatch')
    require(all(x['after_state_sha256'] == expected_states['withdrawn'] for x in withdrawn_output['events']), 'tombstone replay state mismatch')
    require(sum(len(canonical_json(x)) for x in messages) == profile['original_four_message_bytes'], 'four-message total mismatch')
    return messages + [removal], forward['initial_state'], expected_states
