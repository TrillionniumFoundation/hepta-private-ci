"""Recover only pinned old parameter/manifest bytes; count existing mask metadata.

No model/NumPy import, fitting, head/hidden inference, policy DP, or projection.
The complete archive is hashed opaquely; only the named fit assets are inflated.
"""
from pathlib import Path
import base64
import collections
import encodings.cp437
import gzip
import hashlib
import io
import json
import os
import resource
import signal
import struct
import sys
import time
import zipfile

ARCHIVE = Path('/home/qian-qi/wsp0b80-ownc-head196-completed-archive-20261221/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip')
ARCHIVE_PIN = dict(bytes=152472944, sha256='0576c1d712ce8b852742250d255b7dd4a9e111121a8a59cddce72fdc6f1c4641')
INDEX_PIN = dict(bytes=15339331, sha256='05eda96ab841a8122705347b10f42952ea0f4cb1562a835b0747fd1a56e1d553')
OWN = Path('/home/qian-qi/wsp0b80-head147-reward-only-export-preparation-v1/export_once')
OUT = Path('/home/qian-qi/wsp0b80-belief49-saved-reference-mask-read-v2')
SPEC = {
    'direct_belief49/THETA.f64le': (1568, 'f6d3d33a3ddb68d5b5597d6a04bfbb7fdf40933ef7b7fd31aefd3920756eb1ef'),
    'direct_belief49/HEAD196.safetensors': (1968, '49c8cc4d21d5c8dec35b7852476654155b74f0a2bb9666384dca4c15ad81709b'),
    'direct_belief49/HEAD196_MAPPING.json': (30260, 'f51588296473637e3325178ed8a6e20001ef3cc2cef6200e3a273a794cdc33c4'),
    'THETA0.f64le': (1568, '97999769775dcd1eb7c37e498500bcaf377a12d472343be36c718dc8124060c8'),
    'PARENT_HEAD196.safetensors': (1968, '05ba53e319dc0bec062edb0dd69738d6717a3ff67f7a13823635428c14cb222b'),
    'PARENT_HEAD196_MAPPING.json': (30260, '017e6d83292644e390a3147f95b1a3119fe478681ad02530267ad1f89ad30f65'),
    'SEALED_PARAMETERS.json': (5495, '6b5bdd12dec92c9bec8534f46bcd162752eacc490dbcaf3852fdf71ede68671f'),
    'OUTPUT_MANIFEST.json': (126598, 'e1bf1cbdc7c7bab65d96dca98624d711ffad0d3d7ca1f7be088d110064a6797e'),
    'RESULT.json': (37673, 'fbdf9686e0ab50c1a995cdb00bac16d8a308fd00486ed4f88c0909790dc129e1'),
}


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def exact_file(path, expected):
    assert path.is_file() and not path.is_symlink() and path.stat().st_size == expected['bytes']
    raw = path.read_bytes()
    assert pin(raw) == expected
    return raw


def main():
    wall, cpu = time.monotonic(), time.process_time()
    os.umask(0o077); sys.set_int_max_str_digits(20000)
    resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
    resource.setrlimit(resource.RLIMIT_AS, (512*1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2,)*2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.alarm(25)
    assert os.getpriority(os.PRIO_PROCESS, 0) >= 15
    assert ARCHIVE.is_file() and not ARCHIVE.is_symlink() and ARCHIVE.stat().st_size == ARCHIVE_PIN['bytes']
    digest = hashlib.sha256()
    with ARCHIVE.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024**2), b''):
            digest.update(chunk)
    assert digest.hexdigest() == ARCHIVE_PIN['sha256']
    OUT.mkdir(mode=0o700, exist_ok=False)
    outputs, saved, paths, total = [], {}, {}, 0

    def write(name, raw):
        nonlocal total
        assert Path(name).name == name and len(raw) <= 1024**2 and total+len(raw) <= 4*1024**2
        total += len(raw)
        with (OUT/name).open('xb') as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        assert (OUT/name).read_bytes() == raw
        outputs.append(dict(name=name, **pin(raw)))

    with zipfile.ZipFile(ARCHIVE) as archive:
        raw = archive.read('ARCHIVE_INDEX.json')
        assert pin(raw) == INDEX_PIN
        index = json.loads(raw)
        for name, (size, sha) in SPEC.items():
            logical = 'v3/fit/'+name
            expected = dict(bytes=size, sha256=sha)
            assert index['logical_files'][logical] == expected and index['assets'][sha] == size
            raw = archive.read('assets/'+sha)
            assert pin(raw) == expected
            saved[name] = raw
            paths[logical] = dict(**expected, archive_member='assets/'+sha, original_path=index['source_paths'][logical])
            write(name.replace('/', '__'), raw)
    manifest = {row['name']: {key: row[key] for key in ('bytes', 'sha256')}
                for row in json.loads(saved['OUTPUT_MANIFEST.json'])}
    for name, (size, sha) in SPEC.items():
        if name != 'OUTPUT_MANIFEST.json':
            assert manifest[name] == dict(bytes=size, sha256=sha)
    seal = json.loads(saved['SEALED_PARAMETERS.json'])
    belief = seal['candidates']['direct_belief49']
    assert belief['active_heads'] == [False, False, False, True]
    assert seal['rho_squared_exact'] == '7473634191514381335401/18889465931478580854784'
    for key in ('parameters','head_safetensors','head_byte_mapping'):
        row = belief[key]
        assert pin(saved[row['name']]) == {k: row[k] for k in ('bytes','sha256')}

    bodies, headers = {}, {}
    for which, name in (('parent','PARENT_HEAD196.safetensors'),('belief','direct_belief49/HEAD196.safetensors')):
        raw = saved[name]
        count = struct.unpack('<Q', raw[:8])[0]
        assert 0 < count <= 512 and 8+count+1568 == len(raw)
        headers[which] = json.loads(raw[8:8+count])
        bodies[which] = raw[8+count:]
    assert pin(bodies['parent']) == dict(bytes=1568,sha256='f51f30195db1ed5d3fe5cc9903889ae67948ae2c33e58be3a71048ff49ee0033')
    protected = list(range(144))+[192,193,194]
    assert all(bodies['parent'][8*i:8*i+8] == bodies['belief'][8*i:8*i+8] for i in protected)
    write('REFERENCE_BELIEF_BODY196.f64le', bodies['belief'])
    write('ORIGINAL_PARENT_BODY196.f64le', bodies['parent'])

    own_manifest_pin = dict(bytes=96498,sha256='7fa5bc6ef1fde7390510a49777c67382e48e9a5e5d93cc5d693ecbe3d1012c26')
    own_manifest_raw = exact_file(OWN/'OUTPUT_MANIFEST.json', own_manifest_pin)
    own_manifest = {r['name']:{k:r[k] for k in ('bytes','sha256')} for r in json.loads(own_manifest_raw)}
    axis_pin = dict(bytes=24963,sha256='f2ff30585139283f3ae98fb0e1180ac0fc0000a787eb4ac0ea37c4855e58bc44')
    axis_raw = exact_file(OWN/'CASE_INDEX.json', axis_pin)
    assert own_manifest['CASE_INDEX.json'] == axis_pin
    axis = json.loads(axis_raw)
    assert len(axis) == 177
    patterns, counters, cases = collections.Counter(), collections.Counter(), []
    for ordinal, row in enumerate(axis):
        name = f'development_{ordinal:03d}/OWN_SAFE_INPUTS.json.gz'
        expected = {k:row[k] for k in ('bytes','sha256')}
        assert row['name'] == name and expected == own_manifest[name] and expected['bytes'] <= 4*1024**2
        raw = exact_file(OWN/name, expected)
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
            expanded = stream.read(16*1024**2+1)
        assert len(expanded) <= 16*1024**2
        value = json.loads(expanded)
        masks = value['masks']
        assert len(masks) == value['states']
        local = collections.Counter()
        for mask in masks:
            assert type(mask) is list and len(mask) == 6 and all(type(x) is bool for x in mask)
            code = ''.join('1' if x else '0' for x in mask)
            patterns[code] += 1; local[code] += 1
            counters['states'] += 1; counters['STOP_legal'] += mask[0]
            counters['terminal4_legal'] += mask[4]; counters['terminal5_legal'] += mask[5]
            counters['both_terminal_legal'] += mask[4] and mask[5]
            counters['terminal_legality_equal'] += mask[4] == mask[5]
        cases.append(dict(ordinal=ordinal,case_id=value['case_id'],states=value['states'],mask_counts=dict(local),input=dict(name=name,**expected)))
    assert counters['states'] == 76984
    result = dict(scope='saved byte recovery and saved mask counting only',archive=dict(path=str(ARCHIVE),**ARCHIVE_PIN),
        archive_index=INDEX_PIN,selected_logical_assets=paths,fit_manifest=pin(saved['OUTPUT_MANIFEST.json']),
        original_seal=pin(saved['SEALED_PARAMETERS.json']),reference_body=pin(bodies['belief']),parent_body=pin(bodies['parent']),
        original_Theta0=pin(saved['THETA0.f64le']),safetensor_headers=headers,protected_word_bytes_equal=147,
        own_manifest=own_manifest_pin,own_case_axis=axis_pin,mask_counts=dict(counters),mask_patterns=dict(patterns),cases=cases,
        fit_calls=0,head_calls=0,Actor_calls=0,projection_calls=0,DP_calls=0,new_worlds=0,
        independent_members_decoded=0,CPU_before_result=time.process_time()-cpu,wall_before_result=time.monotonic()-wall)
    write('SAVED_REFERENCE_MASK_RESULT.json',(json.dumps(result,sort_keys=True,indent=2)+'\n').encode())
    write('RECOVERY_OUTPUT_MANIFEST.json',(json.dumps(outputs,sort_keys=True,indent=2)+'\n').encode())
    print(json.dumps(dict(output=str(OUT),files=len(outputs),output_bytes=total,reference_body=pin(bodies['belief']),
        mask_counts=dict(counters),CPU_after_fsync=time.process_time()-cpu,wall_after_fsync=time.monotonic()-wall,
        model_or_projection_or_DP_calls=0)),flush=True)


if __name__ == '__main__':
    main()
