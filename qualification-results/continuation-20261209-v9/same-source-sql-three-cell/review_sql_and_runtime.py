"""Rejoin retained SQL and runtime evidence without new model or owner execution."""

from pathlib import Path
import hashlib
import json
import time


ROOT = Path(__file__).parent


def read(path):
    return json.loads(path.read_bytes())


def pin(path, expected):
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == expected['sha256'], str(path)
    if 'bytes' in expected:
        assert len(raw) == expected['bytes'], str(path)
    return raw


def matching(value, schema):
    pending, found = [value], []
    while pending:
        current = pending.pop()
        if isinstance(current, dict):
            if current.get('schema') == schema:
                found.append(current)
            pending.extend(current.values())
        elif isinstance(current, list):
            pending.extend(current)
    assert len(found) == 1, (schema, len(found))
    return found[0]


started, cpu = time.monotonic_ns(), time.process_time_ns()
sql = ROOT / 'sql'
inventory = read(sql / 'derived/INVENTORY.json')
for item in inventory:
    pin(sql / item['path'], item)
assert len(inventory) == 734
app = read(sql / 'ordinary/APPLICATION-RESULT.json')
facts = read(sql / 'derived/ORIGINAL-FACTS.json')
pin(sql / 'ordinary/APPLICATION-RESULT.json', {'sha256': facts['application_sha256']})
assert app['errors'] == [] and app['qualified'] is False
result = app['result']
assert read(sql / 'ordinary/NEXT-TASK-OUTCOME.json') == result
assert result['status'] == 'GOAL_CONFIRMED_BY_FRESH_ORDINARY_READ'
assert result['final_goal_observed'] and result['final_sqlite']['world'][0]['value'] == 46
manifest = read(sql / 'MANIFEST.json')
release = read(sql / 'compiled-cells/CELL-PRODUCTS.json')
binary = read(sql / 'compiled-native/COMPILED-BINARY.json')
source = 'ef9d82f466744ed1d2f4307d27e540be54bb717e'
assert app['native_and_typed_source_commit'] == release['source_commit'] == binary['compiled_source_commit'] == source
pin(sql / 'compiled-native/COMPLETE-NATIVE-SOURCE-GRAPH.json', {'sha256': release['source_graph_sha256']})
for field, name in [('cell_product', 'conditional_tool_decision'),
                    ('skill_product', 'sql_skill_execution'), ('verification_product', 'verification_sql')]:
    product = manifest[field]
    assert product['source_commit'] == release['products'][name]['compiled_source_commit'] == source
    assert product['binary_sha256'] == release['products'][name]['sha256']
commands = app['actual_native_commands']
assert len(commands) == 8 and len({item['pid'] for item in commands}) == 8
for command in commands:
    assert command['terminal'] == {'pid': command['pid'], 'returncode': 0, 'signals': [], 'waited': True}
    assert command['archive_errors'] == [] and command['binary_sha256'] == binary['sha256']
    for suffix, field in [('REQUEST.json', 'request'), ('RECEIPT.json', 'receipt'),
                          ('STDOUT.bin', 'stdout'), ('STDERR.bin', 'stderr')]:
        pin(sql / 'ordinary' / (command['label'] + '-' + suffix),
            {'bytes': command[field + '_bytes'], 'sha256': command[field + '_sha256']})
remote_root = Path('/data/hepta-ordinary-sql-three-cell-ef9d82-release-20261209-v1')
uses = result['conditional_uses']
assert len(uses) == 5
statuses = []
for use in uses:
    completed_raw = pin(sql / Path(use['completion']['path']).relative_to(remote_root), use['completion'])
    completed = json.loads(completed_raw)
    ack = json.loads(pin(sql / Path(use['custody_ack']['path']).relative_to(remote_root), use['custody_ack']))
    assert ack == {'schema': 'hepta.retained-tool-model-use-completion-ack.v1',
                   'completed_inference': True, 'report_bytes': len(completed_raw),
                   'report_sha256': hashlib.sha256(completed_raw).hexdigest()}
    assert completed['completed_inference'] and completed['original_use_return']['final_postcheck']['boundary_checked']
    receipt = json.loads(pin(sql / Path(use['native_receipt']['path']).relative_to(remote_root), use['native_receipt']))
    native = matching(receipt, 'hepta.ordinary-retained-tool-model-result.v1')
    assert native['original_error'] is None
    assert native['completion'] == native['namespace_postcheck'] == native['memory_close'] == {'Ok': None}
    assert use['model_sha256'] == result['learned']['sha256']
    assert use['expires_at_unix_ms'] - use['prepared_at_unix_ms'] == 5000
    assert use['prepared_at_unix_ms'] <= use['admission_at_unix_ms'] <= use['final_postcheck_at_unix_ms'] < use['expires_at_unix_ms']
    statuses.append(use['decision']['status'])
assert statuses == ['CONDITIONAL_STAGE_PROPOSAL', 'AWAIT_FRESH_STAGE_READ',
                    'CONDITIONAL_COMMIT_PROPOSAL', 'AWAIT_FRESH_GOAL_READ', 'OBSERVED_GOAL_STOP']
assert uses[-1]['prepared_at_unix_ms'] > result['learned']['expires'] * 1000
for active_key, history_key in [('typed_cell_receipts', 'historical_cell_readbacks'),
                               ('typed_skill_receipts', 'historical_skill_readbacks')]:
    active, history = result[active_key], result[history_key]
    assert len(active) == len(history) == 5
    for current, restored in zip(active, history, strict=True):
        assert current['checkpoint_after'] == restored['checkpoint_after']
        assert restored['mode'] == 'replay' and restored['before_sequence'] == restored['after_sequence'] == 5
        assert restored.get('model_calls', restored.get('actual_owner_calls')) == 0
for verifier in result['typed_verification_receipts']:
    observation = verifier['observation']
    assert observation['consistent'] and observation['source_mutations'] == 0
    replay = observation['skill_replay_proof']
    assert replay['actual_owner_calls_during_replay'] == 0
    assert replay['skill_state_sha256_before'] == replay['skill_state_sha256_after']
assert result['typed_verification_receipts'][-1]['observation']['observed_goal']

runtime = ROOT / 'runtime'
rt_inventory = read(runtime / 'INVENTORY.json')
for item in rt_inventory:
    pin(runtime / 'originals' / item['name'], item)
assert len(rt_inventory) == 55
deployed = read(runtime / 'originals/RESULT.json')
copies = read(runtime / 'originals/COPIED-FILES.json')
links = read(runtime / 'originals/MAPPED-SYMLINKS.json')
rosters = read(runtime / 'originals/ORIGINAL-ROSTERS.json')
assert deployed['completed'] and len(copies) == deployed['files'] == 31333
assert len(links) == deployed['symlinks'] == 1051
assert sum(row['copied_bytes'] for row in copies) == deployed['copied_bytes']
mapped = {row['destination_path']: row for row in copies}
assert len(mapped) == len(copies)
changed = [row for row in copies if (row['copied_bytes'], row['copied_sha256']) !=
           (row['original_bytes'], row['original_sha256'])]
assert len(changed) == 1 and changed[0]['destination_path'].endswith('/venv/pyvenv.cfg')
assert sum(row['kind'] == 'file' for entries in rosters.values() for row in entries) == len(copies)
assert sum(row['kind'] == 'symlink' for entries in rosters.values() for row in entries) == len(links)
qualified = read(runtime / 'originals/import-qualification-v2/RESULT.json')
child = read(runtime / 'originals/import-qualification-v2/CHILD-RESULT.json')
pin(runtime / 'originals/import-qualification-v2/CHILD-RESULT.json', {'sha256': qualified['child_result_sha256']})
assert qualified['completed'] and qualified['actual_child_return']['returncode'] == 0
modules = read(runtime / 'originals/import-qualification-v2/IMPORTED-MODULES.json')
assert len(modules['physical']) == child['physical_modules'] == 2110
aliases = []
for module in modules['physical']:
    if module['qualification_source_module']:
        pin(runtime / 'originals/import-qualification-v2/SOURCE.py', module)
        aliases.append(module['module'])
    else:
        expected = mapped[module['path']]
        assert (module['bytes'], module['sha256']) == (expected['copied_bytes'], expected['copied_sha256'])
assert sorted(aliases) == ['__main__', '__mp_main__']
mappings = read(runtime / 'originals/import-qualification-v2/FILE-MAPPINGS.json')
assert len(mappings) == child['file_mappings'] == 41
for mapping in mappings:
    if mapping['copied_runtime_file']:
        expected = mapped[mapping['path']]
        assert (mapping['bytes'], mapping['sha256']) == (expected['copied_bytes'], expected['copied_sha256'])
assert child['original_runtime_paths_observed'] == []
first_return = read(runtime / 'originals/import-qualification-v1/IMPORT-CHECK-RETURN.json')
assert first_return['returncode'] == 1
review = {'schema': 'hepta.root.sql-and-runtime-original-rejoin.v1', 'passed': True,
          'sql_archive_sha256': '19908d7408d2609af8bf6ed869bb0d1846427482275f5aa2a3b13b73d853e029',
          'runtime_archive_sha256': '6083557f163b000a8e7a5a153e8225b8bf25583ed27560aca787c4a4cd275f9b',
          'sql_verified_members': len(inventory), 'runtime_verified_originals': len(rt_inventory),
          'native_commands': len(commands), 'model_uses': len(uses), 'typed_cell_dispatches': 15,
          'cold_history_reads': 10, 'actual_goal': result['final_sqlite']['world'][0]['value'],
          'decision_statuses': statuses, 'source_commit': source,
          'sql_application_wall_ns': app['wall_ns'], 'copied_files': len(copies),
          'mapped_symlinks': len(links), 'physical_imports': len(modules['physical']), 'file_mappings': len(mappings),
          'first_import_failure_module_recorded': False,
          'actual_qualification_source_aliases': aliases,
          'review_new_native_calls': 0, 'review_new_model_calls': 0, 'scientific_n': 0,
          'adoption': 'NO_ADOPTION', 'system_benefit_established': False,
          'wall_ns': time.monotonic_ns() - started, 'process_cpu_ns': time.process_time_ns() - cpu}
output = ROOT / 'ROOT-SQL-AND-RUNTIME-REVIEW.json'
with output.open('x') as stream:
    json.dump(review, stream, sort_keys=True, indent=2)
    stream.write('\n')
print(json.dumps(review, sort_keys=True))
