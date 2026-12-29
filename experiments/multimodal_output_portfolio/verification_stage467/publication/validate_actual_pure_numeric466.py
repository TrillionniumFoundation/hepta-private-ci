"""Read existing pure8 archives and manufactured matrices; never run a candidate."""
from pathlib import Path
import hashlib
import json
import math
import os
import resource
import struct
import time
import zipfile

PURE = Path('/home/qian-qi/work/ndu-modal4-fragmentation-storage-29c21622-20261226-v1/first_pure8_v1')
NUMERIC = Path('/home/qian-qi/work/ndu-multinoise-manufactured-29c21622-20261226-v1/first_numeric_v2')
OUT = Path('/home/qian-qi/work/ndu-actual-readback-466-29c21622-20261226-v1')
PINS = {
    str(PURE / 'OUTER_RESULT.json'): (1588, '439385fac5338c53d98f0a42d601d8171d143015a384213b2c3f6059eac9e6dd'),
    str(PURE) + '.RECEIPT.json': (1045, '07190e098377806de211d53c5da4a9bc1f59fffd4b204a69dad9d3858d527990'),
    str(PURE / 'qualification/RESULT.json'): (99390, '7abb34afdcda39c4a441310719532936b41358454aba49ad1590028efb255551'),
    str(NUMERIC / 'RESULT.json'): (12246, '811e367ad832996b745d75fee51c6ebc6d6b28c4451f9e9686b1de75ad06d246'),
    str(NUMERIC / 'PLAN.json'): (1585, '1221b41e94e501e2dbb60db7b3437f697ce1eb60e656283b1109f856be3c4932'),
}

def identity(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 64 << 20:
        raise ValueError('Bounded regular original required: ' + str(path))
    h, size = hashlib.sha256(), 0
    with path.open('rb') as f:
        while b := f.read(1 << 20):
            h.update(b)
            size += len(b)
    return {'bytes': size, 'sha256': h.hexdigest()}

def load(path):
    return json.loads(path.read_bytes())

def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    assert path.read_bytes() == raw

def verify_archive(root, path, wanted):
    assert identity(path) == wanted
    mf = load(root / 'FILE_MANIFEST.json')
    assert mf['inventory_errors'] == []
    files = dict(mf['files'], **{'FILE_MANIFEST.json': identity(root / 'FILE_MANIFEST.json')})
    assert set(files) == {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        assert len(names) == len(set(names)) and set(names) == set(files)
        for name, expected in files.items():
            assert not Path(name).is_absolute() and '..' not in Path(name).parts
            assert identity(root / name) == expected
            h, size = hashlib.sha256(), 0
            with z.open(name) as f:
                while b := f.read(1 << 20):
                    h.update(b)
                    size += len(b)
            assert {'bytes': size, 'sha256': h.hexdigest()} == expected
    return {'archive': wanted, 'members': len(files), 'full_live_and_archive_SHA_EOF_CRC': True}

def verify_matrices(result):
    import numpy as np
    rows = []
    assert result['profile'] == 'ndu.multinoise.manufactured.periodic.v2'
    assert result['passed'] and len(result['checks']) == 6 and all(x['passed'] for x in result['checks'])
    assert result['model_target_encoder_native_calls'] == 0
    assert [(r['kind'], r['n']) for r in result['global']] == [(k,n) for k in ('component','radial') for n in (8,16,32,64)]
    for row in result['global']:
        n, kind = row['n'], row['kind']
        path = NUMERIC / row['saved_arrays']['path']
        assert identity(path) == {k: row['saved_arrays'][k] for k in ('bytes','sha256')}
        with zipfile.ZipFile(path) as z:
            assert sorted(z.namelist()) == ['coordinates.npy','numerical.npy','reference.npy']
            assert z.testzip() is None
        with np.load(path, allow_pickle=False) as z:
            values, reference, coords = z['numerical'], z['reference'], z['coordinates']
        assert values.shape == reference.shape == (4*n,4*n) and coords.shape == (4*n,)
        assert all(a.dtype.str == '<f8' and np.isfinite(a).all() for a in (values,reference,coords))
        assert np.array_equal(coords, np.arange(4*n,dtype=np.float64)*(2.0*math.pi/(4*n)))
        analytic = 0.1 + 0.2*math.exp(-0.3)*(np.cos(coords[:,None]) + 0.5*np.sin(coords[None,:]))
        reference_difference = float(np.max(np.abs(reference-analytic)))
        assert reference_difference <= 5e-16
        error = values-reference
        linf = float(np.max(np.abs(error)))
        rms = float(np.sqrt(np.mean(error*error)))
        assert struct.pack('<d',linf) == struct.pack('<d',row['linf_error'])
        assert struct.pack('<d',rms) == struct.pack('<d',row['rms_error'])
        assert row['cfl_left'] == 0.7*0.7*2*(1.0/n) <= row['cfl_right'] == 27.0/16.0
        assert row['root_residual_max'] <= 1e-12
        rows.append({'kind':kind,'n':n,'arrays':identity(path),'linf_recomputed':linf,'rms_recomputed':rms,
                     'reference_difference':reference_difference,'words':values.size+reference.size+coords.size})
    assert len(result['completed_return_files']) == 12
    for row in result['completed_return_files']:
        path = NUMERIC / row['path']
        assert identity(path) == {k: row[k] for k in ('bytes','sha256')}
        value = load(path)
        if row['path'].startswith('ROW_'):
            assert value in result['global']
        elif row['path'].startswith('LOCAL_'):
            assert value == result['local'][row['path'].split('_')[1].split('.')[0]]
        else:
            assert value in result['outside_CFL']
    for kind in ('component','radial'):
        group = [r for r in result['global'] if r['kind'] == kind]
        assert group[-1]['linf_error'] < group[0]['linf_error']/4
        local = result['local'][kind]
        assert 3.0 <= local[-2]['linf_one_step_error']/local[-1]['linf_one_step_error'] <= 5.0
    assert len(result['outside_CFL']) == 2
    assert all(r['root_change'] < 0 and r['cfl_left'] > r['cfl_right'] for r in result['outside_CFL'])
    return rows

def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
    resource.setrlimit(resource.RLIMIT_CPU,(60,70))
    resource.setrlimit(resource.RLIMIT_FSIZE,(16<<20,16<<20))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    OUT.mkdir(exist_ok=False)
    started = time.monotonic()
    stage = 'original_identities'
    try:
        bound = {}
        for path,(size,sha) in PINS.items():
            got = identity(Path(path))
            assert got == {'bytes':size,'sha256':sha}
            bound[path] = got
        save(OUT/'ORIGINAL_BINDINGS.json',bound)
        outer = load(PURE/'OUTER_RESULT.json')
        receipt = load(Path(str(PURE)+'.RECEIPT.json'))
        pure = load(PURE/'qualification/RESULT.json')
        assert outer['passed'] and outer['error'] is None and not outer['finalization_errors']
        assert outer['child']['exit_code'] == 0 and not outer['child']['timed_out']
        assert receipt['passed'] and receipt['error'] is None and not receipt['finalization_errors']
        stage = 'complete_original_archives'
        outer_archive = verify_archive(PURE,Path(str(PURE)+'.original.zip'),receipt['archive']['archive_record'])
        inner_archive = verify_archive(PURE/'qualification',PURE/'qualification.original.zip',outer['qualification_archive']['archive_record'])
        assert outer_archive['members'] == 174 and inner_archive['members'] == 137
        assert pure['passed'] and pure['error'] is None
        assert pure['new_model_native_LP_FD_VJP_codec_target_calls'] == 0
        assert pure['old_T_or_four_modal_science_not_reexecuted']
        assert [c['checks'] for c in pure['cases']] == [10,5,4,3,6,3,3,6]
        assert len(pure['checks']) == 40 and all(c['passed'] for c in pure['cases']+pure['checks'])
        cases = [c['return'] for c in pure['cases']]
        assert cases[0]['registry_classes'] == 27 and cases[0]['comparison']['full_original_words']
        assert cases[1]['comparison']['nodes'] == 250003 and cases[1]['comparison']['full_original_words']
        assert cases[2]['four_rejections'] and cases[2]['original_store_unchanged']
        assert not cases[4]['partial_entry']['ack_returned'] and not cases[4]['actual_ledger']['rows'][0]['return_retained']
        assert cases[5]['target_function_entries'] == cases[6]['target_function_entries'] == 0
        assert cases[6]['actual_synthetic_payloads'] == 191
        assert cases[7]['proof']['full_original_payloads_read'] == 192 and cases[7]['callback_entries'] == 1
        assert not cases[7]['full_endpoint_executed'] and len(pure['original_returns']) == 99
        for row in pure['original_returns']:
            assert identity(PURE/'qualification'/row['name']) == {k:row[k] for k in ('bytes','sha256')}
        stage = 'numeric_matrices_and_returns'
        plan = load(NUMERIC/'PLAN.json')
        assert plan['global_n'] == [8,16,32,64] and plan['local_n'] == [8,16,32,64,128] and plan['root_bisections'] == 48
        rows = verify_matrices(load(NUMERIC/'RESULT.json'))
        report = {'schema':'ndu.stage466.independent-saved-artifact-review.v1','passed':True,
                  'normal_job_id':os.environ.get('HEPTA_RUNTIME_JOB_ID'),'source':identity(Path(__file__)),
                  'original_bindings':bound,'pure_outer_archive':outer_archive,'pure_inner_archive':inner_archive,
                  'pure_cases':8,'pure_checks':40,'pure_original_returns':99,'numeric_matrices':rows,
                  'numeric_saved_F64_words':sum(r['words'] for r in rows),
                  'root_residual_scope':'Original producer summaries; internal per-step root arrays were not retained and are not claimed independently recomputed.',
                  'Q06_scope':'Original ledger request_retained=false is authoritative; one request row and zero operator entry. The old check label is imprecise.',
                  'candidate_imports':0,'new_model_solver_target_encoder_native_calls':0,'new_fixtures':0,
                  'wall_seconds':time.monotonic()-started,'max_rss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        save(OUT/'RESULT.json',report)
        print(json.dumps({'passed':True,'numeric_saved_F64_words':report['numeric_saved_F64_words'],
                          'seconds':report['wall_seconds'],'result':identity(OUT/'RESULT.json')}))
    except BaseException as error:
        save(OUT/'FAILURE.json',{'stage':stage,'type':type(error).__name__,'message':str(error),'new_science_runs':0})
        raise

if __name__ == '__main__':
    main()
