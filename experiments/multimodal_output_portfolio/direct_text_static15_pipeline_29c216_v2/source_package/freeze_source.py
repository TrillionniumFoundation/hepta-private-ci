"""Author metadata only: read bytes/JSON/AST, never import the candidate."""
from pathlib import Path
import ast
import base64
import difflib
import gzip
import hashlib
import io
import json
import os
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'source'
META = ROOT / 'metadata'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=True,
                       allow_nan=False) + '\n').encode()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def save(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    require(path.read_bytes() == raw, 'Author complete byte readback: ' + str(path))
    return {'path': str(path), **pin(raw)}


def literal(node):
    """Only literal metadata and integer shifts, not eval/exec/import."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.List):
        return [literal(x) for x in node.elts]
    if isinstance(node, ast.Tuple):
        return tuple(literal(x) for x in node.elts)
    if isinstance(node, ast.Dict):
        return {literal(k): literal(v) for k, v in zip(node.keys, node.values)}
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.LShift):
        a, b = literal(node.left), literal(node.right)
        require(type(a) is int and type(b) is int and 0 <= b <= 40, 'Metadata integer shift')
        return a << b
    raise ValueError('No candidate expression evaluation in metadata assembly')


def source_literals(raw):
    result = {}
    for node in ast.parse(raw).body:
        if isinstance(node, ast.Assign):
            require(len(node.targets) == 1 and isinstance(node.targets[0], ast.Name), 'Metadata assignment')
            result[node.targets[0].id] = literal(node.value)
    return result


def source_zip(files):
    target = io.BytesIO()
    with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, body in sorted(files.items()):
            info = zipfile.ZipInfo('source/' + name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100600 << 16
            z.writestr(info, body)
    raw = target.getvalue()
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        require(z.namelist() == ['source/' + n for n in sorted(files)], 'Complete source ZIP namespace')
        for name, body in files.items():
            with z.open('source/' + name) as f:
                actual = f.read(len(body) + 1)
                require(actual == body and not f.read(1), 'Complete source member SHA/CRC/EOF')
    return raw


def main():
    require(not (SOURCE / 'SOURCE_MANIFEST.json').exists(), 'Freeze once; do not mutate a sealed package')
    files = {}
    ast_rows = []
    for path in sorted(SOURCE.rglob('*')):
        require(not path.is_symlink(), 'No source symlink')
        if not path.is_file():
            continue
        name, raw = path.relative_to(SOURCE).as_posix(), path.read_bytes()
        require('__pycache__' not in name and len(raw) <= 2 << 20, 'Bounded original source member')
        files[name] = raw
        if name.endswith('.py'):
            tree = ast.parse(raw, filename=name)
            compile(tree, name, 'exec', dont_inherit=True)
            ast_rows.append({'name': name, **pin(raw)})
    require(len(files) == 148 and len(ast_rows) == 83, 'Fixed complete source closure')
    data = json.loads(files['DATA_BINDINGS.json'])
    inheritance = []
    for name, expected in data['source_inheritance'].items():
        require(pin(files[name]) == {k: expected[k] for k in ('bytes', 'sha256')}, 'Original inheritance: ' + name)
        inheritance.append({'name': name, **pin(files[name])})
    require(len(inheritance) == 94, '80+12 original payloads and two original manifests')
    input_rows = []
    for label, expected in data['files'].items():
        require(pin(files[expected['file']]) == {k: expected[k] for k in ('bytes', 'sha256')}, 'Saved input: ' + label)
        input_rows.append({'label': label, 'name': expected['file'], **pin(files[expected['file']])})
    require(len(input_rows) == 30, 'Exact original30 saved inputs')
    refs = json.loads(files['REFERENCE_CONTROL_BINDING.json'])
    for label, expected in refs['files'].items():
        require(pin(files[expected['file']]) == {k: expected[k] for k in ('bytes', 'sha256')}, 'Reference original: ' + label)
        input_rows.append({'label': 'reference_control_' + label, 'name': expected['file'], **pin(files[expected['file']])})
    require(len(input_rows) == 37, 'Original30 plus seven actual reference controls')
    delta = ''.join(difflib.unified_diff(
        files['vendor_direct/direct_target_cache.py'].decode().splitlines(True),
        files['fixed_targets.py'].decode().splitlines(True),
        fromfile='unchanged/vendor_direct/direct_target_cache.py', tofile='new/fixed_targets.py'))
    require(delta.encode() == files['fixed_targets.patch'], 'Exact original128/new8 target port diff')
    contract = source_literals(files['runtime_contract.py'])
    counts = json.loads(files['COUNT_CONTRACT.json'])
    require(contract['EXPECTED_PHASE_CALLS'] == counts['success_named_call_boundaries'], 'Every phase count agrees')
    require(sum(contract['EXPECTED_PHASE_CALLS'].values()) == 201, 'Named count arithmetic')
    require(sum(counts['success_extra_snapshot_counts'].values()) == 56, 'Extra snapshot arithmetic')
    require(2 * 201 + 56 == contract['SUCCESS_LOGICAL_CAPTURES'] == 458, 'Logical capture arithmetic')
    require(contract['FAILED_NAMED_REQUEST_UPPER'] == 202, 'Bounded first refusal')
    inputs = json.loads(files['RUNTIME_INPUT_CONTRACT.json'])
    require(len(inputs['unchanged_external_files']) == inputs['external_files_total'] == 22, 'Finite actual runtime inputs')
    require(inputs['source_owned_saved_input_payload_files_total'] == 37, 'Input contract includes actual reference controls')
    require(inputs['external_files_checked_by_author_now'] == 0, 'No new remote input/data read by author')
    mf = {'schema': 'ndu.direct-text.fixed-static15.source-manifest.v1',
          'files': {name: pin(body) for name, body in files.items()}}
    mfraw = encoded(mf)
    files['SOURCE_MANIFEST.json'] = mfraw
    runtime_root = str(Path(contract['SOURCE_ROOT']).parent)
    packet = {'schema': 'ndu.direct-text.fixed-static15.source-packet.v1',
              'runtime_root': runtime_root,
              'files': {name: dict(pin(body), base64=base64.b64encode(body).decode())
                        for name, body in sorted(files.items())}}
    packet_raw = encoded(packet)
    compressed = gzip.compress(packet_raw, compresslevel=9, mtime=0)
    require(gzip.decompress(compressed) == packet_raw, 'Lossless source packet gzip')
    template = (ROOT / 'PREPARE_SOURCE.template.py').read_text()
    replacements = {'__SOURCE_SHA__': pin(mfraw)['sha256'], '__PACKET_SHA__': pin(packet_raw)['sha256'],
        '__PACKET_BYTES__': str(len(packet_raw)), '__GZIP_SHA__': pin(compressed)['sha256'],
        '__GZIP_BYTES__': str(len(compressed)), '__EXPECTED_FILES__': str(len(files)),
        '__EXPECTED_AST__': str(len(ast_rows))}
    preparer = template
    for old, new in replacements.items():
        require(preparer.count(old) == 1, 'One exact installer placeholder: ' + old)
        preparer = preparer.replace(old, new)
    compile(ast.parse(preparer, filename='PREPARE_SOURCE.py'), 'PREPARE_SOURCE.py', 'exec', dont_inherit=True)
    wire = {'schema': 'ndu.direct-text.fixed-static15.source-install-wire.v1',
            'packet_gzip_base64': base64.b64encode(compressed).decode(), 'preparer_utf8': preparer}
    wire_raw = encoded(wire)
    require(len(wire_raw) <= 1 << 20 and sum(len(b) for b in files.values()) <= 4 << 20,
            'One bounded exact source-only normal input, no hidden source splitting')
    source_zip_raw = source_zip(files)
    source_prep = {'host': 'rog', 'executable': '/usr/bin/python3.14',
        'args': ['-I', '-B', '-u', '-c', preparer], 'stdin': wire_raw.decode(),
        'cwd': '/home/qian-qi', 'timeout_seconds': 120,
        'cpu_quota_percent': 100, 'memory_max_bytes': 512 << 20, 'nice': 15,
        'idempotency_key': 'ndu-direct-text-static15-source-29c21622-20261227-v2'}
    publication_path = runtime_root + '/ROOT_ACTUAL_PUBLICATION.json'
    authorization_path = runtime_root + '/ROOT_ACTUAL_AUTHORIZATION.json'
    publication = {'schema': 'ndu.direct-text.fixed-static15.publication.v1',
        'profile': contract['PROFILE'], 'source_manifest_sha256': pin(mfraw)['sha256'],
        'source_commit': None, 'publication_verified': False,
        'scope': 'Only the original two exposed development rows; not N7 or holdout'}
    authorization = {'schema': 'ndu.direct-text.fixed-static15.authorization.v1',
        'profile': contract['PROFILE'], 'operation_key': contract['OPERATION_KEY'],
        'source_manifest_sha256': pin(mfraw)['sha256'], 'source_commit': None,
        'data_bindings_sha256': pin(files['DATA_BINDINGS.json'])['sha256'],
        'execution_authorized': False, 'fixed_rows': ['P18_08', 'P31_06'],
        'fixed_mask': 15, 'no_automatic_retry': True, 'limits': contract['LIMITS']}
    normal = {'host': 'rog', 'executable': '/usr/bin/python3.14',
        'args': ['-I', '-B', '-u', contract['SOURCE_ROOT'] + '/execute_once.py',
            '--source-sha256', pin(mfraw)['sha256'], '--publication', publication_path,
            '--publication-sha256', '__ACTUAL_PUBLICATION_SHA256__',
            '--authorization', authorization_path,
            '--authorization-sha256', '__ACTUAL_AUTHORIZATION_SHA256__'],
        'cwd': runtime_root, 'timeout_seconds': 360,
        'cpu_quota_percent': 100, 'memory_max_bytes': 2 << 30, 'nice': 15,
        'idempotency_key': contract['OPERATION_KEY']}
    static = {'schema': 'ndu.direct-text.fixed-static15.final-static.v1',
        'passed_AST_and_original_identity_only': True,
        'source_manifest': pin(mfraw), 'source_payload_files': len(files) - 1,
        'installed_files_including_manifest': len(files),
        'source_bytes_including_manifest': sum(len(x) for x in files.values()),
        'Python_AST_compile_only_count': len(ast_rows), 'Python_AST_files': ast_rows,
        'separate_installer_AST_compile_only_count': 1,
        'unchanged_inherited_files': inheritance, 'same_saved_input_payloads': input_rows,
        'source_packet': pin(packet_raw), 'compressed_packet': pin(compressed),
        'source_zip': dict(pin(source_zip_raw), members=len(files), full_SHA_CRC_EOF=True),
        'named_call_count_arithmetic': 201, 'extra_snapshots_arithmetic': 56,
        'logical_capture_count_arithmetic': 458,
        'counts_are_source_derivations_not_actual_measurements': True,
        'no_candidate_imports_or_functions_executed': True,
        'H_Git_Rust_model_native_target_or_scientific_calls': 0,
        'remote_source_installation_performed': False,
        'runtime_pass': None,
        'actual_new_wrapper_storage_or_pipeline_success': None,
        'previous_prefreeze_AST_report_scope': 'metadata/AUTHOR_STATIC.json is an earlier immutable draft check',
        'prior_author_SyntaxError_retained': 'prefreeze_static_failure_v1/RECORD.json'}
    preparation_plan = {'schema': 'ndu.direct-text.fixed-static15.preparation-plan.v1',
        'status': 'SOURCE_ONLY_NOT_SUBMITTED', 'runtime_root': runtime_root,
        'parent': '/home/qian-qi/work', 'requires_existing_owned_parent': True,
        'create_only_root_and_source_and_output': True,
        'request_key': source_prep['idempotency_key'], 'source_manifest': pin(mfraw),
        'source_packet': pin(packet_raw), 'gzip': pin(compressed),
        'wire': pin(wire_raw), 'preparer': pin(preparer.encode()),
        'source_members': len(files), 'Python_AST_compile_only': len(ast_rows),
        'limits': {'work_seconds': 90, 'CPU_soft_hard_seconds': [60, 75],
                   'normal_seconds': 120, 'AS_and_normal_memory_bytes': 512 << 20,
                   'one_stdin_wire_bytes_max': 1 << 20, 'source_total_bytes_max': 4 << 20,
                   'archive_bytes_max': 16 << 20, 'CPU_quota_percent': 100, 'nice': 15},
        'candidate_imports': 0, 'external_runtime_inputs_opened': 0,
        'model_codec_target_native_calls': 0,
        'on_unknown': 'Recover this exact key and owned source_preparation_v2/PROCESS.json; no changed-key retry',
        'actual_request_START_terminal_and_full_streams_still_required': True}
    readback_plan = {'schema': 'ndu.direct-text.fixed-static15.actual-readback-plan.v1',
        'output_root': contract['OUTPUT_ROOT'], 'scientific_actual_status': 'NOT_RUN',
        'required_normal': ['actual immutable publication', 'actual immutable authorization',
                            'exact request', 'START', 'terminal status', 'full stdout and stderr'],
        'required_science_small_controls': ['PROCESS.json', 'RESULT.json', 'ADMISSION.json',
            'SOURCE_BEFORE.json', 'SOURCE_AFTER.json', 'ENVIRONMENT_BEFORE.json', 'ENVIRONMENT_AFTER.json',
            'LOADED_FILES_BEFORE.json', 'LOADED_FILES_AFTER.json', 'FINAL_CALLS.json', 'TIMING.json',
            'GENERATION_FULL_READBACK.json', 'REFERENCE_WORDS_AND_OLD_PAYLOADS.json',
            'EXPOSED_EXPORT_ADMISSION.json', 'TERMINAL_DEFINITION.json',
            'evidence/INDEX.json', 'evidence/FULL_TYPED_READBACK.json', 'evidence/CLOSE.json'],
        'all_return_scope': {'named_requested_entered_returned_durable_each': 201,
            'logical_typed_captures': 458, 'full_typed_not_only_scalar_summaries': True,
            'original_unmodified_registry_classes': 27, 'complete_raw_arrays_and_bytes': True,
            'all_fresh_blob_files_re_read_at_close': True,
            'two_original_smooth_output_gradient_returns_preserved': True},
        'all_payload_scope': {'bundles': 2, 'payloads': 8, 'mask': 15,
            'complete752_text_F64_word_comparisons': True, 'six_IAV_old_after_raw_SHA_equal': True,
            'two_T_old_after_comparisons_without_forcing_equality': True},
        'archives': ['science.original.zip', 'outer.original.zip'],
        'outer_receipt_outside_archives': 'OUTER_RECEIPT.json',
        'archive_requirement': 'Whole ZIP identity plus every member full SHA/CRC/EOF and exact namespace',
        'success_requires_joint_normal_child_PROCESS_RESULT_source_close_archive': True,
        'failure_scope': 'Preserve actual request/entered/returned/ACK prefix, pending entry, partial files and both raw streams; do not promote marker presence',
        'no_scientific_replay_in_readback': True}
    note = '''# 最终源交接范围\n\n这是独立v2的两开发行 fixed-static15 包；没有在作者进程执行候选。\n\n- 原 parent80/Direct12 payload 与两份 manifest 共94件逐字不变。11个新 Python负责准入、唯文本词替换、两份真实输出、原硬/平滑评价、完整保全和一次外层。\n- DATA_BINDINGS保留原30输入；REFERENCE_CONTROL_BINDING另外绑定7份实际局部参考控制。22个外部输入仍须根按原路径核可用，作者未重新打开这些远端文件。\n- 201个命名边界、458个logical typed记录只是事前完整成功计数；本轮尚无实际成功。新CAS namespace没有借旧纯存储资格冒称通过。\n- v2相对v1仅两处return移出finally及runtime profile/root/key换为v2；fixed_targets.patch准确对照旧128payload门。旧门、旧失败、N7和四臂配置不变。\n- science240秒/CPU200,220；normal360秒、1CPU、aggregate2GiB。父在Popen前hard250，子降220后父独立降35；共同CPU不冒称220。64MiB读缓存、原graph上限、1GiB raw/512MiB记录/768MiB science ZIP为真实失败门，没有峰值或速度成功保证。\n- 原83项AST和实例化安装器1项AST只证明语法可编译。原一次作者缺括号失败与较早草稿报告均保留。\n- 根先审源并发布，再唯一source-only准备；核149成员及83 AST正常原件后，用实际publication/authorization填模板。未知START只能恢复原key，不换key复发。根单独决定并执行实际science。\n'''
    artifacts = {
        SOURCE / 'SOURCE_MANIFEST.json': mfraw,
        ROOT / 'SOURCE_PACKET.json': packet_raw,
        ROOT / 'SOURCE_PACKET.json.gz': compressed,
        ROOT / 'SOURCE.original.zip': source_zip_raw,
        META / 'PREPARE_SOURCE.py': preparer.encode(),
        META / 'SOURCE_INSTALL_WIRE.json': wire_raw,
        META / 'NORMAL_SOURCE_PREPARATION_REQUEST.json': encoded(source_prep),
        META / 'PREPARATION_PLAN.json': encoded(preparation_plan),
        META / 'ACTUAL_PUBLICATION.template.json': encoded(publication),
        META / 'ACTUAL_AUTHORIZATION.template.json': encoded(authorization),
        META / 'NORMAL_START.template.json': encoded(normal),
        META / 'ACTUAL_READBACK_PLAN.json': encoded(readback_plan),
        META / 'FINAL_STATIC_REPORT.json': encoded(static),
        META / 'FINAL_SOURCE_SCOPE_ZH.md': note.encode(),
    }
    saved = {str(path.relative_to(ROOT)): save(path, body) for path, body in artifacts.items()}
    handoff = {'schema': 'ndu.direct-text.fixed-static15.source-handoff.v1',
        'status': 'FROZEN_SOURCE_ONLY_AWAITING_ROOT_REVIEW_PUBLICATION_AND_ACTUAL',
        'source_root': str(SOURCE), 'source_manifest': saved['source/SOURCE_MANIFEST.json'],
        'source_packet': saved['SOURCE_PACKET.json'], 'compressed_source_packet': saved['SOURCE_PACKET.json.gz'],
        'complete_source_zip': saved['SOURCE.original.zip'], 'full_deliverables': saved,
        'scientific_profile': contract, 'same_two_exposed_rows_only': ['P18_08', 'P31_06'],
        'current_actual_model_codec_native_training_FD_calls': 0,
        'parent_v1_source_only_job': '1a2b955db69-49c7-13b3',
        'parent_v1_scientific_executions': 0,
        'revision_reason': 'Move two return statements outside finally; preserve uncaught exception propagation and Python3.14 stderr contract',
        'wire_schemas_remain_v1_profile_identity_is_v2': True,
        'remote_source_installation_or_START_by_author': False,
        'original_source_components_unchanged': 94,
        'new_Python_modules': [n for n in mf['files'] if '/' not in n and n.endswith('.py')],
        'saved_inputs_complete': 37, 'source_AST_only': 83, 'installer_AST_only': 1,
        'expected_named_calls': 201, 'expected_logical_captures': 458,
        'fresh_bundles': 2, 'fresh_payloads': 8,
        'old128_gate_preserved_and_not_called': True,
        'science_environment': 'Original pinned ROG CPython3.14.4 and NumPy2.3.5; actual source/environment checked before and after',
        'source_only_install_request': saved['metadata/NORMAL_SOURCE_PREPARATION_REQUEST.json'],
        'actual_source_installation_success': None, 'actual_scientific_success': None,
        'remaining_required_root_actions': ['Full source review and publication',
            'Original22 runtime input availability admission without changing their identities',
            'Once create-only source preparation and full149-member readback',
            'Root actual publication/authorization/request and unique scientific launch',
            'Actual full typed/752-word/8-payload and both-archive independent review'],
        'author_prefreeze_SyntaxError_preserved': 'prefreeze_static_failure_v1/RECORD.json',
        'earlier_metadata_AuthorStatic_is_not_final': True,
        'no_N7_holdout_generalization_or_hard_codec_gradient_claim': True}
    save(ROOT / 'HANDOFF.json', encoded(handoff))
    index = {'schema': 'ndu.direct-text.fixed-static15.delivery-index.v1',
        'files': {}, 'all_byte_identities_read_back': True,
        'source_and_old_evidence_not_reexecuted': True}
    for p in sorted(ROOT.rglob('*')):
        if p.is_file() and not p.is_symlink() and p.relative_to(ROOT).as_posix() != 'DELIVERY_INDEX.json':
            index['files'][p.relative_to(ROOT).as_posix()] = pin(p.read_bytes())
    save(ROOT / 'DELIVERY_INDEX.json', encoded(index))
    print(json.dumps({'passed_source_bytes_AST_only': True, 'source_manifest': pin(mfraw),
        'source_payloads': 148, 'source_installed_members': 149, 'AST': 83,
        'installer_AST': 1, 'old_inheritance': 94, 'saved_inputs': 37,
        'source_packet': pin(packet_raw), 'gzip': pin(compressed), 'wire': pin(wire_raw),
        'source_zip': dict(pin(source_zip_raw), members=149),
        'handoff': pin((ROOT / 'HANDOFF.json').read_bytes()),
        'named_calls_planned': 201, 'logical_captures_planned': 458,
        'candidate_or_scientific_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
