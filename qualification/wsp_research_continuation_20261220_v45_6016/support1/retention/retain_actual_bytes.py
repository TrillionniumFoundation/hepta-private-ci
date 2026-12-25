"""Byte-only retention of the already completed root execution. No science import."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import stat
import zipfile

ROOT = Path('/home/agent/wsp601614-wsp-continuation-20261220')
PREP = ROOT / 'q147_onecoord_family_preparation_v1'
EXECUTION = ROOT / 'q147_onecoord_family_execution_v1'
CLOSEOUT = ROOT / 'q147_onecoord_family_closeout_v1'
ROOT_REVIEW = Path('/home/agent/wsp601614-root-publication-v45-20261220')
KEY = 'wsp601614-q147-onecoord-family-original46686-20261220-v1'
WORK = EXECUTION / 'work' / KEY
SCI = WORK / 'scientific'
ARCHIVE = ROOT / 'archives' / 'Hepta_Q147_Complete_One_Coordinate_F32_Family_Actual_20261220_V1.private.zip'


def pin(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def read_file(path):
    st = path.lstat()
    assert stat.S_ISREG(st.st_mode) and not path.is_symlink(), str(path)
    return path.read_bytes()


def check(data, expected):
    actual = pin(data)
    assert actual == {k: expected[k] for k in ('bytes', 'sha256')}, (actual, expected)
    return actual


def write_new(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def safe_members(z):
    names = z.namelist()
    assert len(names) == len(set(names))
    for n in names:
        p = PurePosixPath(n)
        assert not p.is_absolute() and '..' not in p.parts and not n.endswith('/')
    return names


assert not ARCHIVE.exists()
assert not (CLOSEOUT / 'BYTE_ONLY_ACTUAL_REVIEW.json').exists()
ready = json.loads(read_file(PREP / 'READY_FOR_ROOT_REVIEW.json'))
closure = []
for e in ready['source_and_input_closure']:
    p = Path(e['path'])
    closure.append({'path': str(p), **check(read_file(p), e)})
assert len(closure) == 37
sources = []
for e in ready['complete_source_files']:
    a = read_file(PREP / 'source' / e['name'])
    check(a, e)
    assert read_file(WORK / 'source' / e['name']) == a
    sources.append({'name': e['name'], **pin(a)})
assert len(sources) == 13
for e in ready['complete_private_inputs']:
    check(read_file(PREP / 'inputs12' / e['name']), e)
assert read_file(EXECUTION / 'control' / 'run_once.py') == read_file(PREP / 'run_once.py')
assert read_file(EXECUTION / 'control' / 'LOCAL_ENVELOPE_FROZEN.json') == read_file(PREP / 'LOCAL_ENVELOPE_FROZEN.json')

result = json.loads(read_file(SCI / 'RESULT.json'))
process = json.loads(read_file(EXECUTION / 'control' / 'PROCESS_RECEIPT.json'))
entry = json.loads(read_file(SCI / 'ENTRY_RESULT.json'))
supervisor = json.loads(read_file(WORK / 'SUPERVISOR_RESULT.json'))
index = json.loads(read_file(WORK / 'OUTPUT_ARCHIVE_INDEX.json'))
assert result['scientific_key'] == KEY and result['scientific_completed'] is True
assert result['status'] == 'SINGLE_COORDINATE_F32_ORIGINAL_CONTRACT_PASSED'
assert result['exit_code'] == 0 and result['exact_original46686_passed'] is True
assert result['original_active_failure_count'] == {'old': 0, 'new': 0}
assert result['actual_changed_Q_storage_coordinates'] == [56]
assert result['analytic_families_considered'] == 147 and result['implicit_family_parameter_hypotheses'] == 95
assert process['child_exit_code'] == 0
assert supervisor['scientific_completed'] is True and supervisor['exit_code'] == 0
assert supervisor['archive_complete'] is True and index['archive_complete'] is True
retained = []
for e in result['retained_outputs']:
    retained.append({'path': e['path'], **check(read_file(SCI / e['path']), e)})
assert len(retained) == 22
assert {e['path'] for e in index['files']} == {p.name for p in SCI.iterdir() if p.is_file()}
assert len(index['files']) == 24
all_scientific = []
for e in index['files']:
    all_scientific.append({'path': e['path'], **check(read_file(SCI / e['path']), e)})
archives = []
for e in index['parts']:
    path = WORK / e['path']
    check(read_file(path), e)
    with zipfile.ZipFile(path) as z:
        names = safe_members(z)
        assert set(names) == set(e['scientific_files']) | {'ADMITTED_PROTOCOL.json', 'ARCHIVE_MANIFEST.json'}
        for n in e['scientific_files']:
            assert z.read(n) == read_file(SCI / n)
        assert z.read('ADMITTED_PROTOCOL.json') == read_file(PREP / 'PROTOCOL_FROZEN.json')
        manifest = json.loads(z.read('ARCHIVE_MANIFEST.json'))
        assert manifest['files'] == index['files']
        assert manifest['scientific_key'] == KEY and manifest['scientific_completed'] is True
        members = [{'path': n, **pin(z.read(n))} for n in names]
    archives.append({'path': e['path'], **pin(read_file(path)), 'members': members})
assert len(archives) == 1
check(read_file(WORK / 'OUTPUT_ARCHIVE_INDEX.json'), supervisor['archive_index'])
check(read_file(SCI / 'RESULT.json'), supervisor['worker_result'])

root_originals = []
for name in ('ROOT_SUPPORT1_EXECUTION_ADMISSION.json', 'ROOT_SUPPORT1_COMPLETE_STATIC_PREFLIGHT.json',
             'ROOT_SUPPORT1_EXECUTION_TOOL_ORIGINALS.json', 'ROOT_SUPPORT1_ACTUAL_BYTE_REVIEW.json'):
    data = read_file(ROOT_REVIEW / name)
    write_new(CLOSEOUT / 'root_originals' / name, data)
    root_originals.append({'path': name, **pin(data)})
root_tool = json.loads(read_file(CLOSEOUT / 'root_originals' / 'ROOT_SUPPORT1_EXECUTION_TOOL_ORIGINALS.json'))
assert root_tool['terminal']['exit_code'] == 0 and root_tool['scientific_child_launched_once'] is True
root_byte = json.loads(read_file(CLOSEOUT / 'root_originals' / 'ROOT_SUPPORT1_ACTUAL_BYTE_REVIEW.json'))
assert root_byte['new_scientific_calls_in_review'] == 0 and root_byte['all_original46686_passed'] is True
for e in root_byte['execution_files']:
    # The independent root receipt uses its preserved relative execution paths.
    p = Path(e['relative_path'])
    if not p.is_absolute():
        p = EXECUTION / p
    check(read_file(p), e)

input_zip_members = []
for path in sorted((PREP / 'inputs12').glob('*.zip')):
    with zipfile.ZipFile(path) as z:
        names = safe_members(z)
        input_zip_members.append({'archive': path.name, **pin(read_file(path)),
                                  'members': [{'path': n, **pin(z.read(n))} for n in names]})
review = {
    'schema': 'wsp.completed-support1-byte-retention.v1',
    'scientific_key': KEY,
    'status': 'COMPLETED_SAVED_BYTES_VERIFIED_WITHOUT_SCIENTIFIC_REPLAY',
    'new_model_solver_native_training_constraint_or_interval_evaluations': 0,
    'already_completed_execution_performer': 'root',
    'originals_modified': False,
    'frozen_closure': closure,
    'executed_source_byte_equality': sources,
    'retained_RESULT_outputs': retained,
    'all_scientific_files': all_scientific,
    'original_archive_parts': archives,
    'input_archive_members': input_zip_members,
    'root_originals': root_originals,
    'RESULT': pin(read_file(SCI / 'RESULT.json')),
    'PROCESS_RECEIPT': pin(read_file(EXECUTION / 'control' / 'PROCESS_RECEIPT.json')),
    'candidate': pin(read_file(SCI / 'QUARANTINED_CANDIDATE_MODEL.json.gz')),
    'exact_original46686_passed': result['exact_original46686_passed'],
    'actual_Actor_NDU_OOS_or_deployment_qualification': False,
    'cost_label': 'Popen.wait plus RUSAGE_CHILDREN delta; not explicit wait4',
}
write_new(CLOSEOUT / 'BYTE_ONLY_ACTUAL_REVIEW.json', encoded(review))

items = []
for label, base in (('preparation', PREP), ('actual', EXECUTION), ('retention', CLOSEOUT)):
    for p in sorted(base.rglob('*')):
        if p.is_file():
            b = read_file(p)
            items.append((label + '/' + p.relative_to(base).as_posix(), p, b))
assert len({n for n, _, _ in items}) == len(items)
manifest = {'schema': 'wsp.complete-private-actual-archive.v1', 'scientific_key': KEY,
            'new_scientific_calls': 0, 'files': [{'path': n, **pin(b)} for n, _, b in items]}
ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(ARCHIVE, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for name, _, data in items:
        z.writestr(name, data)
    z.writestr('MANIFEST.json', encoded(manifest))
with ARCHIVE.open('rb') as f:
    os.fsync(f.fileno())
with zipfile.ZipFile(ARCHIVE) as z:
    assert set(safe_members(z)) == {n for n, _, _ in items} | {'MANIFEST.json'}
    for name, path, data in items:
        assert z.read(name) == data and read_file(path) == data
    assert z.read('MANIFEST.json') == encoded(manifest)
receipt = {'archive_path': str(ARCHIVE), **pin(read_file(ARCHIVE)),
           'content_files': len(items), 'members': len(items) + 1,
           'raw_content_bytes': sum(len(b) for _, _, b in items),
           'complete_archive_member_readback_passed': True,
           'new_scientific_calls': 0,
           'review': pin(read_file(CLOSEOUT / 'BYTE_ONLY_ACTUAL_REVIEW.json'))}
write_new(CLOSEOUT / 'ACTUAL_ARCHIVE_READY.json', encoded(receipt))
print(json.dumps(receipt, sort_keys=True))
