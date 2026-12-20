import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE / 'actual_schema_one'
checks = 0


def check(value, label):
    global checks
    checks += 1
    if not value:
        raise AssertionError(label)


def pins(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()}


def framed(value):
    return len(value).to_bytes(8, 'big') + value


def schema_identity(objects):
    check(len(objects) == 131 and len({o['name'] for o in objects}) == 131, 'required inventory')
    stream = [framed(b'hepta:cognitive:required-schema-oracle:v1'), framed((131).to_bytes(8, 'big'))]
    for item in sorted(objects, key=lambda x: x['name']):
        for key in ('name', 'type', 'sql'):
            check(isinstance(item[key], str) and bool(item[key]), 'nonempty schema field')
            stream.append(framed(item[key].encode()))
    return hashlib.sha256(b''.join(stream)).hexdigest()


observation = json.loads((BASE / 'ROOT_EXECUTION_OBSERVATIONS.json').read_text())
check(observation['terminal']['exit_code'] == 0 and observation['execution_count'] == 1, 'normal unique execution')
terminal = json.loads(observation['terminal']['output'])
expected_names = {'CANDIDATE_SCHEMA.json', 'INPUT_OBSERVATION.json', 'NORMAL_HISTORY.json',
                  'ORIGINAL_SCHEMA.json', 'RESULT.json', 'extension_16.sqlite3',
                  'original_16.sqlite3', 'rollback_16.sqlite3', 'upgrade_17.sqlite3'}
check({p.name for p in OUT.iterdir()} == expected_names, 'complete original output namespace')
files = []
for path in sorted(OUT.iterdir()):
    check(path.is_file() and not path.is_symlink() and path.stat().st_size <= 4 * 1024 * 1024, 'bounded regular output')
    raw = path.read_bytes()
    files.append({'path': path.name, **pins(raw)})
result_raw = (OUT / 'RESULT.json').read_bytes()
check(pins(result_raw) == terminal['result'], 'original result matches terminal receipt')
result = json.loads(result_raw)
old = json.loads((OUT / 'ORIGINAL_SCHEMA.json').read_text())
new = json.loads((OUT / 'CANDIDATE_SCHEMA.json').read_text())
check(schema_identity(old['objects']) == old['sha256'] == result['old_oracle_reproduced'] == '8dd19df2a61d0598fc052edb5b80f2726f31b334ec869a05a82f7234de2f36e8', 'old oracle independently reproduced from original schema bytes')
check(schema_identity(new['objects']) == new['sha256'] == result['candidate_oracle_sha256'] == terminal['candidate_oracle_sha256'], 'new oracle independently reproduced from actual schema bytes')
old_map = {o['name']: o for o in old['objects']}
new_map = {o['name']: o for o in new['objects']}
check(set(old_map) == set(new_map), 'required names unchanged')
changed = sorted(k for k in old_map if old_map[k] != new_map[k])
check(changed == sorted(result['changed_required_objects']) == ['memory_federation_events', 'memory_federation_heads'], 'only the two intended table definitions change')
spec = json.loads((BASE / 'SCHEMA_ORACLE_SPEC.json').read_text())
for row in spec['required_objects_in_validation_order']:
    check(old_map[row['name']]['type'] == new_map[row['name']]['type'] == row['type'], 'required type preserved')
history = json.loads((OUT / 'NORMAL_HISTORY.json').read_text())
before, after = history['before'], history['after']
check(len(before['events']) == 1024 and len(after['events']) == 1025, 'complete before and after history')
check(after['events'][:-1] == before['events'], 'all old history fields unchanged')
for i, row in enumerate(before['events'], 1):
    check(len(row) == 12 and row[1:3] == [i, i] and row[8] == 'grant', 'normal typed-table history')
expected_terminal = before['events'][-1].copy()
expected_terminal[1], expected_terminal[8], expected_terminal[9] = 1025, 'revoke', 10241
check(after['events'][-1] == expected_terminal, 'terminal-only successor preserves all other fields')
capability = expected_terminal[0]
check(before['heads'] == [[capability, 1024]] and after['heads'] == [[capability, 1025]], 'exact head advance')
for key in ('migration_records_preserved', 'rollback_schema_and_records_preserved',
            'extension_schema_and_records_preserved', 'sqlite_reopen_verified', 'input_postimages_verified'):
    check(result[key] is True, 'original execution check: ' + key)
check(result['rust_sqlx_test_executed'] is False, 'Rust gate remains unexecuted')
check(result['cpu_seconds'] < 20 and result['wall_seconds'] < 40, 'original resource budgets')
received = {'schema': 'hepta.root.federation-terminal.schema-reception.v1', 'normal': True,
            'checks': checks, 'actual_result': pins(result_raw), 'actual_outputs': files,
            'old_oracle': old['sha256'], 'candidate_oracle': new['sha256'],
            'required_object_count': 131, 'changed_required_objects': changed,
            'normal_sqlite_execution': True, 'migration_reexecuted_by_receiver': False,
            'rust_sqlx_executed': False, 'production_gate': 'PENDING_RUST_SQLX_CI',
            'original_source': observation['request'], 'sqlite_version': result['sqlite_version']}
(BASE / 'ROOT_NORMAL.json').write_text(json.dumps(received, indent=2) + '\n')
print(json.dumps(received))
