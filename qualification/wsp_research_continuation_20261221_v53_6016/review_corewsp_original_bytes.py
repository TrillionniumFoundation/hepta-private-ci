"""Metadata-only independent byte review. No model, NumPy or target imports."""
from pathlib import Path
import hashlib
import io
import json
import struct
import zipfile

H = Path('/tmp/wsp601614-hia-corewsp-20261221-v1')
R = Path('/tmp/wsp601614-root-v51-recovery-20261221/continuation_v53')
S = H / 'actual_artifacts/wsp601614-corewsp-official-three-fixtures-20261221-v1/scientific'
def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
def check(raw, record):
    assert pin(raw) == {k: record[k] for k in ('bytes', 'sha256')}

archive = H / 'CoreWSP_Official3_18Build_Complete_Actual_20261221.private.zip'
archive_raw = archive.read_bytes()
assert pin(archive_raw) == {'bytes': 772890, 'sha256': '4f287451bd06ed1c0c0adbcb5d93bfd8a1a1b196f985b609220d2da629292e97'}
with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
    names = z.namelist()
    assert len(names) == len(set(names)) == 125
    manifest = json.loads(z.read('FULL_MANIFEST.json'))
    assert len(manifest['files']) == 124
    assert set(names) == {'FULL_MANIFEST.json'} | {item['path'] for item in manifest['files']}
    for item in manifest['files']:
        check(z.read(item['path']), item)

idx_raw = (S / 'INDEX.json').read_bytes()
assert pin(idx_raw) == {'bytes': 8148, 'sha256': '5119be485864929201e9927d9caacd58407f43f7734992097ead7b46a26e83f8'}
idx = json.loads(idx_raw)
body = bytearray()
assert len(idx['parts']) == 6
for i, item in enumerate(idx['parts']):
    assert item['path'] == f'PART_{i:02d}.bin'
    raw = (S / item['path']).read_bytes()
    check(raw, item)
    assert raw[:32] == struct.pack('<8sIIQQ', b'CWSPP01\x00', i, 6, 4194304 - 32, 0)
    body.extend(raw[32:])
assert len(body) == idx['raw_actual_bytes'] == 145929
assert len(idx['objects']) == 45
objects, cursor, model_count = {}, 0, 0
for item in idx['objects']:
    assert item['complete'] is True and item['offset'] == cursor
    raw = bytes(body[cursor:cursor + item['bytes']])
    check(raw, item)
    assert (H / 'actual_logical_objects' / item['name']).read_bytes() == raw
    if item['name'].endswith('.npz'):
        with zipfile.ZipFile(io.BytesIO(raw)) as model_zip:
            assert model_zip.testzip() is None
            assert len(model_zip.namelist()) == len(set(model_zip.namelist()))
        model_count += 1
    objects[item['name']] = pin(raw)
    cursor += item['bytes']
assert cursor == len(body) and model_count == 18
events = (S / 'EVENTS.jsonl').read_bytes()
check(events, idx['events'])
event_rows = [json.loads(line) for line in events.splitlines()]
assert len(event_rows) == 148
acceptance = json.loads((H / 'ACTUAL_JOINT_ACCEPTANCE.json').read_bytes())
assert acceptance['status'] == 'PASSED_FIXED_THREE_FIXTURE_REPRODUCTION'
assert acceptance['normal_release_confirmed'] is True
assert acceptance['actual_call_records'] == {'auc': 18, 'build': 18, 'forward': 15}
result = {
    'schema': 'hepta.wsp.root-corewsp-original-byte-review.v1',
    'scope': 'bytes, complete archive CRC/SHA, original part reconstruction and saved receipt checks only',
    'archive': pin(archive_raw), 'archive_members': 125, 'archive_payloads_checked': 124,
    'INDEX': pin(idx_raw), 'physical_parts': 6, 'logical_objects': len(objects),
    'logical_payload_bytes': cursor, 'npz_containers_CRC_checked': model_count,
    'event_rows': len(event_rows), 'normal_release_record_checked': True,
    'actual_result_sha256': '1ea3dffbd9872ab155ab401a6a85308809adbac54375af6966fd979c223e1620',
    'new_model_or_train_or_AUC_or_build_calls': 0,
    'all_original_bytes_verified': True, 'objects': objects,
    'runtime_publication_commit': 'aefd82c14409c87e9e1fcd2f316065e2d4ca71e8',
    'actual_archive_library_id': 'libfile_fde3_f-1ff7afc01a148191b24f8bdd89edab35_8da960a3c0b48191a74898256d846263'
}
target = R / 'ROOT_COREWSP_ORIGINAL_BYTE_REVIEW.json'
with target.open('x') as f:
    json.dump(result, f, indent=2, ensure_ascii=False)
    f.write('\n')
print(json.dumps({'output': str(target), **pin(target.read_bytes()), 'logical_objects': len(objects), 'all_original_bytes_verified': True}))
