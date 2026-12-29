"""Create static Core, pinned read dependencies and templates; never extract cases."""
from pathlib import Path
import hashlib
import json
import os

BASE = Path('/workspace/scratch/29c21622cfa1')
ROOT = Path(__file__).resolve().parent


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(name, value, raw=False):
    p = ROOT / name
    p.parent.mkdir(parents=True, exist_ok=True)
    data = value if raw else (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()
    with p.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    if p.read_bytes() != data:
        raise IOError('static original readback')
    return pin(data)


def param(name, typ='u64'):
    return {'name': name, 'type': typ}


def op(kind, name, args=(), typ='u64', attrs=None):
    return {'op': kind, 'out': [param(name, typ)], 'args': list(args), 'attrs': {} if attrs is None else attrs}


def fn(name, params, ops, result):
    return {'name': name, 'params': params, 'returns': ['u64'], 'effects': [], 'entry': 'entry',
            'blocks': [{'id': 'entry', 'params': params, 'ops': ops, 'term': {'op': 'ret', 'values': [result]}}]}


def main():
    helper = fn('q13_signed', [param('x'), param('negative', 'bool')], [
        op('const', 'zero', attrs={'value': 0}),
        op('int.sub.wrap', 'negated', ['zero', 'x']),
        op('select', 'result', ['negative', 'negated', 'x'])], 'result')
    ps = [param('f' + str(i)) for i in range(4)] + [param('mask'), param('affine', 'bool')]
    ops = [op('const', name, attrs={'value': value}) for name, value in
           [('zero', 0), ('bit1', 1), ('bit2', 2), ('bit4', 4), ('bit8', 8), ('scale', 8192)]]
    for i, bit in enumerate(['bit1', 'bit2', 'bit4', 'bit8']):
        ops.append(op('bit.and', 'flag' + str(i), ['mask', bit]))
        ops.append(op('compare.ne', 'negative' + str(i), ['flag' + str(i), 'zero'], 'bool'))
        ops.append(op('call', 'signed' + str(i), ['f' + str(i), 'negative' + str(i)], attrs={'function': 'q13_signed'}))
    ops.extend([
        op('int.add.wrap', 'sum01', ['signed0', 'signed1']),
        op('int.add.wrap', 'sum23', ['signed2', 'signed3']),
        op('int.add.wrap', 'total', ['sum01', 'sum23']),
        op('int.mul.wrap', 'scaled_total', ['f0', 'f1']),
        op('int.mul.wrap', 'scaled_base', ['f2', 'scale']),
        op('int.add.wrap', 'affine_result', ['scaled_total', 'scaled_base']),
        op('select', 'result', ['affine', 'affine_result', 'total'])])
    core = {'schema': 'hepta.hia.program.v9', 'module': 'ndu_q13_composed_v1',
            'exports': ['q13_compose'], 'functions': [helper, fn('q13_compose', ps, ops, 'result')]}
    core_pin = save('core/text_q13_composed.core.json', core)
    copies = {
        'vendor/audit_io.py': 'repo_audit_text_q13_actual_reader_v1/source/audit_io.py',
        'upstream/hia_safe_core.deployed_identity.py': 'root_q13_hia_service_v2/hia_safe_core.github.original.py',
        'upstream/WORKLOAD_SCHEMA_LOGS.original.json': 'root_text_q24_hia_feasibility_v1/WORKLOAD_SCHEMA_LOGS.original.json',
        'upstream/OLD_NATIVE_UNSUPPORTED.original.json': 'root_q13_hia_service_v2/decoded/NATIVE_EVIDENCE_0.original.json',
        'upstream/OLD_SOURCE_MANIFEST.original.json': 'ndu_text_q13_hia_source_v1/SOURCE_MANIFEST.json',
        'upstream/OLD_CORE.original.json': 'ndu_text_q13_hia_source_v1/core/text_q13.core.json',
        'upstream/OLD_qualification.original.py': 'ndu_text_q13_hia_source_v1/source/qualification.py',
        'upstream/OLD_q13_math.original.py': 'ndu_text_q13_hia_source_v1/source/q13_math.py',
        'upstream/OLD_q13_io.original.py': 'ndu_text_q13_hia_source_v1/source/q13_io.py',
    }
    copied = []
    for dest, source in copies.items():
        raw = (BASE / source).read_bytes()
        copied.append({'path': dest, 'original_path': str(BASE / source), **save(dest, raw, raw=True)})
    old = json.loads((BASE / 'repo_audit_text_q13_actual_reader_v1/ACTUAL_BINDING.json').read_bytes())
    fixed = {k: old[k] for k in ['archive', 'receipt', 'normal', 'job_id', 'idempotency_key', 'source_root', 'output_root']}
    for role, name in [
        ('prior_readback', 'repo_audit_text_q13_actual_reader_v1/first_readonly_v1/READBACK_RESULT.json'),
        ('prior_readback_process', 'repo_audit_text_q13_actual_reader_v1/READONLY_PROCESS.json')]:
        raw = (BASE / name).read_bytes()
        fixed[role] = {'path': str(BASE / name), **pin(raw)}
    fixed['old_source_manifest'] = {'bytes': 20020, 'sha256': 'b039e4988c779493c317dec59a6b41eb959e3f369c22141c0e13ead0a17b6871'}
    fixed['old_core_sha256'] = '50a12b39046c9e5ff4fd4b7b84991bf19e7c6d5317e75c6194f55729537be2ad'
    fixed['old_result'] = {'bytes': 18482, 'sha256': '1b0f7cc765b78991d62929fdac615f78d16422cd5af8df4e5b879cbf16886691'}
    fixed['old_archive_members'] = 2408
    fixed['old_archive_raw_bytes'] = 21276552
    save('contracts/INPUT_LOCK.json', {'schema': 'ndu.q13-composed.input-lock.v1', 'fixed': fixed,
         'path_relocation_only': True, 'new_core': core_pin, 'copied_sources': copied})
    template = {'schema': 'ndu.q13-composed.extraction-binding.v1', 'authorized_saved_metadata_extraction': False,
                'new_hia_or_model_execution_authorized': False, 'source_manifest_sha256': None,
                'fixed_input': fixed, 'note': 'Root fills only authorization, final source SHA and local path relocations; original normal source/output strings remain fixed.'}
    save('contracts/EXTRACTION_BINDING.template.json', template)
    save('contracts/COUNTS_AND_LIMITS.json', {
        'schema': 'ndu.q13-composed.limits.v1', 'source_functions': 2, 'exports': 1,
        'source_operations': 28, 'source_call_sites': 4, 'expanded_operations': 33, 'expanded_calls': 4,
        'classes': 752, 'calls_per_class': 6, 'planned_hia_cases': 4512, 'batches': 24, 'cases_per_batch': 188,
        'adapter_requests_on_success': 777, 'adapter_returns_on_success': 777,
        'old_roundings_reused': 26320, 'new_roundings': 0, 'new_dot_or_Core_reference_evaluations': 0,
        'actual_hia_calls_in_adapter': 0, 'workload_schema_case_limit': 512,
        'case_json_ascii_bound': 256, 'workload_json_ascii_bound': 48444, 'base64_ascii_bound': 64592,
        'artifact_utf8_limit': 65536, 'work_seconds': 55, 'total_wall_seconds': 70,
        'cpu_soft_seconds': 55, 'cpu_hard_seconds': 60, 'address_space_bytes': 536870912,
        'raw_output_cap_bytes': 67108864, 'archive_cap_bytes': 26214400,
        'individual_report_cap_bytes': 8388608, 'filesystem_file_limit_bytes': 33554432,
        'free_disk_required_bytes': 134217728, 'normal_recommended_seconds': 90,
        'max_files': 3072, 'automatic_retry': False})
    save('STATIC_CORE_DESIGN.json', {'core': core_pin, 'source_op_counts': {'q13_signed': 3, 'q13_compose': 25},
         'expansion_formula': '25 - 4 + 4*3 = 33', 'actual_checker_imported': False,
         'official_admission_or_proof': False, 'candidate_or_metadata_extractor_executed': False})
    print(json.dumps({'created_static_core': core_pin, 'copied_source_count': len(copied), 'candidate_execution': False}, sort_keys=True))


if __name__ == '__main__':
    main()
