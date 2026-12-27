"""Source-only cross-check and immutable review inventory; never import science."""
from pathlib import Path
import ast
import base64
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parent


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2)+'\n').encode()
    with (ROOT/name).open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return pin(raw)


def main():
    cloud = (ROOT/'CLOUD_A_REDUCED_FROZEN.py').read_bytes()
    literals = {}
    for n in ast.parse(cloud).body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            if n.targets[0].id in ('SOURCE', 'PARENT', 'CONFIG'):
                literals[n.targets[0].id] = ast.literal_eval(n.value)
    closure = json.loads((ROOT/'SOURCE_CLOSURE_FROZEN.json').read_bytes())
    assert pin(cloud) == closure['cloud'] and len(literals['SOURCE']) == 22
    for name, (raw, size, sha) in literals['SOURCE'].items():
        assert pin(raw) == {'bytes': size, 'sha256': sha} == closure['source_modules'][name]
        if name in closure['source_paths_for_new_modules']:
            assert raw == (ROOT/name).read_bytes()
    assert len(literals['PARENT']) == 3
    for name, raw in literals['PARENT'].items():
        assert pin(raw) == closure['parent_sources'][name]
    config = literals['CONFIG']
    assert config['phase'] == 'A' and config['input_spec'] == json.loads((ROOT/'INPUT_SPEC_FROZEN.private.json').read_bytes())
    manifest = json.loads((ROOT/'PRIVATE_INPUT_MANIFEST_A.json').read_bytes())
    assert config['key'] == manifest['owning_task'] == closure['scientific_key']
    assert manifest['total_bytes'] == sum(x['bytes'] for x in manifest['files']) == 7109135
    uploads = json.loads((ROOT/'UPLOAD_REQUEST_INDEX.json').read_bytes())
    grouped = {}
    for item in uploads:
        raw = (ROOT/item['request']).read_bytes()
        assert pin(raw) == item['request_pin']
        request = json.loads(raw)
        assert request['expected_version'] == 'absent' and request['host'] == 'rog'
        state = grouped.setdefault(request['upload_id'], {'offset': 0, 'parts': [], 'committed': False})
        assert not state['committed']
        if request['action'] == 'chunk':
            chunk = base64.b64decode(request['data_base64'], validate=True)
            assert pin(chunk) == item['chunk'] and len(chunk) <= 262144
            assert request['offset'] == state['offset']
            state['offset'] += len(chunk)
            assert state['offset'] == item['expected_next_offset']
            state['parts'].append(chunk)
        else:
            assert request['action'] == 'commit'
            full = b''.join(state['parts'])
            assert pin(full) == item['whole_file'] == {'bytes': request['size'], 'sha256': request['sha256']}
            if request['path'].endswith('.py'):
                assert full == cloud
            else:
                assert full == (ROOT/'prepared_inputs/RETAINED_ORIGINAL_WORDS_DELTA.private.zip').read_bytes()
            state['committed'] = True
    assert len(grouped) == 2 and all(x['committed'] for x in grouped.values())
    stage_source = (ROOT/'STAGE_SOURCE_FROZEN.py').read_text()
    stage = json.loads((ROOT/'STAGE_REQUEST_FROZEN.json').read_bytes())
    assert stage['stdin'] == stage_source and stage['args'] == ['-I', '-S', '-B', '-']
    stage_literals = {n.targets[0].id: ast.literal_eval(n.value)
        for n in ast.parse(stage_source).body if isinstance(n, ast.Assign)
        and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
        and n.targets[0].id == 'EXPECTED'}
    assert stage_literals['EXPECTED'] == pin((ROOT/'PRIVATE_INPUT_MANIFEST_A.json').read_bytes())
    call = next(n for n in ast.walk(ast.parse(stage_source)) if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute) and n.func.attr == 'b64decode')
    assert base64.b64decode(ast.literal_eval(call.args[0]), validate=True) == (ROOT/'PRIVATE_INPUT_MANIFEST_A.json').read_bytes()
    plan = json.loads((ROOT/'PLAN_REQUEST_FROZEN.json').read_bytes())
    args = plan['args']
    assert args[args.index('--request-id')+1] == config['key']
    assert args[args.index('--timeout')+1] == '60' and args.count('--artifact') == 30
    assert '--colab-private-inputs-v1' in args
    execute = json.loads((ROOT/'EXECUTE_REQUEST_AWAIT_ACTUAL_PLAN_REVIEW.json').read_bytes())
    assert execute['args'] == ['execute', '--request-id', config['key']] and execute['timeout_seconds'] == 1500
    collect = json.loads((ROOT/'COLLECT_AFTER_TERMINAL_REQUEST_FROZEN.json').read_bytes())
    assert collect['args'] == ['collect', '--request-id', config['key'], '--max-bytes', '67108864']
    checks = {'schema': 'v98-static-package-byte-validation-v1', 'completed': True,
        'source_literals': 22, 'parent_source_literals': 3, 'new_module_files': 5,
        'all_literal_and_actual_file_bytes_equal': True,
        'original_private_contract_fields_preserved': True,
        'all_upload_bytes_and_offsets_equal_frozen_files': True,
        'stage_stdin_and_manifest_literal_equal_actual_files': True,
        'cloud': pin(cloud), 'private_input_total_bytes': 7109135,
        'new_scientific_imports_solver_or_model_calls': 0,
        'actual_control_or_science_dispatched_by_this_script': 0,
        'final_B_admission': 'same V95 raw exact + actual RN32 storage/box + P196 square16',
        'guarded_fixed_tau_pass_is_a_separate_field': True}
    write('STATIC_PACKAGE_VALIDATION.json', checks)
    files = []
    for path in sorted(ROOT.rglob('*')):
        if path.is_file() and path.name not in ('SOURCE_FREEZE.json', 'ROOT_REVIEW_ENTRY.json'):
            raw = path.read_bytes()
            files.append({'path': str(path.resolve()), 'relative_path': str(path.relative_to(ROOT)), **pin(raw)})
    freeze = {'schema': 'v98-source-control-input-review-freeze-v1',
        'source_only_science_not_dispatched': True, 'files': files,
        'file_count': len(files), 'total_bytes': sum(x['bytes'] for x in files)}
    fp = write('SOURCE_FREEZE.json', freeze)
    entry = {'schema': 'v98-root-review-entry-v1', 'root': str(ROOT),
        'protocol': 'PROTOCOL_ZH.md', 'freeze': fp, 'cloud': pin(cloud),
        'read_new_scientific_files': ['reduced_joint_core.py', 'reduced_saved_inputs.py', 'job_a_worker.py',
            'admitted_entry.py', 'evidence_adapter.py'],
        'read_source_and_transport_builders': ['freeze_source_only.py', 'prepare_reduced_word_transport.py',
            'prepare_control_requests.py', 'freeze_review_package.py'],
        'actual_input_preparation_only': 'PREPARATION_ACTUAL_TOOL_RECEIPT.json',
        'request_stage': 'STAGE_REQUEST_FROZEN.json', 'request_plan': 'PLAN_REQUEST_FROZEN.json',
        'request_execute_not_yet_authorized': 'EXECUTE_REQUEST_AWAIT_ACTUAL_PLAN_REVIEW.json',
        'cloud_sources_unchanged_except_five_files': True,
        'no_actor_before_separate_B_admission_and_actual_seed_review': True,
        'root_full_source_review_then_normal_stage_and_plan_expected': True,
        'actual_source_resource_and_input_bound_plan_review_before_execute': True,
        'scientific_counter_limits': {'LP': 1, 'maxiter': 1000, 'RN32': 155,
            'Q_exact_products': 915173, 'C_exact_products': 146008,
            'guard_mapping_exact_products': 146008, 'exact_square_terms': 204,
            'Actor': 0, 'DP': 0, 'new_worlds': 0, 'new_entropy': 0},
        'official_resources': {'CPU_soft': 45, 'CPU_hard': 46, 'wall': 60, 'AS_bytes': 1073741824},
        'cooperative_post_packet_gate': {'CPU': 40, 'child_wall': 55},
        'final_RESULT_reserve_is_separate': {'CPU': 44, 'alarm_from_child_start': 58}}
    ep = write('ROOT_REVIEW_ENTRY.json', entry)
    print(json.dumps({'completed': True, 'files': len(files), 'bytes': freeze['total_bytes'],
        'source_freeze': fp, 'root_review_entry': ep, 'new_solver_or_model_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
