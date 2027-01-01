"""Verify preserved bytes and published comparisons. No model or target import."""
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import struct
import time
import zipfile

ROOT = Path(__file__).resolve().parent
OLD = ROOT.parent / 'pocket72_cloud_science_preparation_v1/frozen_science_v1/INPUT_PACK.zip'

def sha(raw): return hashlib.sha256(raw).hexdigest()

def read(path, extent, digest):
    raw = path.read_bytes()
    assert len(raw) == extent and sha(raw) == digest
    return raw

def compare(a, b):
    assert len(a) == len(b) and len(a) % 4 == 0
    left = [x[0] for x in struct.iter_unpack('<f', a)]
    right = [x[0] for x in struct.iter_unpack('<f', b)]
    assert all(math.isfinite(x) for x in left + right)
    return {'words':len(left), 'all_finite':True, 'byte_identical':a == b,
        'word_mismatches':sum(a[i:i+4] != b[i:i+4] for i in range(0,len(a),4)),
        'max_absolute_difference_F64_display':max((abs(x-y) for x,y in zip(left,right)),default=0.0)}

def main():
    started = time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(2,3))
    resource.setrlimit(resource.RLIMIT_AS,(128 << 20,) * 2)
    signal.alarm(5)
    archive = ROOT / 'SCIENCE_RESULT_BUNDLE.private.zip'
    read(archive,712848,'1af0687a19f959761375e0bd640393b703d3cfd9bc5abe65b4e16332e37de47b')
    read(OLD,179155,'3495cd079be5b15d90df19982a1d6eeeaffbb15b78f3cad3a1de94ecc16faa20')
    checks = []; repeat_comparisons = 0; historical_comparisons = 0
    with zipfile.ZipFile(archive) as saved, zipfile.ZipFile(OLD) as old:
        members = saved.infolist()
        assert len(members) == 80 and len({r.filename for r in members}) == 80
        assert saved.testzip() is None and old.testzip() is None
        manifest = json.loads(saved.read('OUTPUT_MANIFEST.json'))
        assert len(manifest['files']) == 79
        assert {r['name'] for r in manifest['files']} | {'OUTPUT_MANIFEST.json'} == set(saved.namelist())
        for row in manifest['files']:
            raw = saved.read(row['name'])
            assert len(raw) == row['bytes'] and sha(raw) == row['sha256']
        report_raw = saved.read('RESULT.json')
        assert report_raw == (ROOT / 'CPU_SCIENCE_RESULT.json').read_bytes()
        report = json.loads(report_raw); capture = report['result']['capture']
        assert report['science_completed'] and report['new_epoch_repeat_qualification_passed']
        records = capture['records']
        assert [(r['index'],r['repeat']) for r in records] == [(0,0),(0,1),(15,0),(15,1),(31,0),(31,1)]
        first = {}; total_capture_bytes = 0
        for ordinal,row in enumerate(records):
            assert row['ordinal'] == ordinal and len(row['artifacts']) == 9
            assert saved.read(f'CALL_{ordinal:02d}_RESULT.json') == (
                json.dumps(row,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
            actual = {}
            for channel,pin in row['artifacts'].items():
                raw = saved.read(pin['name'])
                assert len(raw) == pin['bytes'] and sha(raw) == pin['sha256']
                actual[channel] = raw; total_capture_bytes += len(raw)
            assert len(row['old_saved_word_checks']) == 7
            for channel,published in row['old_saved_word_checks'].items():
                actual_check = compare(actual[channel],old.read(f"{row['index']:03d}_{channel}.bin"))
                assert actual_check == published
                historical_comparisons += 1
            if row['repeat']:
                assert len(row['same_worker_repeat_checks']) == 9
                for channel,published in row['same_worker_repeat_checks'].items():
                    actual_check = compare(actual[channel],first[row['index']][channel])
                    assert actual_check == published and actual_check['byte_identical']
                    repeat_comparisons += 1
            else:
                first[row['index']] = actual
                checks.append({'index':row['index'],'historical_channels':row['old_saved_word_checks']})
        assert total_capture_bytes == 559584 and repeat_comparisons == 27 and historical_comparisons == 42
        assert capture['adapter_words_unchanged'] and capture['all_repeat_word_checks_passed']
        assert capture['ledger']['final_frozen_base_check_returned'] == 1
        internal = json.loads(saved.read('DECLARED_INTERNAL_WORK.json'))
    result = {'scope':'Saved-byte verification only; zero target imports/model/optimizer calls',
        'bundle_bytes':712848,'bundle_sha256':sha(archive.read_bytes()),
        'archive_members':80,'all79_manifest_members_verified':True,
        'raw_capture_files':54,'raw_capture_F32_bytes':total_capture_bytes,
        'same_CPU_repeat_channel_comparisons':repeat_comparisons,
        'historical_ROCm_comparisons_including_repeats':historical_comparisons,
        'all_same_CPU_repeats_identical_and_finite':True,
        'historical_unique_rows':checks,'declared_internal_work':internal,
        'adapter_and_frozen_hash_checks_are_recorded_runtime_checks_not_newly_rerun':True,
        'misnamed_inner_historical_bitmatch_diagnostic_only_field':
            'Stores all_historical_word_checks_passed, not whether comparisons are diagnostic.',
        'no_model_quality_gain_claim':True,
        'CPU_before_output':time.process_time(),'wall_before_output':time.monotonic()-started}
    raw = (json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    assert len(raw) <= 32768
    target = ROOT / 'SAVED_OUTPUT_VERIFICATION.json'
    with target.open('xb') as out: out.write(raw); out.flush(); os.fsync(out.fileno())
    print(json.dumps({'complete':True,'bytes':len(raw),'sha256':sha(raw),
        'CPU_after_output':time.process_time(),'wall_after_output':time.monotonic()-started}),flush=True)
    assert time.process_time() < 2 and time.monotonic()-started < 5

if __name__ == '__main__': main()
