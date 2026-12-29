"""Read-only metadata/AST verification. Never import or call the candidate."""
from pathlib import Path
import ast
import base64
import difflib
import gzip
import hashlib
import io
import json
import struct
import sys
import zipfile

ROOT = Path('/workspace/scratch/29c21622cfa1/runtime_hia_direct_text_pipeline_v1')
OUT = Path(__file__).resolve().parent
SOURCE = ROOT / 'source'
CHECKS = []


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def pairs(rows):
    value = {}
    for key, item in rows:
        if key in value:
            raise ValueError('Duplicate JSON key: ' + key)
        value[key] = item
    return value


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs)


def load(path):
    return parse(Path(path).read_bytes())


def check(name, condition, evidence=None):
    CHECKS.append({'name': name, 'passed': bool(condition), 'evidence': evidence})
    if not condition:
        raise ValueError(name)


def write(name, obj):
    raw = (json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    with (OUT / name).open('xb') as stream:
        stream.write(raw)
    return pin(raw)


def body(raw):
    tool = parse(raw)
    check('normal.original.tool-wrapper', tool.get('isError') is False and
          len(tool.get('content', [])) == 1 and tool['content'][0]['type'] == 'text')
    return parse(tool['content'][0]['text'])


def simple_constants(path):
    result = {}
    tree = ast.parse(path.read_text(), filename=str(path))
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                result[node.targets[0].id] = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                pass
    return result


def main():
    handoff_raw = (ROOT / 'HANDOFF.json').read_bytes()
    mf_raw = (SOURCE / 'SOURCE_MANIFEST.json').read_bytes()
    check('fixed.handoff', pin(handoff_raw) == {'bytes': 8355, 'sha256':
        'd5821c697d7e28dacd8e568c08b0a6e6a71fb791e5f5d3511a4b2f2c9fc644d8'})
    check('fixed.source-manifest', pin(mf_raw) == {'bytes': 22999, 'sha256':
        '9f9734f3287a0662106cb2609be120c394e6358fcd448679ee22463a65bc11cc'})
    files = parse(mf_raw)['files']
    check('manifest.members148', len(files) == 148)
    names = sorted(str(p.relative_to(SOURCE)) for p in SOURCE.rglob('*') if p.is_file())
    expected_names = sorted([*files, 'SOURCE_MANIFEST.json'])
    check('source.exact149-members', names == expected_names)
    source_bytes = {}
    ast_rows = []
    for name in names:
        path = SOURCE / name
        check('source.regular.' + name, path.is_file() and not path.is_symlink())
        raw = path.read_bytes()
        source_bytes[name] = raw
        if name in files:
            check('source.identity.' + name, pin(raw) == files[name])
        if name.endswith('.py'):
            tree = ast.parse(raw.decode(), filename=name)
            compile(tree, name, 'exec', dont_inherit=True)
            ast_rows.append({'path': name, **pin(raw), 'AST_compile_only': True})
    check('source.python83', len(ast_rows) == 83)
    new_py = sorted(n for n in names if n.endswith('.py') and '/' not in n)
    check('source.new-python11', len(new_py) == 11)

    packet_raw = (ROOT / 'SOURCE_PACKET.json').read_bytes()
    packet = parse(packet_raw)
    check('packet.fixed', pin(packet_raw) == {'bytes': 2852457, 'sha256':
        'dad41363fcab1c323b2583e25ff5c382eb98ccb2d33adcbfcee4b497cb48d14d'})
    check('packet.namespace', sorted(packet['files']) == names)
    for name, descriptor in packet['files'].items():
        raw = base64.b64decode(descriptor['base64'], validate=True)
        check('packet.original-bytes.' + name, raw == source_bytes[name] and
              pin(raw) == {k: descriptor[k] for k in ('bytes', 'sha256')})
    compressed = (ROOT / 'SOURCE_PACKET.json.gz').read_bytes()
    check('gzip.fixed', pin(compressed) == {'bytes': 672801, 'sha256':
        'e517aadff2879abd009cf284939a9ed1e9b12d9d2cfcc8734cadb0cd4db19f27'})
    check('gzip.original-packet', gzip.decompress(compressed) == packet_raw)
    archive = (ROOT / 'SOURCE.original.zip').read_bytes()
    check('zip.fixed', pin(archive) == {'bytes': 530266, 'sha256':
        '03b700d1f6ac108433d1655bbff43e019c9d229bc9126b907f839ced7d0f9d54'})
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        check('zip.exact149-namespace', sorted(z.namelist()) == ['source/' + n for n in names])
        check('zip.no-duplicate-member', len(set(z.namelist())) == 149)
        for name in names:
            with z.open('source/' + name) as member:
                raw = member.read()
                eof = member.read(1)
            check('zip.sha-CRC-EOF.' + name, raw == source_bytes[name] and eof == b'')

    data = parse(source_bytes['DATA_BINDINGS.json'])
    inheritance = data['source_inheritance']
    check('inheritance.94', len(inheritance) == 94)
    origin_status = []
    for name, descriptor in inheritance.items():
        check('inheritance.pin.' + name,
              pin(source_bytes[name]) == {k: descriptor[k] for k in ('bytes', 'sha256')})
        origin = Path(descriptor['original_path'])
        row = {'source': name, 'origin_path': str(origin), 'available': origin.is_file()}
        if origin.is_file():
            row['original_byte_equal'] = origin.read_bytes() == source_bytes[name]
            check('inheritance.origin.' + name, row['original_byte_equal'])
        origin_status.append(row)
    for prefix, count in [('vendor_parent', 80), ('vendor_direct', 12)]:
        old = parse(source_bytes[prefix + '/SOURCE_MANIFEST.json'])['files']
        check('nested-manifest.count.' + prefix, len(old) == count)
        check('nested-manifest.namespace.' + prefix,
              {n[len(prefix)+1:] for n in names if n.startswith(prefix + '/')} ==
              set(old) | {'SOURCE_MANIFEST.json'})
        for name, descriptor in old.items():
            check('nested-manifest.pin.' + prefix + '/' + name,
                  pin(source_bytes[prefix + '/' + name]) == descriptor)
    controls = parse(source_bytes['REFERENCE_CONTROL_BINDING.json'])
    check('saved-inputs.30-plus7', len(data['files']) == 30 and len(controls['files']) == 7)
    all_saved = {**data['files'], **{'reference_control_' + k: v for k, v in controls['files'].items()}}
    saved = {}
    for key, descriptor in all_saved.items():
        raw = source_bytes[descriptor['file']]
        saved[key] = raw
        check('saved-input.pin.' + key, pin(raw) == {k: descriptor[k] for k in ('bytes', 'sha256')})
    check('saved-input.namespace37', len({v['file'] for v in all_saved.values()}) == 37 and
          {v['file'] for v in all_saved.values()} == {n for n in names if n.startswith('data/')})

    normal_results = {}
    for role, job in [('training', '1a2b8ca3700-49c7-99e'), ('readback', '1a2b8d1841a-49c7-a14')]:
        status = body(saved[role + '_status']); logs = body(saved[role + '_logs'])
        check(role + '.normal-final', status['job_id'] == logs['job_id'] == job and
              status['state'] == 'succeeded' and type(status['exit_code']) is int and
              status['exit_code'] == 0 and status['output_complete'] is True and
              status['output_durable'] is True and status['terminal_publication_confirmed'] is True and
              status['timed_out'] is False and status['cancelled'] is False and status['automatic_retry'] is False)
        for stream in ['stdout', 'stderr']:
            raw = saved[role + '_' + stream]; item = logs[stream]
            check(role + '.normal-complete-' + stream,
                  item['offset'] == 0 and item['next_offset'] == item['size'] == len(raw) and
                  item['eof'] is True and bytes.fromhex(item['bytes_hex']) == raw and
                  status['log_bytes'][stream] == {'seen': len(raw), 'stored': len(raw)} and
                  status['log_synced'][stream] is True and status['log_truncated'][stream] is False and
                  status['log_errors'][stream] is None)
        check(role + '.stderr-empty', saved[role + '_stderr'] == b'')
        final = parse(saved[role + '_stdout'].splitlines()[-1])
        check(role + '.stdout-passed', final['passed'] is True)
        normal_results[role] = {'job': job, 'status_pin': pin(saved[role + '_status']),
            'logs_pin': pin(saved[role + '_logs']), 'stdout': pin(saved[role + '_stdout']),
            'stderr': pin(saved[role + '_stderr']), 'final_body': final}
    check('training.archive-original-binding', normal_results['training']['final_body']['archive'] == data['original_direct_archive'])
    check('readback.result-original-binding', normal_results['readback']['final_body']['result'] == pin(saved['old_reader_result']))

    ref = parse(saved['reference_result'])
    ref_process = parse(saved['reference_control_process'])
    ref_admission = parse(saved['reference_control_root_admission'])
    ref_review = parse(saved['reference_control_source_admission'])
    ref_request = parse(saved['reference_control_request'])
    ref_manifest = parse(saved['reference_control_manifest'])
    ref_stdout = parse(saved['reference_control_stdout'])
    check('reference.process', ref_process['exit_code'] == 0 and ref_process['timed_out'] is False and
          ref_process['stdout'] == pin(saved['reference_control_stdout']) and
          ref_process['stderr'] == pin(saved['reference_control_stderr']) and saved['reference_control_stderr'] == b'')
    check('reference.root-admission', ref_admission['passed'] is True and
          ref_admission['normal'] == ref_process and ref_admission['result'] == pin(saved['reference_result']) and
          ref_admission['manifest'] == pin(saved['reference_control_manifest']) and
          ref_admission['full_members'] == ref_manifest['members'] and len(ref_manifest['members']) == 38)
    check('reference.review-and-request', ref_review['source_review_passed'] is True and
          ref_review['source'] == ref['source'] and ref_review['protocol'] == ref['protocol'] and
          ref_request['source_review'] == pin(saved['reference_control_source_admission']) and
          ref_request['auto_retry'] is False and ref_request['timeout_seconds'] == 30)
    check('reference.stdout', ref_stdout['execution_passed'] is True and ref_stdout['error'] is None and
          {k: ref_stdout['result'][k] for k in ('bytes', 'sha256')} == pin(saved['reference_result']) and
          ref_stdout['counts'] == ref['counts'])
    ref_members = {row['path']: {k: row[k] for k in ('bytes', 'sha256')} for row in ref_manifest['members']}
    check('reference.no-duplicate-members', len(ref_members) == 38)
    check('reference.8-actual-returns', len(ref['rows']) == 8 and ref['counts']['reference_returns'] == 8 and
          ref['candidate_correct_all_eight'] is True and ref['original_model_codec_native_calls'] == 0 and
          ref['new_target_source_reads'] == 0)
    for local, member in [('T_weight', 'T_weight.f64le'), ('T_bias', 'T_bias.f64le'),
                          ('parameters', 'PARAMETERS.json'), ('reference_result', 'RESULT.json')]:
        check('reference.member.' + local, ref_members[member] == pin(saved[local]))
    for slot in range(4):
        for row in range(2):
            key = 'ref_%d_%d' % (slot, row)
            check('reference.member.' + key, ref_members['REF_%d_%d.RETURN.json' % (slot, row)] == pin(saved[key]))
            record = parse(saved[key])
            check('reference.complete94.' + key, all(len(record[k]) == 94 for k in
                  ('affine', 'output', 'partial_sums', 'products', 'scaled')) and
                  all(len(v) == 16 for k in ('partial_sums', 'products') for v in record[k]))
    check('reference6392.raw-byte-lengths', len(saved['T_weight']) == 4 * 94 * 16 * 8 and
          len(saved['T_bias']) == 4 * 94 * 8)

    after = parse(saved['after_manifest'])['after']
    check('after.NPZidentity', pin(saved['after_npz']) == {k: after[k] for k in ('bytes', 'sha256')})
    npy_rows = []
    with zipfile.ZipFile(io.BytesIO(saved['after_npz'])) as z:
        check('after.NPZexact11', sorted(z.namelist()) == sorted(n + '.npy' for n in after['blocks']))
        for key, descriptor in after['blocks'].items():
            raw = z.read(key + '.npy')
            check('after.NPYmagic.' + key, raw[:6] == b'\x93NUMPY')
            version = raw[6:8]
            check('after.NPYversion.' + key, version in (b'\x01\x00', b'\x02\x00'))
            size = 2 if version == b'\x01\x00' else 4
            length = int.from_bytes(raw[8:8+size], 'little')
            header = ast.literal_eval(raw[8+size:8+size+length].decode('latin1').strip())
            words = raw[8+size+length:]
            check('after.NPYheader-raw.' + key,
                  header['descr'] == '<f8' and header['fortran_order'] is False and
                  list(header['shape']) == descriptor['shape'] and
                  pin(words) == {k: descriptor[k] for k in ('bytes', 'sha256')})
            npy_rows.append({'name': key, 'header': header, 'raw_pin': pin(words)})

    registry = parse(source_bytes['vendor_parent/runner/CLASS_REGISTRY.json'])
    check('registry.27', len(registry['classes']) == 27)
    module_paths = {}
    for name in names:
        if name.endswith('.py'):
            module_paths.setdefault(Path(name).stem, []).append(name)
    for qualified, expected_fields in registry['classes'].items():
        module, cls = qualified.rsplit('.', 1)
        check('registry.unique-module.' + module, len(module_paths[module]) == 1)
        module_name = module_paths[module][0]
        tree = ast.parse(source_bytes[module_name].decode())
        cls_nodes = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls]
        check('registry.class.' + qualified, len(cls_nodes) == 1)
        fields = [n.target.id for n in cls_nodes[0].body if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name)]
        check('registry.complete-field-order.' + qualified, fields == expected_fields)
    for origin, descriptor in registry['ast_source_pins'].items():
        module = Path(origin).stem
        check('registry.source-pin.' + module, len(module_paths[module]) == 1 and
              pin(source_bytes[module_paths[module][0]]) == descriptor)

    contract = parse(source_bytes['RUNTIME_INPUT_CONTRACT.json'])
    check('runtime-inputs22-no-open', contract['external_files_total'] == 22 and
          len(contract['unchanged_external_files']) == 22 and
          contract['external_files_checked_by_author_now'] == 0 and
          contract['original_private_descriptor_or_payload_sources'] == 0 and
          contract['N7_access'] is False)
    input_map = {'schema': 'repo_audit.fixed-static15.external-input-map.v1',
        'remote_availability_tested_by_this_peer': False,
        'source_manifest': pin(mf_raw), 'contract': pin(source_bytes['RUNTIME_INPUT_CONTRACT.json']),
        'files': contract['unchanged_external_files'], 'selection': contract['input_selection'],
        'three_export_reads_permitted_only_after_new_typed_and_8payload_durable_gate': True}

    counts = parse(source_bytes['COUNT_CONTRACT.json'])
    check('count.named201', sum(counts['success_named_call_boundaries'].values()) == 201)
    check('count.extra56', sum(counts['success_extra_snapshot_counts'].values()) == 56)
    check('count.logical458', 2 * 201 + 56 == counts['success_logical_captures'] == 458)
    check('count.generation58', sum(counts['generation_58'].values()) == 58)
    check('count.scoring20', sum(counts['scoring_20'].values()) == 20)
    check('count.restore65', sum(counts['public_restore_65'].values()) == 65)
    check('count.owner23', sum(counts['owner_restore_23'].values()) == 23)
    check('count.residual-work', counts['original_actuator_internal_work_only'] == {
        'F64_add': 609264, 'F64_multiply': 579440, 'F64_tanh': 29824,
        'T_add_subset': 12784, 'T_firstmax_comparisons': 744, 'T_logit_words_compared': 752,
        'T_multiply_subset': 12784})
    check('count.residual-derivation', 2*(768+8000+6144) == 29824 and
          19*29824 + 8*1598 == 579440 and 20*29824 + 8*1598 == 609264 and 8*93 == 744)

    wire_raw = (ROOT / 'metadata/SOURCE_INSTALL_WIRE.json').read_bytes()
    wire = parse(wire_raw)
    preparer_raw = (ROOT / 'metadata/PREPARE_SOURCE.py').read_bytes()
    plan = load(ROOT / 'metadata/PREPARATION_PLAN.json')
    request = load(ROOT / 'metadata/NORMAL_SOURCE_PREPARATION_REQUEST.json')
    check('preparer.pin', pin(preparer_raw) == plan['preparer'])
    compile(ast.parse(preparer_raw.decode()), str(ROOT / 'metadata/PREPARE_SOURCE.py'), 'exec', dont_inherit=True)
    check('wire.pin', pin(wire_raw) == plan['wire'])
    check('wire.original-preparer-and-gzip', wire['preparer_utf8'].encode() == preparer_raw and
          base64.b64decode(wire['packet_gzip_base64'], validate=True) == compressed)
    check('request.exact-installer', request['args'][:4] == ['-I', '-B', '-u', '-c'] and
          request['args'][4].encode() == preparer_raw and request['stdin'].encode() == wire_raw)
    check('request.source-only-limits', request['host'] == 'rog' and request['executable'] == '/usr/bin/python3.14' and
          request['cpu_quota_percent'] == 100 and request['memory_max_bytes'] == 512 << 20 and
          request['timeout_seconds'] == 120 and request['nice'] == 15 and
          request['idempotency_key'] == plan['request_key'] and request['cwd'] == '/home/qian-qi')
    check('preparer.literal-source-counts', b'EXPECTED_AST = 83' in preparer_raw and
          b'EXPECTED_FILES = 149' in preparer_raw)

    auth = load(ROOT / 'metadata/ACTUAL_AUTHORIZATION.template.json')
    pub = load(ROOT / 'metadata/ACTUAL_PUBLICATION.template.json')
    normal = load(ROOT / 'metadata/NORMAL_START.template.json')
    check('templates.not-authorized', auth['execution_authorized'] is False and pub['publication_verified'] is False and
          auth['source_commit'] is None and pub['source_commit'] is None)
    check('templates.exact-source', auth['source_manifest_sha256'] == pub['source_manifest_sha256'] == pin(mf_raw)['sha256'] and
          auth['data_bindings_sha256'] == pin(source_bytes['DATA_BINDINGS.json'])['sha256'])
    check('templates.scope', auth['fixed_rows'] == ['P18_08', 'P31_06'] and auth['fixed_mask'] == 15 and
          auth['no_automatic_retry'] is True)
    check('templates.normal', normal['idempotency_key'] == auth['operation_key'] and
          normal['timeout_seconds'] == auth['limits']['normal_wall_seconds'] == 360 and
          normal['memory_max_bytes'] == 2 << 30 and normal['cpu_quota_percent'] == 100 and
          normal['args'][:3] == ['-I', '-B', '-u'])
    check('templates.CPUinheritance', auth['limits']['outer_bootstrap_CPU_soft_hard_seconds'] == [30, 250] and
          auth['limits']['child_CPU_soft_hard_seconds'] == [200, 220] and
          auth['limits']['outer_CPU_soft_hard_seconds'] == [30, 35])
    for name, raw in source_bytes.items():
        check('source.after-unchanged.' + name, (SOURCE / name).read_bytes() == raw)
    check('handoff.after-unchanged', (ROOT / 'HANDOFF.json').read_bytes() == handoff_raw)

    result = {'schema': 'repo_audit.fixed-static15.metadata-and-AST-review.v1', 'passed': True,
        'execution_kind': 'Read-only metadata/hash/AST/ZIP/NPY-header inspection, no candidate import or execution',
        'scientific_model_codec_native_calls': 0, 'H_Git_remote_calls': 0,
        'source_manifest': pin(mf_raw), 'handoff': pin(handoff_raw),
        'checks': CHECKS, 'check_count': len(CHECKS), 'AST': ast_rows,
        'new_Python_modules': new_py, 'normal_bindings': normal_results,
        'source_inheritance_original_availability': origin_status, 'after_NPZ_headers': npy_rows,
        'source_bytes_total': sum(len(b) for b in source_bytes.values()),
        'limitations': ['Does not qualify actual time, peak memory or CAS execution.',
                       'Does not check availability of any of the22 remote inputs.',
                       'Does not rerun old reference, model, codec, targets, native or scientific functions.']}
    report = write('METADATA_AND_AST_REVIEW.json', result)
    write('EXTERNAL_INPUT_MAP.json', input_map)
    print(json.dumps({'passed': True, 'check_count': len(CHECKS), 'report': report, 'candidate_execution': False}, sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except BaseException as error:
        import traceback
        write('METADATA_REVIEW_FAILURE.json', {'passed': False, 'checks': CHECKS,
            'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc(),
            'candidate_execution': False})
        raise
