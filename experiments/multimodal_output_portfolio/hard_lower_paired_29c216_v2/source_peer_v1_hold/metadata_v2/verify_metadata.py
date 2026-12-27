"""Independent file/ZIP/AST inspection. Never import or call candidate code."""
from pathlib import Path, PurePosixPath
import ast
import hashlib
import io
import json
import os
import time
import traceback
import zipfile

SOURCE = Path('/workspace/scratch/29c21622cfa1/ndu_hard_lower_paired_runner_v1')
OUTPUT = Path(__file__).resolve().parent
PINS = {
    'HANDOFF.json': {'bytes': 3859, 'sha256': '7d95edd7b069723507571fabbe9a0108d3558d6703402ddae8920315cb80e0eb'},
    'SOURCE_MANIFEST.json': {'bytes': 28546, 'sha256': '04e7f1cc3803d50583601f54fde976e9fa86ec6239989805c928ad658f13ed1b'},
    'SOURCE_ONLY.zip': {'bytes': 626083, 'sha256': 'a74384b5b4ce8262afece88415585138912ea38b189e705b67867e9d86b8eaa7'},
}


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(name, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True) + '\n').encode()
    p = OUTPUT / name
    with p.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    d = os.open(OUTPUT, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(d)
    finally: os.close(d)
    if p.read_bytes() != raw:
        raise OSError('Independent metadata report readback differs')
    return pin(raw)


def check(condition, label):
    if not condition:
        raise AssertionError(label)


def tool(raw):
    value = json.loads(raw)
    check(value.get('isError') is not True, 'Original successful tool envelope')
    blocks = [x['text'] for x in value['content'] if x['type'] == 'text']
    check(len(blocks) == 1, 'One complete original JSON tool body')
    return json.loads(blocks[0])


def inspect_normal(directory, status_name, logs_name, expected_job, *, original_format='tool_envelope'):
    if original_format == 'flat_actual_body':
        s = json.loads((directory / status_name).read_bytes())
        l = json.loads((directory / logs_name).read_bytes())
        check('content' not in s and 'content' not in l, 'The original pure8 files are flat actual bodies')
    elif original_format == 'tool_envelope':
        s = tool((directory / status_name).read_bytes())
        l = tool((directory / logs_name).read_bytes())
    else:
        raise ValueError('Explicit original provenance format required')
    check(s['job_id'] == l['job_id'] == expected_job, 'Exact original job')
    check(s['state'] == 'succeeded' and s['exit_code'] == 0, 'Actual succeeded normal')
    for flag in ('output_complete', 'output_durable'):
        check(s[flag] is True, flag)
    for flag in ('timed_out', 'cancelled', 'automatic_retry'):
        check(s[flag] is False, flag)
    streams = {}
    for name in ('stdout', 'stderr'):
        r = l[name]; data = bytes.fromhex(r['bytes_hex'])
        check(r['offset'] == 0 and r['next_offset'] == r['size'] == len(data) and r['eof'] is True, 'Full stream EOF')
        check(data == r['text'].encode('utf8'), 'Raw stream words')
        check(s['log_bytes'][name] == {'seen': len(data), 'stored': len(data)}, 'Complete stream counters')
        check(s['log_synced'][name] is True and s['log_truncated'][name] is False and s['log_errors'][name] is None, 'Stream durable status')
        streams[name] = pin(data)
    return {'job_id': expected_job, 'state': s['state'], 'exit_code': s['exit_code'], 'streams': streams,
            'original_status': pin((directory / status_name).read_bytes()),
            'original_logs': pin((directory / logs_name).read_bytes())}


def main():
    began = time.monotonic()
    save('REQUEST.json', {'operation': 'source identity, ZIP/CRC/EOF, inherited bytes, AST/compile-only, saved prerequisite normal',
        'source': str(SOURCE), 'pins': PINS, 'candidate_imports': 0, 'candidate_functions': 0,
        'new_science_native_codec_target_H_Git_actions': 0})
    report = {'schema': 'repo-audit.hard-lower-paired-source-metadata.v1', 'passed': False}
    try:
        for name, expected in PINS.items():
            check(pin((SOURCE / name).read_bytes()) == expected, 'Frozen ' + name)
        mf = json.loads((SOURCE / 'SOURCE_MANIFEST.json').read_bytes())
        expected = dict(mf['files']); expected['SOURCE_MANIFEST.json'] = PINS['SOURCE_MANIFEST.json']
        check(len(mf['files']) == 173, '173 source payloads')
        members = {}; syntax = []
        with zipfile.ZipFile(SOURCE / 'SOURCE_ONLY.zip') as z:
            names = z.namelist()
            check(len(names) == len(set(names)) == 174 and set(names) == set(expected), 'Exact 174 ZIP members')
            for name in names:
                rel = PurePosixPath(name)
                check(not rel.is_absolute() and '..' not in rel.parts and '\\' not in name and not name.endswith('/'), 'Confined source member')
                raw = z.read(name)
                check(pin(raw) == expected[name], 'Member SHA/CRC/EOF ' + name)
                check(raw == (SOURCE / name).read_bytes(), 'Source/archive original equality ' + name)
                members[name] = pin(raw)
                if name.endswith('.py'):
                    tree = ast.parse(raw, filename=name)
                    compile(tree, name, 'exec', dont_inherit=True)
                    syntax.append({'name': name, **pin(raw), 'AST_compile_only': True})
        check(len(syntax) == 92, '92 Python AST/compile-only')
        save('MEMBERS_AND_AST.json', {'files': members, 'syntax': syntax, 'candidate_imports': 0, 'candidate_functions': 0})
        inherited = {}
        for prefix, manifest_sha, count in (
            ('dependencies/base', '128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0', 80),
            ('dependencies/lower', '2c784c958b1f1d49d9ac53aaf5a70fa1fe83d541862767818d9d432ab13ef479', 15)):
            raw = (SOURCE / prefix / 'SOURCE_MANIFEST.json').read_bytes()
            check(pin(raw)['sha256'] == manifest_sha, 'Exact inherited manifest')
            old = json.loads(raw)['files']; check(len(old) == count, 'Complete inherited payload count')
            for name, wanted in old.items():
                check(pin((SOURCE / prefix / name).read_bytes()) == wanted, 'Complete inherited payload ' + name)
            inherited[prefix] = {'manifest': pin(raw), 'all_payloads': count}
        origins = json.loads((SOURCE / 'metadata/INHERITED_ORIGINS.json').read_bytes())['copies']
        external_missing = []; external_same = 0
        for row in origins:
            wanted = {k: row[k] for k in ('bytes', 'sha256')}
            check(pin((SOURCE / row['destination']).read_bytes()) == wanted, 'Inherited destination pin')
            original = Path(row['source'])
            if original.is_file():
                check(pin(original.read_bytes()) == wanted, 'Existing inherited origin exact bytes')
                external_same += 1
            else:
                external_missing.append({'path': str(original), 'pin': wanted})
        save('INDEPENDENT_INHERITANCE.json', {'manifests': inherited, 'origin_records': len(origins),
            'existing_originals_equal': external_same, 'originals_not_available_at_declared_path': external_missing,
            'all_in_package_pins_equal': True})
        pure = SOURCE / 'provenance/lower_pure_actual'
        pure_pins = json.loads((pure / 'PINS.json').read_bytes())
        for name, expected_pin in pure_pins.items():
            check(pin((pure / name).read_bytes()) == expected_pin, 'Exact saved prerequisite ' + name)
        receipt = json.loads((pure / 'fixed_eight_first_v1.RECEIPT.original.json').read_bytes())
        counts = {'requests': 33, 'returns': 25, 'expected_rejections': 8}
        check(receipt['passed'] is True and receipt['math_error'] is None and receipt['counts'] == counts, 'Original pure8 actual status')
        check(receipt['source_manifest_sha256'] == inherited['dependencies/lower']['manifest']['sha256'], 'Pure8/lower source identity')
        old_members = receipt['preservation']['full_members']['$tuple']
        check(receipt['preservation']['passed'] is True and receipt['preservation']['complete_EOF_CRC_and_byte_readback'] is True, 'Original archive return')
        old_inventory = []
        with zipfile.ZipFile(pure / 'fixed_eight_first_v1.ORIGINALS.original.zip') as z:
            check(len(old_members) == 103 and z.namelist() == [r['name'] for r in old_members], 'All 103 prior members')
            for row in old_members:
                raw = z.read(row['name'])
                check(pin(raw) == {k: row[k] for k in ('bytes', 'sha256')}, 'Prior full SHA/CRC/EOF')
                old_inventory.append({'name': row['name'], **pin(raw)})
        check((pure / 'SOURCE_BEFORE.json').read_bytes() == (pure / 'SOURCE_AFTER.json').read_bytes(), 'Prior source before/after exact')
        saved_result = json.loads((pure / 'RESULT.json').read_bytes())
        saved_process = json.loads((pure / 'PROCESS.json').read_bytes())
        check(saved_result['passed'] is True and saved_result['counts'] == counts, 'Original pure8 result')
        check(saved_process['math_completed'] is True and saved_process['error'] is None and saved_process['counts'] == counts, 'Original pure8 process')
        old_normals = {'lower_pure': inspect_normal(pure, 'NORMAL_STATUS.original.json', 'NORMAL_LOGS.original.json', '1a2b9b2e7aa-49c7-1876', original_format='flat_actual_body')}
        for arm in ('joint', 'direct'):
            directory = SOURCE / 'provenance' / (arm + '_normal')
            admission = json.loads((directory / 'ROOT_ADMISSION.json').read_bytes())
            check(len(admission['rows']) == 2, 'Original science and independent reader normals')
            old_normals[arm] = []
            for row in admission['rows']:
                label = row['label']
                value = inspect_normal(directory, label + '_STATUS_001.original.json', label + '_LOGS_001.original.json', row['job_id'])
                check(value['original_status'] == {k: row['status'][k] for k in ('bytes','sha256')}, 'Original root status pin')
                check(value['original_logs'] == {k: row['logs'][k] for k in ('bytes','sha256')}, 'Original root logs pin')
                stream_pins = row['script_streams'] if arm == 'joint' else row['streams']
                for stream in ('stdout', 'stderr'):
                    check(pin((directory / (label + '.' + stream + '.original')).read_bytes()) == value['streams'][stream] == {k: stream_pins[stream][k] for k in ('bytes','sha256')}, 'Raw stream / original normal / declared scope')
                old_normals[arm].append(value)
        save('PREREQUISITE_ORIGINALS.json', {'normal': old_normals, 'pure8_members': old_inventory,
            'pure8_pins': pure_pins, 'pure8_counts': counts, 'old_large_joint_direct_archives_reread': False,
            'prior_archives_accepted_only_through_pinned_original_admissions': True,
            'new_qualification_or_science': 0})
        report.update(passed=True, source_payloads=173, source_zip_members=174, source_expanded_bytes=sum(x['bytes'] for x in members.values()),
            AST_compile_only=92, inherited_base_payloads=80, inherited_lower_payloads=15,
            existing_originals_equal=external_same, declared_origin_missing=len(external_missing),
            pure8_archive_members=103, original_normal_count=5,
            source_and_archive_identities=PINS,
            qualification_replayed=False, candidate_imports=0, candidate_calls=0,
            decision_scope='Identity/syntax/prior saved originals only; independent semantic review is separate')
    except BaseException as exc:
        report['error'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    report['elapsed_seconds'] = time.monotonic() - began
    save('METADATA_RESULT.json', report)
    print(json.dumps(report, sort_keys=True), flush=True)
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
