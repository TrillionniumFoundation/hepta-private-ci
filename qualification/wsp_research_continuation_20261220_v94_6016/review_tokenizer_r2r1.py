"""Root byte/AST and transport review; does not run guard or tokenizer."""
import ast
import base64
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BENCH = ROOT.parent / 'wsp_new_country_benchmark_v93'
NEW = BENCH / 'tokenizer_transport_recovery_v2r1'
OLD = BENCH / 'tokenizer_transport_recovery_v2'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def audit_package(path, expected):
    raw = (path / 'READY_FOR_ROOT_REVIEW.json').read_bytes()
    assert pin(raw) == expected
    value = json.loads(raw)
    total = 0
    for item in value['files']:
        member = (path / item['path']).resolve()
        assert member.is_relative_to(BENCH.resolve()) and member.is_file()
        body = member.read_bytes()
        assert pin(body) == {k: item[k] for k in ('bytes', 'sha256')}
        total += len(body)
    assert len(value['files']) == value['file_count'] == 33 and total == value['total_bytes']
    return value, pin(raw)


def main():
    oldready, oldpin = audit_package(OLD, {'bytes': 6753, 'sha256': '7257245b2033c7063e593ca480b2fbbbf6c48efcb58ffa91f3f20e452d3e2ef0'})
    ready, readypin = audit_package(NEW, {'bytes': 6888, 'sha256': '7a8a3afc1ebd46ccdc01965e149f3936c15c1b410000f522297244e5177c607c'})
    oldworker = (OLD / 'source/tokenizer_only_worker.py').read_bytes()
    worker = (NEW / 'source/tokenizer_only_worker.py').read_bytes()
    assert pin(worker) == {'bytes': 6293, 'sha256': 'bc95df54c11cbd5951b5eb5027f0d9aff99fb8094b1f1fa1310f23d6927e188b'}
    def without_guard(tree):
        return ast.dump(ast.Module(body=[n for n in tree.body if not isinstance(n, ast.Import)
                            and not (isinstance(n, ast.ClassDef) and n.name == 'NoTargetFrameworks')],
                                   type_ignores=[]), include_attributes=False)
    before, after = ast.parse(oldworker), ast.parse(worker)
    assert without_guard(before) == without_guard(after)
    imports = lambda tree: [x.name for n in tree.body if isinstance(n, ast.Import) for x in n.names]
    assert sorted(imports(after)) == sorted(imports(before) + ['importlib.machinery'])
    manager = (NEW / 'source/admit_new32_once.py').read_bytes()
    assert manager == (OLD / 'source/admit_new32_once.py').read_bytes()
    sraw = (NEW / 'QUALIFICATION_SPEC_RECOVERY_V2R1.private.json').read_bytes()
    spec = json.loads(sraw)
    oldspec = json.loads((OLD / 'QUALIFICATION_SPEC_RECOVERY_V2.private.json').read_bytes())
    allowed = {'schema', 'root', 'stage_root', 'stage_inputs', 'import_guard_amendment', 'R2_draft_dispatched'}
    assert {k: v for k, v in spec.items() if k not in allowed} == {k: v for k, v in oldspec.items() if k not in allowed}
    for name, value in spec['stage_inputs'].items():
        if name != 'tokenizer_only_worker.py':
            assert value == oldspec['stage_inputs'][name]
    assert spec['stage_inputs']['tokenizer_only_worker.py'] == pin(worker)
    original = json.loads((BENCH / 'tokenizer_admission/QUALIFICATION_SPEC.private.json').read_bytes())
    assert spec['packages'] == original['packages'] and spec['public_objects'] == original['public_objects']
    assert len(spec['packages']) == 19 and len(spec['public_objects']) == 6
    setupraw = (BENCH / 'tokenizer_admission/actual_qualification/SETUP_RESULT.private.json').read_bytes()
    setup = json.loads(setupraw)
    assert pin(setupraw) == spec['prior_failed_setup_identity'] and setup['costs'] == spec['prior_failed_costs']
    assert setup['completed'] is False and setup['children'] == [] and setup['costs']['tokenizer_child_attempts'] == 0
    invraw = (BENCH / 'tokenizer_admission/actual_qualification/REUSABLE_OBJECT_INVENTORY.private.json').read_bytes()
    assert pin(invraw) == spec['reuse_inventory_identity'] and json.loads(invraw) == spec['reuse_inventory']
    rows = spec['reuse_inventory']['objects']
    complete = [x for x in rows if x['state'] == 'complete_reported_and_full_identity_verified_by_original_driver']
    partial = [x for x in rows if x['state'] == 'partial_retained_read_only']
    assert len(rows) == 25 and len(complete) == 23 and len(partial) == 2
    assert sum(x['identity']['bytes'] for x in complete) == 39010997
    assert sum(x['identity']['bytes'] for x in partial) == 8388608
    assert sum(x['record']['bytes'] - x['identity']['bytes'] for x in partial) == 6381688
    assert spec['maximum_download_bytes'] == 6381688
    assert spec['maximum_concurrency'] == spec['maximum_logical_GET'] == spec['maximum_metadata_HEAD'] == 2
    assert spec['maximum_full_body_fallbacks'] == spec['automatic_retries'] == 0
    stage = json.loads((NEW / 'stage_proposal/STAGE_MANIFEST.private.json').read_bytes())
    assert len(stage['uploads']) == stage['file_count'] == 8 and stage['total_bytes'] == 199919
    for item in stage['uploads']:
        i = item['index']
        cr = (NEW / ('stage_proposal/UPLOAD_%02d_CHUNK.private.json' % i)).read_bytes()
        mr = (NEW / ('stage_proposal/UPLOAD_%02d_COMMIT.private.json' % i)).read_bytes()
        chunk, commit = json.loads(cr), json.loads(mr)
        body = base64.b64decode(chunk['data_base64'], validate=True)
        assert pin(cr) == item['chunk_request'] and pin(mr) == item['commit_request']
        assert pin(body) == {k: item[k] for k in ('bytes', 'sha256')}
        assert body == Path(item['local_path']).read_bytes()
        assert chunk['path'] == commit['path'] == item['remote_path']
        assert chunk['host'] == commit['host'] == 'desktop'
        assert chunk['expected_version'] == commit['expected_version'] == 'absent'
        assert chunk['upload_id'] == commit['upload_id'] and chunk['offset'] == 0 and len(body) <= 262144
        assert commit['size'] == len(body) and commit['sha256'] == pin(body)['sha256']
    request_raw = (NEW / 'QUALIFICATION_RECOVERY_REQUEST_AWAIT_ROOT_REVIEW.private.json').read_bytes()
    request = json.loads(request_raw)
    assert pin(request_raw)['sha256'] == ready['qualification_request_sha256']
    assert request['args'][-1] == pin(sraw)['sha256'] and request['timeout_seconds'] == 570
    assert request['memory_max_bytes'] == 2147483648 and request['cpu_quota_percent'] == 100 and request['nice'] == 19
    fixture_raw = (NEW / 'FINITE_QUALIFICATION_REQUEST_AWAIT_ROOT_REVIEW.json').read_bytes()
    fixture = json.loads(fixture_raw)
    assert pin(fixture_raw)['sha256'] == ready['finite_fixture_request_sha256']
    assert fixture['source'] == pin((NEW / 'qualify_import_guard_once.py').read_bytes())
    assert fixture['test_count'] == 8 and fixture['CPU_soft_hard'] == [2, 3] and fixture['signal_wall_seconds'] == 5
    result = {
        'schema': 'root-new32-R2R1-source-and-conditional-execution-review-v1',
        'completed': True, 'frozen_R2R1_package': readypin, 'frozen_R2_package_preserved': oldpin,
        'files_verified': 66, 'bytes_verified': ready['total_bytes'] + oldready['total_bytes'],
        'manager': pin(manager), 'tokenizer_child': pin(worker), 'spec': pin(sraw),
        'sole_setup_request': pin(request_raw), 'finite_fixture_request': pin(fixture_raw),
        'old_main_and_all_non_guard_AST_unchanged': True,
        'official_fixed_source_availability_probe_read': True,
        'full_wheel_member_equivalence_claimed': False,
        'original_failed_setup': pin(setupraw), 'original_tokenizer_calls': 0,
        'authorize_one_frozen_eight_case_finite_fixture': True,
        'fixture_acceptance': 'actual exit zero, eight pass, full result and source identity unchanged',
        'conditional_authorize_create_only_stage_after_fixture_acceptance': True,
        'stage_files': 8, 'stage_bytes': 199919,
        'conditional_authorize_one_frozen_R2R1_setup_after_all8_complete_byte_readback': True,
        'suffix_GET_max': 2, 'HEAD_max': 2, 'network_suffix_bytes_max': 6381688,
        'full_body_fallbacks_or_automatic_retry': 0,
        'whole_preparation_controller_seconds': 570,
        'tokenizer_API_call_limit': 462,
        'retain_original_failure_and_cumulative_setup_costs': True,
        'independent_new_binder_review_required_after_real_admission': True,
        'GPU_H_or_model_or_editor_or_training_execution_authorized': False,
        'production_changes_authorized': False,
        'new_model_tokenizer_guard_fixture_or_network_calls_by_this_review': 0,
    }
    raw = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    path = ROOT / 'W_NEW32_TOKENIZER_R2R1_ROOT_REVIEW.json'
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    assert path.read_bytes() == raw
    print(json.dumps({'completed': True, 'review': pin(raw), 'new_science_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
