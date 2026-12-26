"""Read retained actual artifacts only; no compiler, oracle, model or native calls."""
from pathlib import Path
import hashlib
import json
import struct
import time

ROOT = Path('/workspace/scratch/601614ff46a5/research_resume21')
QUAL = ROOT / 'hia_common/dual_block_qualified_v1'
PREP = ROOT / 'hia_common/dual_block_execution_preparation_v1'
ACTUAL = Path('/tmp/wsp601614-dual-coordinate-block-functional-20261220-v1')
WORKER = ACTUAL / 'worker'
DEST = ROOT / 'ROOT_NATIVE32_SAVED_ARTIFACT_REVIEW.json'

def read(path):
    assert path.is_file() and not path.is_symlink(), str(path)
    return path.read_bytes()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def js(path):
    return json.loads(read(path))

def pin(path):
    raw = read(path)
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}

assert not DEST.exists()
started = time.process_time()
result = js(QUAL / 'RESULT.json')
launch = js(QUAL / 'LAUNCH_RESULT.json')
protocol = js(PREP / 'PROTOCOL_FROZEN.json')
calls = js(QUAL / 'CALL_RESULTS.json')
cases = js(QUAL / 'FIXTURE_MANIFEST.json')['cases']
inventory = js(QUAL / 'OUTPUT_INVENTORY.json')['files']
assert result['passed'] and launch['passed'] and launch['child_returncode'] == 0
assert result['source_function_entries'] == protocol['source_entry_caps'] == launch['source_function_entries']
assert len(calls) == len(cases) == 32
assert [c['name'] for c in calls] == protocol['case_names']
verified_bytes = 0
for record in inventory:
    raw = read(WORKER / record['path'])
    assert len(raw) == record['bytes'] and sha(raw) == record['sha256'], record['path']
    verified_bytes += len(raw)
for name in ['RESULT.json', 'CALL_RESULTS.json', 'FIXTURE_MANIFEST.json',
             'OUTPUT_INVENTORY.json', 'DUAL_BLOCK_RESEARCH_PROFILE.json',
             'BUILD_RECEIPT.json', 'EMISSION_RECEIPT.json', 'COMMAND_LOG.json',
             'dual_coordinate_block.so']:
    assert read(QUAL / name) == read(WORKER / name), name
assert read(QUAL / 'LAUNCH_RESULT.json') == read(ACTUAL / 'LAUNCH_RESULT.json')
attempted = committed = 0
returns = {}
for call, case in zip(calls, cases):
    assert call['ordinal'] == case['ordinal'] and call['name'] == case['name']
    assert call['passed'] and call['ABI_status_high32'] == 0
    code = call['full_u64_return']
    assert code == call['expected_full_u64_return'] == case['expected_return'] == protocol['expected_core_returns'][call['name']]
    returns[code] = returns.get(code, 0) + 1
    for flag in ['canaries_unchanged', 'complete_output_equal', 'inputs_physically_readonly',
                 'mxcsr_preserved_and_original_restored', 'readonly_inputs_unchanged']:
        assert call[flag] is True
    for index, source in enumerate(case['inputs']):
        raw = read(WORKER / source['path'])
        assert len(raw) == source['bytes'] and sha(raw) == source['sha256'] == call['input_readback_sha256'][index]
    expected = read(WORKER / case['expected_output']['path'])
    actual = read(WORKER / call['output']['path'])
    assert actual == expected
    assert len(actual) == call['output']['bytes'] == case['output_bytes']
    assert sha(actual) == call['output']['sha256'] == case['expected_output']['sha256']
    assert call['mxcsr_before_target'] == call['mxcsr_after_target']
    assert call['original_mxcsr'] == call['mxcsr_restored']
    if case['pre_store_refusal']:
        assert call['pre_store_refusal_output_unchanged'] is True
    state = call.get('state_summary', {})
    attempted += state.get('attempted_in_call', 0)
    committed += state.get('completed_in_call', 0)
assert (attempted, committed) == (527, 523)
edges = []
for index in range(1, 4):
    before = read(WORKER / f'native_outputs/{index-1:02}.bin')
    wire = read(WORKER / f'fixtures/{index:02}.wire')
    header = struct.unpack_from('<16Q', wire)
    d, m = header[2], header[3]
    assert wire[288:320] == hashlib.sha256(before).digest()
    assert wire[384+8*d:384+16*d] == before[384:384+8*d]
    assert wire[384+16*d:384+16*d+8*m] == before[384+8*d:384+8*(d+m)]
    edges.append({'from': index-1, 'to': index, 'actual_previous_output_sha256': sha(before)})
assert result['kernel_sha256'] == sha(read(QUAL / 'dual_coordinate_block.so')) == '47f4415cf7a44cf34f2a255f756f1c805c3f281c76178e453983f5ff9d950f28'
assert launch['wait4_usage']['CPU_seconds'] <= 30
assert launch['worker_reported_self_plus_reaped_children_CPU_seconds'] <= 30
for flag in ['NDU_quality_admission', 'actual_checkpoint_or_model_qualification', 'production_admission', 'feasibility_or_optimality_admission']:
    assert result[flag] is False
out = {
    'schema': 'hepta.root.native32.saved-artifact-review.v1',
    'passed': True,
    'scope': 'independent read and byte verification of one previously completed actual run',
    'original_execution_key': result['execution_key'],
    'original_result': pin(QUAL / 'RESULT.json'),
    'protocol': pin(PREP / 'PROTOCOL_FROZEN.json'),
    'actual_inventory_members_verified': len(inventory),
    'actual_inventory_payload_bytes_verified': verified_bytes,
    'cases': 32, 'complete_outputs_equal_saved_reference': 32,
    'return_counts': returns, 'attempted': attempted, 'committed': committed,
    'actual_predecessor_edges_verified': edges,
    'actual_wait4_CPU_seconds': launch['wait4_usage']['CPU_seconds'],
    'actual_worker_self_and_children_CPU_seconds': launch['worker_reported_self_plus_reaped_children_CPU_seconds'],
    'CPU_observations_overlap_and_must_not_be_added': True,
    'new_native_compiler_reference_model_solver_training_calls': 0,
    'NDU_quality_admission': False, 'production_admission': False,
    'root_readback_CPU_seconds': time.process_time() - started,
}
with DEST.open('xb') as stream:
    stream.write((json.dumps(out, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode())
print(json.dumps(out, ensure_ascii=False, sort_keys=True))
