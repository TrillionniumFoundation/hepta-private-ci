"""Bounded read-only export of existing Direct LP margin operands.

Only the already saved complete-study capture is decoded, using the pinned
independent inert reader. No model class, LP, codec, score, target-source file,
or original science entry point is executed. The capture contains previously
exposed labels; the export omits target bodies and keeps only saved labels.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import struct
import sys
import time
import traceback

ROOT = Path('/home/qian-qi/work/ndu-text-block-readonly-29c21622-20261227-v2')
OUT = ROOT / 'box_projection_saved_v1'
SOURCE = ROOT / 'source'
AUDIT = ROOT / 'first_readback_v2'
SCI = Path('/home/qian-qi/work/ndu-text-block-development-n2-29c21622-20261226-v2/first_t_block_q1/science')
SOURCE_SHA = 'faeff63cc7949a8d144b6c6382e2eab54272559c624ff520597ae4fd04d3caef'
RESULT_SHA = '0b123196e0ab7413137430b009057672c222f7006d5c317f8c4f9a2a1071a980'
RECEIPT_SHA = 'a707d01627e4d805187bd718e1375ab2bce9692b34faa94476dacfc7f0b65139'
FRAME_PIN = {'bytes': 84296986, 'sha256': 'b1d3fcd9b7b3a021b714adc9d497901a1e4233745361d870dfee35c033829a17'}
CAPTURE = 'snapshot_001855_complete_T_study_return'
CAPTURE_MANIFEST = '4d1f843aa3c8d257a36f71e400a01e68827b6ab709b8a92894444811ec406b42'
CAPTURE_FRAME = '016793389f2b7a024685494346be28ac836036550d5f5abe957e6f6e4a4fa389'
X_PIN = {'bytes': 51272, 'sha256': '966746b85bcc199e2952d8383fdde18d1464e28dde075b095a4ba26523be43e9'}
START = time.monotonic()
MAX_TOTAL_OUTPUT = 4 << 20
WRITTEN = 0


def clock_gate():
    if time.monotonic() - START > 60:
        raise TimeoutError('Fixed60-second existing-artifact read-only budget')


def token(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns)


def read_regular(path, cap, *, keep=False):
    path = Path(path)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or not 0 <= before.st_size <= cap:
            raise ValueError('Bounded single-link regular original required: ' + str(path))
        h = hashlib.sha256(); size = 0; parts = []
        while True:
            b = os.read(fd, 1 << 20)
            if not b:
                break
            size += len(b)
            if size > cap:
                raise ValueError('Original read exceeds its fixed byte bound')
            h.update(b)
            if keep:
                parts.append(b)
            clock_gate()
        after = os.fstat(fd)
        if token(before) != token(after) or size != before.st_size:
            raise ValueError('Original changed while read')
        return {'bytes': size, 'sha256': h.hexdigest()}, b''.join(parts) if keep else None
    finally:
        os.close(fd)


def write(name, raw):
    # Returned projections are persisted before downstream validation/deadline.
    global WRITTEN
    if type(raw) is not bytes or '/' in name or not name:
        raise ValueError('Flat output bytes required')
    if WRITTEN + len(raw) > MAX_TOTAL_OUTPUT:
        raise ValueError('Fixed4MiB total retained output budget')
    with (OUT / name).open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    WRITTEN += len(raw)
    actual = (OUT / name).read_bytes()
    if actual != raw:
        raise ValueError('Complete output readback differs')
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def save(name, value, *, compact=False):
    return write(name, (json.dumps(value, sort_keys=True, allow_nan=False,
                   separators=(',', ':') if compact else None,
                   indent=None if compact else 2) + '\n').encode())


def source_identity():
    pin, raw = read_regular(SOURCE / 'SOURCE_MANIFEST.json', 1 << 20, keep=True)
    if pin['sha256'] != SOURCE_SHA:
        raise ValueError('Pinned independent source manifest')
    mf = json.loads(raw)['files']
    paths = tuple(SOURCE.rglob('*'))
    if any(p.is_symlink() for p in paths):
        raise ValueError('Independent source contains a symlink')
    names = {p.relative_to(SOURCE).as_posix() for p in paths if p.is_file()}
    if names != set(mf) | {'SOURCE_MANIFEST.json'}:
        raise ValueError('Independent source membership differs')
    for name, expected in mf.items():
        if read_regular(SOURCE / name, 2 << 20)[0] != expected:
            raise ValueError('Independent source bytes differ: ' + name)
    return {'manifest': pin, 'files': mf}


def main():
    os.umask(0o077)
    OUT.mkdir(exist_ok=False)
    resource.setrlimit(resource.RLIMIT_CPU, (65, 70))
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
    sys.dont_write_bytecode = True
    passed = False; error = None; projection_pin = None
    try:
        before = source_identity(); save('SOURCE_BEFORE.json', before)
        rr_pin, rr = read_regular(AUDIT / 'READBACK_RESULT.json', 1 << 20, keep=True)
        rc_pin, rc = read_regular(ROOT / 'first_readback_v2.RECEIPT.json', 1 << 20, keep=True)
        write('READBACK_RESULT.original.json', rr)
        write('READBACK_RECEIPT.original.json', rc)
        if rr_pin['sha256'] != RESULT_SHA or rc_pin['sha256'] != RECEIPT_SHA:
            raise ValueError('Actual full-audit result/receipt identities differ')
        result = json.loads(rr); receipt = json.loads(rc)
        if not (result['passed'] and receipt['passed'] and result['checks'] == 10166
                and result['original_status'] == 'FAILED'
                and result['independent_audit_new_job'] == '1a2b6285272-d253-3ac95'):
            raise ValueError('Exact original failed-science/successful-readback composition')
        before_frame, _ = read_regular(SCI / 'records/RETURNS.frames', 128 << 20)
        save('FRAME_BEFORE.json', before_frame)
        if before_frame != FRAME_PIN:
            raise ValueError('Complete retained frame-file identity differs')
        sys.path[:0] = [str(SOURCE), str(SOURCE / 'vendor')]
        import numpy as np
        import tba_typed as inert
        from n4_return_reader import read_capture
        cap = read_capture(SCI / 'records', CAPTURE)
        save('CAPTURE_RETURN_METADATA.json', cap['manifest'])
        m = cap['manifest']
        if (m['frame']['sha256'] != CAPTURE_FRAME
                or m['frame']['manifest_sha256'] != CAPTURE_MANIFEST
                or m['frame_sequence'] != 3063 or m['capture_sequence'] != 3063):
            raise ValueError('Pinned complete study capture differs')
        visits = inert.count_capture_nodes(cap)
        save('DESCRIPTOR_VISITS.json', visits)
        value = inert.decode_capture(cap, actual_actor24_classes=False)
        p = value['new_T_proposals']['strong_direct_T']
        solver = p['complete_solver_return']; x = solver['x']

        def array_id(a, shape):
            if type(a) is not np.ndarray or a.dtype.str != '<f8' or a.shape != shape:
                raise ValueError('Exact original F64 array declaration')
            keys = [k for k, v in inert.ARRAY_CACHE.items() if v is a]
            if len(keys) != 1 or keys[0] not in cap['array_bytes']:
                raise ValueError('Original array CAS reference required')
            raw = cap['array_bytes'][keys[0]]
            return {'content_key': keys[0], 'npy_bytes': len(raw),
                    'npy_sha256': hashlib.sha256(raw).hexdigest(),
                    'dtype': a.dtype.str, 'shape': list(a.shape),
                    'raw_F64_sha256': hashlib.sha256(a.tobytes(order='C')).hexdigest()}

        xid = array_id(x, (6393,))
        if {'bytes': xid['npy_bytes'], 'sha256': xid['npy_sha256']} != X_PIN:
            raise ValueError('Direct solver X original words differ')
        samples = p['samples']; labels = p['matrix']['constraint_labels']
        if type(samples) is not tuple or len(samples) != 2 or type(labels) is not tuple or len(labels) != 744:
            raise ValueError('Exact two-sample/744-constraint Direct domain')
        rows = []
        for sid, s in enumerate(samples):
            f = s['feature_words']; logit = s['original_text']; a = s['alignment']
            fid = array_id(f, (16,)); lid = array_id(logit, (64, 257))
            positions = a['selected_positions']; targets = a['labels']
            if type(positions) is not tuple or type(targets) is not tuple or len(positions) != 4 or len(targets) != 4:
                raise ValueError('Exact saved four-slot alignment tuples')
            raw_feature = f.tobytes(order='C')
            raw_rows = b''.join(logit[o, 33:127].tobytes(order='C') for o in positions)
            rows.append({'sample_id': sid, 'ordinal': s['ordinal'], 'path': list(s['path']),
                         'packet_identity': s['packet_identity'], 'composed_identity': s['composed_identity'],
                         'source_generation_capture': s['source_generation_capture'],
                         'feature_original_array': fid, 'feature_words_le_hex': raw_feature.hex(),
                         'selected_logits_original_array': lid,
                         'selected_logits_shape': [4, 94], 'selected_logits_le_hex': raw_rows.hex(),
                         'selected_logits_raw_sha256': hashlib.sha256(raw_rows).hexdigest(),
                         'selected_positions': list(positions), 'selected_label_bytes': list(targets)})
        projection = {
            'schema': 'ndu.T.saved-Direct-margin-operands.v1',
            'source_capture': result['complete_result_capture'],
            'source_frame_file': FRAME_PIN, 'inert_source_manifest_sha256': SOURCE_SHA,
            'independent_full_readback_result_sha256': RESULT_SHA,
            'original_job': result['original_job'], 'original_status': 'FAILED',
            'raw_solver_status': solver['status'], 'raw_solver_success': solver['success'],
            'raw_solver_nit': solver['nit'], 'original_X': xid,
            'saved_supported': p['proposal_check']['supported'],
            'saved_fallback_to_zero': p['fallback_to_zero'],
            'beta_word_le_hex': struct.pack('<d', p['matrix']['beta']).hex(),
            'samples': rows, 'constraint_labels': [list(v) for v in labels],
            'projection_json_converts_only_saved_tuples_to_explicit_lists': True,
            'existing_complete_capture_contains_previously_exposed_supervision': True,
            'new_target_source_reads': 0, 'exported_target_bodies': 0,
            'new_model_LP_codec_score_native_or_candidate_calls': 0,
            'new_margin_or_projection_computation_in_this_reader': 0,
        }
        projection_pin = save('DIRECT_MARGIN_OPERANDS.json', projection, compact=True)
        clock_gate()
        if not (solver['status'] == 0 and solver['success'] is True
                and p['proposal_check']['supported'] is False and p['fallback_to_zero'] is True
                and projection['beta_word_le_hex'] == '000000000000f03f'):
            raise ValueError('Saved Direct original admission/fallback changed')
        expected = []
        for sid, s in enumerate(samples):
            if s['ordinal'] != sid or type(s['path']) is not tuple or s['path'] != ():
                raise ValueError('Direct uses exactly the two actual roots')
            for slot, (off, char) in enumerate(zip(s['alignment']['selected_positions'], s['alignment']['labels'])):
                if type(off) is not int or not 0 <= off < 64 or type(char) is not int or not 33 <= char < 127:
                    raise ValueError('Saved ASCII slot domain')
                expected.extend((sid, slot, off, char - 33, c) for c in range(94) if c != char - 33)
        if tuple(expected) != labels:
            raise ValueError('Complete exact saved constraint enumeration/order')
        after_frame, _ = read_regular(SCI / 'records/RETURNS.frames', 128 << 20)
        save('FRAME_AFTER.json', after_frame)
        after = source_identity(); save('SOURCE_AFTER.json', after)
        if after_frame != FRAME_PIN or before != after:
            raise ValueError('Original frame/source changed during read-only projection')
        passed = True
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
        save('FAILURE.json', error)
    usage = resource.getrusage(resource.RUSAGE_SELF)
    process = {'schema': 'ndu.T.saved-Direct-export.process.v1', 'passed': passed,
               'error': error, 'job_id': os.environ.get('HEPTA_RUNTIME_JOB_ID'),
               'wall_seconds': time.monotonic() - START,
               'user_cpu_seconds': usage.ru_utime, 'system_cpu_seconds': usage.ru_stime,
               'max_rss_kib': usage.ru_maxrss, 'original_science_status': 'FAILED',
               'new_scientific_calls': 0, 'new_target_source_reads': 0,
               'projection': projection_pin, 'output_root': str(OUT)}
    save('PROCESS.json', process)
    files = {}
    for path in OUT.iterdir():
        if path.is_file():
            raw = path.read_bytes()
            files[path.name] = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
    save('FILE_MANIFEST.json', {'files': files, 'inventory_errors': []})
    print(json.dumps(process, sort_keys=True), flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    sys.exit(main())
