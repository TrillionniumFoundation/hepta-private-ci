"""Freeze source/data identities and a portable source archive, no qualification."""
from pathlib import Path
import ast
import hashlib
import json
import os
import zipfile

ROOT = Path(__file__).resolve().parents[1]

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def save(rel, value):
    raw = (json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2) + '\n').encode()
    p = ROOT / rel
    with p.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    if p.read_bytes() != raw:
        raise IOError('complete metadata readback')
    return {'path': rel, **pin(raw)}

def main():
    for name in ('SOURCE_MANIFEST.json', 'SOURCE_BUNDLE.zip', 'HANDOFF.json'):
        if (ROOT / name).exists():
            raise ValueError('freeze is create-only')
    py = []
    for p in sorted(ROOT.rglob('*.py')):
        raw = p.read_bytes()
        tree = ast.parse(raw, filename=str(p))
        compile(tree, str(p), 'exec')
        py.append({'path': p.relative_to(ROOT).as_posix(), **pin(raw)})
    input_lock = json.loads((ROOT / 'contracts/INPUT_LOCK.json').read_bytes())
    for x in input_lock['members']:
        if pin((ROOT / x['path']).read_bytes()) != {k: x[k] for k in ('bytes', 'sha256')}:
            raise ValueError('input exact pin')
    core = json.loads((ROOT / 'core/text_q13.core.json').read_bytes())
    if core['exports'] != ['text_q13'] or [f['effects'] for f in core['functions']] != [['trap'], ['trap']]:
        raise ValueError('formal source export/effects')
    if [len(f['blocks'][0]['ops']) for f in core['functions']] != [37, 26]:
        raise ValueError('formal source static counts')
    save('preparation/STATIC_FINAL.json', {'schema': 'ndu.text-q13-hia.final-static.v1',
        'Python_AST_compile_only': py, 'candidate_imports': 0, 'quantizer_calls': 0, 'local_Core_execution_calls': 0,
        'HIA_native_model_codec_new_target_calls': 0, 'input_members_checked': len(input_lock['members']),
        'full_core_json_read_and_signature_plan_checked': True, 'official_Core_admission': False,
        'pure_qualification_executed': False, 'upstream_originals_modified': False})
    members = []
    for p in sorted(ROOT.rglob('*')):
        if not p.is_file():
            continue
        if p.is_symlink():
            raise ValueError('source bundle has a symbolic link')
        rel = p.relative_to(ROOT).as_posix()
        raw = p.read_bytes()
        role = 'saved_input' if rel.startswith('inputs/') else 'read_document' if rel.startswith('read_documents/') else 'source_or_contract'
        members.append({'path': rel, **pin(raw), 'role': role})
    if len(members) > 128 or sum(x['bytes'] for x in members) > 8 * 1024 * 1024:
        raise ValueError('portable source package cap')
    mf = save('SOURCE_MANIFEST.json', {'schema': 'ndu.text-q13-hia.source-manifest.v1',
        'members': members, 'member_count': len(members), 'total_bytes': sum(x['bytes'] for x in members),
        'status': 'FROZEN_SOURCE_ONLY', 'actual_qualification': False, 'candidate_calls': 0})
    zipped = members + [mf]
    zpath = ROOT / 'SOURCE_BUNDLE.zip'
    with zpath.open('xb') as fh:
        with zipfile.ZipFile(fh, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for m in zipped:
                z.write(ROOT / m['path'], arcname=m['path'])
        fh.flush(); os.fsync(fh.fileno())
    checked = []
    with zipfile.ZipFile(zpath) as z:
        if z.namelist() != [x['path'] for x in zipped]:
            raise ValueError('complete source ZIP inventory')
        for m in zipped:
            raw = z.read(m['path'])
            if pin(raw) != {k: m[k] for k in ('bytes', 'sha256')}:
                raise ValueError('source ZIP raw member/CRC mismatch')
            checked.append({'path': m['path'], **pin(raw)})
    zip_pin = {'path': 'SOURCE_BUNDLE.zip', **pin(zpath.read_bytes())}
    zip_report = save('SOURCE_BUNDLE_READBACK.json', {'archive': zip_pin, 'all_member_sha_eof_crc': True, 'members': checked})
    main_sources = [{"path": name, **pin((ROOT / name).read_bytes())} for name in
        ['core/text_q13.core.json', 'source/q13_math.py', 'source/q13_io.py', 'source/qualification.py', 'source/run_once.py',
         'PROTOCOL_ZH.md', 'THEORY_AND_SCOPE_ZH.md', 'contracts/INPUT_LOCK.json', 'contracts/FIXED_PLAN.json', 'contracts/HIA_PLANNED_BOUNDARY.json']]
    handoff = {'schema': 'ndu.text-q13-hia.source-handoff.v1', 'status': 'FROZEN_SOURCE_ONLY_PENDING_ROOT_REVIEW_AND_RUN',
        'root': str(ROOT), 'manifest': mf, 'archive': zip_pin, 'archive_readback': zip_report, 'main_sources': main_sources,
        'source_members': len(members), 'source_total_bytes': sum(x['bytes'] for x in members), 'AST_compile_only_files': len(py),
        'formal_core': {'functions': 2, 'export': 'text_q13', 'source_operations': 63, 'expanded_operations_including_calls': 174,
                        'source_call_sites': 4, 'effects': ['trap'], 'official_admission_obtained': False},
        'fixed_future_matrix': {'input_admissions': 1, 'class_qualifications': 752, 'complete_margin_groups': 8,
                               'competitors': 744, 'workloads': [376, 376], 'top_level_requests_returns': [763, 763],
                               'exact_rounding_returns': 26320, 'local_Core_opcode_returns': 130848},
        'future_entry': 'python -I -B <package>/source/run_once.py <package> <new-output-directory>',
        'portable_package': True, 'runtime_original_absolute_source_paths_accessed': False,
        'resources': json.loads((ROOT / 'contracts/FIXED_PLAN.json').read_bytes())['resources'],
        'author_candidate_imports_quantizer_Core_interpreter_HIA_native_model_codec_calls': 0,
        'existing_saved_input_byte_reads_only': True, 'new_target_source_reads': 0, 'prospective_targets_accessed': False,
        'actual_qualification_result': None, 'expected_eight_success_not_predeclared': True,
        'source_preparation_failures_retained': ['preparation/FIRST_PREPARATION_FAILURE.json', 'preparation/SECOND_PREPARATION_FAILURE.json'],
        'source_preparation_failure_scope': 'two display-added trailing-newline SHA mismatches; complete raw saved tool contents used by independent preparation revisions; no candidate execution',
        'HIA_pending': 'service Core/candidate/context/native/build/independent scalar-call refinement/evaluate remain root-only actual operations; no claim of loaded execution',
        'u64_transport': 'Python integer JSON bytes and full base64; do not JSON.parse/restringify through JavaScript Number',
        'old_bridge_and_construct_and_N7_unchanged': True}
    hp = save('HANDOFF.json', handoff)
    for p in ROOT.rglob('*'):
        if p.is_file():
            with p.open('rb') as f:
                os.fsync(f.fileno())
            p.chmod(0o444)
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    print(json.dumps({'handoff': hp, 'manifest': mf, 'source_bundle': zip_pin, 'members': len(members),
                      'AST_files': len(py), 'candidate_calls': 0}, sort_keys=True))

if __name__ == '__main__':
    main()
